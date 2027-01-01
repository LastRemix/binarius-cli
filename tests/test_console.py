"""Integration checks against an isolated model directory and a local SSE peer."""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SERVER = r"""#!/usr/bin/env python3
import json, sys
from http.server import HTTPServer, BaseHTTPRequestHandler
def opt(flag):
    return sys.argv[sys.argv.index(flag)+1]
class Peer(BaseHTTPRequestHandler):
    def do_GET(self):
        assert self.path == '/v1/models'
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({'data':[{'id':opt('--model-id')}]}).encode())
    def do_POST(self):
        assert self.path == '/v1/chat/completions'
        data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.send_response(200)
        self.send_header('Content-Type','text/event-stream')
        self.end_headers()
        token=json.dumps({'choices':[{'delta':{'content':json.dumps(data)}}]})
        self.wfile.write(('data: '+token+'\n\ndata: [DONE]\n\n').encode())
HTTPServer(('127.0.0.1',int(opt('--port'))),Peer).serve_forever()
"""


class Console(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="model test ")
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)
        shutil.copytree(ROOT / "binarius_cli", self.cwd / "binarius_cli")
        self.model = self.cwd / "small sample.gguf"
        self.model.write_bytes(b"GGUFtest")
        self.env = dict(os.environ, BINARIUS_HOME=str(self.cwd / "home"))
        self.cmd = [
            sys.executable,
            "-IB",
            "-X",
            "utf8",
            str(self.cwd / "binarius_cli" / "__main__.py"),
        ]

    def call(self, *args, code=0):
        p = subprocess.run(
            [*self.cmd, *args],
            cwd=self.cwd,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=10,
            input="",
        )
        self.assertEqual(p.returncode, code, p.stderr)
        return p.stdout if not code else p.stderr

    def stub(self, name, body):
        path = self.cwd / ("binarius-" + name)
        path.write_text(body)
        path.chmod(0o700)

    def test_remix_from_command_line(self):
        import secrets
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer

        self.env.pop("BINARIUS_COORDINATOR_KEY", None)
        self.assertIn("BINARIUS_COORDINATOR_KEY", self.call("remix", "Hi", code=2))
        token = secrets.token_hex(32)
        self.env["BINARIUS_COORDINATOR_KEY"] = token
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                auth = self.headers.get("Authorization") == "Bearer " + token
                seen.append((self.path, auth, body["model"], body["messages"][-1]["content"]))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(b'data: {"choices":[{"delta":{"content":"323"}}]}\n\ndata: [DONE]\n\n')

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            url = f"http://127.0.0.1:{server.server_port}"
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                for args in ([], ["--route"]):
                    out = self.call("remix", "Hello", *args, "--url", url)
                    self.assertEqual(out.strip(), "323")
            finally:
                server.shutdown()
                thread.join(3)
        self.assertEqual(seen, [
            ("/v1/chat/completions", True, "remix", "Hello"),
            ("/v1/chat/completions", True, "remix-route", "Hello"),
        ])

    def test_management(self):
        self.call("pull", self.model, "--as", "one")
        self.call("cp", "one", "two")
        self.assertIn("two", self.call("ls"))
        (self.cwd / "Modelfile").write_text("FROM one\nSYSTEM hi\nPARAMETER num_predict 10\n")
        self.call("create", "custom")
        self.assertIn("hi", self.call("show", "custom", "--system"))
        self.call("push", "two", "export.gguf")
        self.assertEqual((self.cwd / "export.gguf").read_bytes(), self.model.read_bytes())
        self.call("push", "two", "export.gguf", code=2)
        self.call("rm", "one", "two", "custom")
        self.assertNotIn("one", self.call("list"))
        self.assertTrue(self.model.exists())

    def test_catalog(self):
        from binarius_cli import main

        for alias, count in [("qwen4", 1), ("glm-5090", 3), ("glm-6000", 4)]:
            self.assertIn(alias, self.call("catalog"))
            self.assertEqual(len(main.CATALOG[alias]["files"]), count)

    def test_parts(self):
        from binarius_cli import main

        def receive(**kwargs):
            name = kwargs["filename"]
            path = Path(kwargs["local_dir"]) / name
            path.write_bytes(b"NINFER\0\3" if name.endswith(".binarius") else b"123")
            return str(path)

        with (
            patch.dict(
                main.CATALOG,
                {
                    "demo": dict(
                        repo="owner/demo",
                        revision="abc",
                        files={"demo.binarius": 8, "demo.binarius.part-0001": 3},
                    )
                },
            ),
            patch("binarius_cli.registry._hub") as hub,
        ):
            hub.return_value.hf_hub_download.side_effect = receive
            path = main.bundle("demo", self.cwd)
            self.assertEqual(path.name, "demo.binarius")
            self.assertEqual(hub.return_value.hf_hub_download.call_count, 2)
            self.assertTrue(Path(str(path) + ".part-0001").is_file())

    def test_catalog_space_before_network(self):
        from binarius_cli import main

        with patch("shutil.disk_usage") as disk, patch("binarius_cli.registry._hub") as hub:
            disk.return_value.free = 1
            with self.assertRaisesRegex(ValueError, "space"):
                main.bundle("glm-6000", self.cwd)
            hub.assert_not_called()

    def test_split_hub(self):
        from binarius_cli import main

        def receive(**kwargs):
            path = Path(kwargs["local_dir"]) / kwargs["filename"]
            path.write_bytes(b"GGUFpart")
            return str(path)

        with patch("binarius_cli.registry._hub") as hub:
            hub.return_value.HfApi.return_value.model_info.return_value.sha = "b" * 40
            hub.return_value.hf_hub_download.side_effect = receive
            _, path = main.pull("hf://owner/demo@v1/s-00001-of-00002.gguf", self.cwd)
            self.assertEqual(path.name, "s-00001-of-00002.gguf")
            self.assertTrue((path.parent / "s-00002-of-00002.gguf").is_file())
            self.assertEqual(hub.return_value.hf_hub_download.call_count, 2)
            with self.assertRaises(ValueError):
                main.pull("hf://owner/demo/s-00002-of-00002.gguf", self.cwd)
            with self.assertRaises(ValueError):
                main.export(path, "output.gguf")

    def test_push_by_namespace(self):
        from binarius_cli import main

        self.call("pull", self.model, "--as", "team/demo:v1")
        with (
            patch.dict(os.environ, self.env),
            patch("binarius_cli.registry.push") as send,
            patch.object(sys, "argv", ["binarius", "push", "team/demo:v1"]),
        ):
            self.assertEqual(main.main(), 0)
            send.assert_called_once_with(self.model.resolve(), "ollama://team/demo:v1")

    def test_ambiguous_push_does_not_upload(self):
        self.call("pull", self.model, "--as", "demo")
        self.assertIn("destination", self.call("push", "demo", code=2))

    def test_bad_model_never_falls_back_to_registry(self):
        self.assertIn("local", self.call("pull", "./missing/model", code=2))

    def test_no_native_conversion(self):
        self.assertIn("Already", self.call("fetch", "qwen4", "copy.binarius", code=2))

    def test_no_alias_collision_between_http_and_local(self):
        from binarius_cli import main

        self.call("pull", self.model, "--as", "demo")
        with (
            patch.dict(os.environ, self.env),
            patch.object(main, "chat", return_value=0) as talk,
            patch.object(
                sys, "argv", ["binarius", "run", "demo", "--url", "http://127.0.0.1:8080"]
            ),
        ):
            self.assertEqual(main.main(), 0)
            self.assertEqual(talk.call_args.kwargs["history"], [])
            self.assertIsNone(talk.call_args.kwargs["system"])

    def test_preflight(self):
        self.assertIn(
            "binarius-convert",
            self.call("fetch", "hf://owner/repo/model.gguf", "out.binarius", code=2),
        )
        self.call("stop", "absent", code=2)

    @unittest.skipUnless(sys.platform.startswith("linux"), "POSIX script fixture")
    def test_conversion(self):
        self.stub(
            "inferer",
            "#!/usr/bin/env python3\nimport pathlib,sys\nassert sys.argv[1]=='convert'\npathlib.Path(sys.argv[3]).write_bytes(b'NINFER\\0\\3')\n",
        )
        self.stub("convert", "#!/bin/sh\nexit 1\n")
        self.call("fetch", self.model, "out.binarius", "--as", "demo")
        self.assertIn("out.binarius", self.call("show", "demo"))
        self.call("fetch", self.model, "out.binarius", code=2)

    @unittest.skipUnless(sys.platform.startswith("linux"), "POSIX script fixture")
    def test_lifecycle(self):
        self.stub("serve", SERVER)
        self.call("pull", self.model, "--as", "demo")
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = str(listener.getsockname()[1])
        p = subprocess.Popen(
            [*self.cmd, "serve", "demo", "--port", port],
            cwd=self.cwd,
            env=self.env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(50):
                if "demo" in self.call("ps"):
                    break
                time.sleep(0.05)
            else:
                self.fail("missing server")
            got = json.loads(self.call("run", "demo", "hello", "world", "--no-thinking"))
            self.assertFalse(got["enable_thinking"])
            self.assertEqual(got["messages"][0]["content"], "hello world")
            self.call("stop", "demo")
            self.assertEqual(p.wait(5), 0)
        finally:
            if p.poll() is None:
                p.terminate()
                p.wait(5)
        self.assertNotIn("demo", self.call("ps"))
        got = json.loads(self.call("run", "demo", "hello"))
        self.assertTrue(got["enable_thinking"])
        self.assertNotIn("demo", self.call("ps"))

    @unittest.skipUnless(sys.platform.startswith("linux"), "POSIX script fixture")
    def test_modes(self):
        self.stub(
            "serve", "#!/usr/bin/env python3\nimport sys,json\nprint(json.dumps(sys.argv[1:]))\n"
        )
        self.call("pull", self.model, "--as", "demo")
        for cmd, args, mode, value in [
            ("looped", ["demo", "1:3:2"], "--looped", "1:3:2"),
            ("uncensor", ["demo", self.model], "--abliterate", str(self.model)),
            ("nitro", ["demo", self.model], "--nitro", "4"),
            ("flow", ["hf://o/r/demo.gguf"], "--model-id", "demo"),
        ]:
            argv = json.loads(self.call(cmd, *args))
            self.assertEqual(argv[argv.index(mode) + 1], value)
        self.env["BINARIUS_COORDINATOR_KEY"] = "local-test-only"
        path = self.cwd / "demo.json"
        path.write_text("{}")
        for cmd in ("ressonance", "constellation"):
            self.assertEqual(json.loads(self.call(cmd, path)), ["--" + cmd, str(path)])
