"""Exercise the CLI entry point, replacing only the child and HTTP transports."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from binarius_cli import main as cli


KEY_ENV = "BINARIUS_COORDINATOR_KEY"
MARKER = "synthetic-test-value"
COORDINATORS = ("constellation", "ressonance")
ANSWER = b'data: {"choices":[{"delta":{"content":"OK"}}]}\n\ndata: [DONE]\n\n'


class CoordinatorCLI(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="coordinator cli ")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.home = self.base / "home"
        self.binary = self.base / ("binarius-serve.exe" if os.name == "nt" else "binarius-serve")
        self.binary.touch(mode=0o700)
        self.config = self.base / "example ü.json"
        self.config.write_text("{}\n", encoding="utf-8")

    def invoke(self, *args, key=MARKER, child_code=0, reply=ANSWER, piped=""):
        env = {"BINARIUS_HOME": str(self.home), "HOME": str(self.base)}
        if key is not None:
            env[KEY_ENV] = key
        out, err = io.StringIO(), io.StringIO()
        self.children, self.requests = [], []

        def child(argv, **kwargs):
            self.assertFalse(kwargs.get("shell", False))
            self.assertNotIn(MARKER, repr(argv))
            self.assertEqual(kwargs.get("env", os.environ).get(KEY_ENV), key)
            self.children.append(argv)
            return child_code

        def send(req, **kwargs):
            self.assertNotIn(MARKER, req.full_url)
            self.assertNotIn(MARKER.encode(), req.data)
            self.assertNotIn(MARKER, repr(req.headers))
            self.requests.append(req)
            if isinstance(reply, Exception):
                raise reply
            return io.BytesIO(reply)

        with (
            patch.dict(os.environ, env, clear=True),
            patch.object(sys, "argv", ["binarius", *map(str, args)]),
            patch.object(sys, "stdin", io.StringIO(piped)),
            patch.object(cli, "BIN", self.base),
            patch("subprocess.call", side_effect=child),
            patch("subprocess.Popen", side_effect=AssertionError("unexpected process")),
            patch("socket.socket", side_effect=AssertionError("unexpected socket")),
            patch("urllib.request.urlopen", side_effect=AssertionError("unexpected direct request")),
            patch("urllib.request.OpenerDirector.open", side_effect=send),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            try:
                code = cli.entry()
            except SystemExit as exc:
                code = exc.code
        self.assertNotIn(MARKER, out.getvalue() + err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())
        self.assertFalse((self.home / "aliases.sqlite3").exists())
        return code, out.getvalue(), err.getvalue()

    def reject_before_dispatch(self, *args, **kwargs):
        code, out, err = self.invoke(*args, **kwargs)
        self.assertEqual((code, len(self.children), len(self.requests)), (2, 0, 0))
        self.assertEqual(out, "")
        self.assertTrue(err.strip())
        return err

    def test_forward_config_flag_and_exit_code(self):
        for mode in COORDINATORS:
            for code in (0, 23):
                with self.subTest(mode=mode, code=code):
                    result = self.invoke(mode, self.config, child_code=code)
                    self.assertEqual(result, (code, "", ""))
                    self.assertEqual(self.children, [
                        [str(self.binary), "--" + mode, str(self.config.resolve())]
                    ])
                    self.assertEqual(self.requests, [])
                    self.assertEqual(self.config.read_text(encoding="utf-8"), "{}\n")

    def test_missing_key(self):
        for mode in (*COORDINATORS, "remix"):
            for key in (None, ""):
                with self.subTest(mode=mode, key=key):
                    arg = "Hello" if mode == "remix" else self.config
                    self.assertIn(KEY_ENV, self.reject_before_dispatch(mode, arg, key=key))

    def test_spaces_only_key(self):
        for mode in (*COORDINATORS, "remix"):
            with self.subTest(mode=mode):
                arg = "Hello" if mode == "remix" else self.config
                self.assertIn(KEY_ENV, self.reject_before_dispatch(mode, arg, key="   "))

    def test_missing_config_or_missing_argument(self):
        for mode in COORDINATORS:
            with self.subTest(mode=mode):
                self.reject_before_dispatch(mode)
                self.reject_before_dispatch(mode, self.base / "missing.json")

    def test_directory_is_not_config(self):
        for mode in COORDINATORS:
            with self.subTest(mode=mode):
                self.reject_before_dispatch(mode, self.base)

    def test_malformed_json_config(self):
        for mode in COORDINATORS:
            for contents in (b"", b'{"incomplete":', b"\xff"):
                with self.subTest(mode=mode, contents=contents):
                    self.config.write_bytes(contents)
                    self.reject_before_dispatch(mode, self.config)
                    self.assertEqual(self.config.read_bytes(), contents)

    def test_missing_companion(self):
        self.binary.unlink()
        for mode in COORDINATORS:
            with self.subTest(mode=mode):
                err = self.reject_before_dispatch(mode, self.config)
                self.assertIn("binarius-serve", err)

    def test_remix_default_and_route(self):
        self.binary.unlink()
        for routed in (False, True):
            with self.subTest(routed=routed):
                flags = ["--route"] if routed else []
                self.assertEqual(self.invoke("remix", "Hola", "mundo", *flags), (0, "OK\n", ""))
                self.assertEqual(self.children, [])
                self.assertEqual(len(self.requests), 1)
                req = self.requests[0]
                self.assertEqual(req.get_method(), "POST")
                self.assertEqual(req.full_url, "http://127.0.0.1:8181/v1/chat/completions")
                self.assertEqual(req.unredirected_hdrs.get("Authorization"), "Bearer " + MARKER)
                self.assertEqual(req.get_header("Content-type"), "application/json")
                self.assertEqual(req.get_header("Accept"), "text/event-stream")
                self.assertEqual(json.loads(req.data), {
                    "model": "remix-route" if routed else "remix",
                    "messages": [{"role": "user", "content": "Hola mundo"}],
                    "stream": True,
                    "enable_thinking": True,
                })

    def test_remix_override_and_options(self):
        result = self.invoke(
            "remix", "¿Listo?", "--url", "http://127.0.0.1:9001/v1/",
            "--max-tokens", "12", "--temperature", "0.25", "--no-thinking",
            piped="Contexto",
        )
        self.assertEqual(result, (0, "OK\n", ""))
        self.assertEqual(len(self.requests), 1)
        req = self.requests[0]
        self.assertEqual(req.full_url, "http://127.0.0.1:9001/v1/chat/completions")
        body = json.loads(req.data)
        self.assertEqual(body["messages"], [{"role": "user", "content": "Contexto\n¿Listo?"}])
        self.assertEqual(body["max_tokens"], 12)
        self.assertEqual(body["temperature"], 0.25)
        self.assertIs(body["enable_thinking"], False)

    def test_remix_requires_explicit_loopback_and_input(self):
        for url in ("http://localhost:8181", "https://example.invalid", "http://127.0.0.1:0"):
            with self.subTest(url=url):
                self.reject_before_dispatch("remix", "Hello", "--url", url)
        self.reject_before_dispatch("remix", piped="  ")

    def test_remix_sanitizes_transport_and_stream_errors(self):
        for kind, reply in (
            ("network", OSError(MARKER)),
            ("http", HTTPError("http://127.0.0.1:8181", 403, MARKER, {}, io.BytesIO(MARKER.encode()))),
            ("stream", ('data: {"error":"' + MARKER + '"}\n\n').encode()),
        ):
            with self.subTest(kind=kind):
                code, out, err = self.invoke("remix", "Hello", reply=reply)
                self.assertEqual((code, out), (2, ""))
                self.assertTrue(err.strip())
                self.assertEqual(len(self.requests), 1)
                self.assertEqual(self.children, [])


if __name__ == "__main__":
    unittest.main()
