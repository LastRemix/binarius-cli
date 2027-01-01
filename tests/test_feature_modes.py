"""CLI feature contracts with a real temporary alias store and a server double."""

import io
import os
import sys
import tempfile
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from binarius_cli import main as cli
from binarius_cli.store import Store


class FeatureModes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="feature modes ")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.home = self.base / "state"
        self.model = self.base / "base model.gguf"
        self.model.write_bytes(b"GGUFbase")
        self.draft = self.base / "draft 2.gguf"
        self.draft.write_bytes(b"GGUFdraft")
        self.direction = self.base / "direction test.bin"
        self.direction.write_bytes(b"direction")
        self.server = self.base / ("binarius-serve.exe" if os.name == "nt" else "binarius-serve")
        self.server.touch(mode=0o700)
        self.store = Store(self.home)
        self.store.create("demo", self.model, options={"system": "preserve me"})
        self.store.create("other", self.draft, options={"temperature": 0.25})
        self.original = self.store.list()
        self.calls = []
        self.exit_status = 0
        self.stop_requested = False
        self.failure = None

    @contextmanager
    def server_double(self, root, argv, model, port):
        self.calls.append((root, argv, model, port))
        if self.failure:
            raise self.failure
        child = Mock()
        child.wait.return_value = self.exit_status
        signal = Mock()
        signal.exists.return_value = self.stop_requested
        yield child, signal
        child.wait.assert_called_once_with()

    def invoke(self, *args):
        self.calls.clear()
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.dict(os.environ, {"BINARIUS_HOME": str(self.home)}, clear=True),
            patch.object(sys, "argv", ["binarius", *map(str, args)]),
            patch.object(cli, "BIN", self.base),
            patch.object(cli.runtime, "server", self.server_double),
            patch.object(cli.registry, "pull", side_effect=AssertionError("unexpected download")),
            patch("socket.socket", side_effect=AssertionError("unexpected socket")),
            patch("subprocess.Popen", side_effect=AssertionError("unexpected process")),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            try:
                status = cli.entry()
            except SystemExit as exc:
                status = exc.code
        self.assertEqual(self.store.list(), self.original)
        self.assertEqual(stdout.getvalue(), "")
        self.assertNotIn("Traceback", stderr.getvalue())
        return status, stderr.getvalue()

    def accepts(self, args, flags, *, model="demo", port=8080, source=None):
        status, error = self.invoke(*args)
        self.assertEqual((status, error), (0, ""))
        if args[0] in ("looped", "uncensor", "abliterate"):
            flags = ["--no-prefix-reuse", *flags]
        expected = [
            str(self.server), source or str(self.model), "--host", "127.0.0.1",
            "--port", str(port), "--model-id", model, *flags,
        ]
        self.assertEqual(self.calls, [(self.home, expected, model, port)])

    def rejects(self, *args):
        status, error = self.invoke(*args)
        self.assertEqual(len(self.calls), 0, f"Unexpected server invocation for {args!r}")
        self.assertEqual(status, 2, error)
        self.assertTrue(error.strip())

    def test_explicit_store_works_without_a_user_profile(self):
        with patch.object(Path, "home", side_effect=RuntimeError("no profile")):
            self.accepts(["looped", "demo", "1:3:2"], ["--looped", "1:3:2"])

    def test_looped_alias_and_transient_model_id(self):
        self.accepts(["looped", "demo", "1:3:2"], ["--looped", "1:3:2"])
        self.accepts(
            ["looped", self.model, "0:2:1", "--model-id", "other", "--port", "65535"],
            ["--looped", "0:2:1"], model="other", port=65535,
        )

    def test_looped_bad_syntax_and_turn_count(self):
        for value in ("", "1:2", "1:2:3:4", "1:3:0", "1:3:-1", "a:b:2", "1: 2:3"):
            with self.subTest(value=value):
                self.rejects("looped", "demo", value)

    def test_uncensor_and_alias(self):
        for command in ("uncensor", "abliterate"):
            with self.subTest(command=command):
                self.accepts([command, "demo", self.direction], ["--abliterate", str(self.direction)])

    def test_nitro_and_alias_default_auto_and_every_cap(self):
        for command in ("nitro", "volt"):
            for cap in (None, *range(8)):
                with self.subTest(command=command, cap=cap):
                    extra = [] if cap is None else ["--nitro", str(cap)]
                    self.accepts(
                        [command, "demo", self.draft, *extra],
                        ["--spec", "dflash2", "--draft-model", str(self.draft),
                         "--draft-tokens", "auto", "--nitro", str(4 if cap is None else cap)],
                    )

    def test_nitro_bad_cap(self):
        for value in ("-1", "8", "2.5", "auto"):
            with self.subTest(value=value):
                self.rejects("nitro", "demo", self.draft, "--nitro", value)

    def test_flow_forwards_source_without_downloading_or_replacing_demo(self):
        source = "hf://owner/repo/demo.gguf"
        self.accepts(["flow", source], [], source=source)
        self.accepts(["flow", source, "--model-id", "other", "--port", "1"], [],
                     source=source, model="other", port=1)
        self.assertFalse((self.home / "models").exists())

    def test_flow_rejects_local_and_other_schemes(self):
        for value in (self.model, "demo", "ollama://demo", "https://example.invalid/demo.gguf"):
            with self.subTest(value=value):
                self.rejects("flow", value)

    def test_flow_requires_a_complete_hub_file_reference(self):
        for value in ("hf://", "hf://owner", "hf://owner/repo/", "hf://owner/repo/../demo.gguf"):
            with self.subTest(value=value):
                self.rejects("flow", value)

    def test_unicode_basename_needs_a_nonempty_generated_or_explicit_id(self):
        local = self.base / "月.gguf"
        local.write_bytes(b"GGUFbase")
        source = "hf://owner/repo/月.gguf"
        for args, flags, target in (
            (["flow", source], [], source),
            (["looped", local, "1:3:2"], ["--looped", "1:3:2"], str(local)),
        ):
            with self.subTest(command=args[0]):
                self.accepts([*args, "--model-id", "moon"], flags, source=target, model="moon")
                self.rejects(*args)

    def test_missing_auxiliary_file(self):
        for command in ("nitro", "volt", "uncensor", "abliterate"):
            with self.subTest(command=command):
                self.rejects(command, "demo", self.base / "missing.bin")

    def test_auxiliary_file_cannot_be_a_directory(self):
        for command in ("nitro", "volt", "uncensor", "abliterate"):
            with self.subTest(command=command):
                self.rejects(command, "demo", self.base)

    def test_missing_or_invalid_base_model_and_unknown_alias(self):
        for args in (("looped", "1:3:2"), ("nitro", self.draft), ("uncensor", self.direction)):
            command, option = args
            with self.subTest(command=command):
                self.rejects(command, "unknown", option)
                self.rejects(command, self.base / "missing.gguf", option)
                self.model.write_bytes(b"bad header")
                self.rejects(command, "demo", option)
                self.model.unlink()
                self.rejects(command, "demo", option)
                self.model.write_bytes(b"GGUFbase")

    def test_required_arguments_and_unknown_flags(self):
        for command in ("looped", "uncensor", "flow", "nitro"):
            with self.subTest(command=command):
                self.rejects(command)
                if command != "flow":
                    self.rejects(command, "demo")
        self.rejects("uncensor", "demo", self.direction, "--nitro", "3")

    def test_invalid_ports(self):
        for port in ("0", "65536", "abc"):
            with self.subTest(port=port):
                self.rejects("flow", "hf://owner/repo/demo.gguf", "--port", port)

    def test_missing_server(self):
        self.server.unlink()
        self.rejects("looped", "demo", "1:3:2")
        self.rejects("nitro", "demo", self.draft)
        self.rejects("uncensor", "demo", self.direction)
        self.rejects("flow", "hf://owner/repo/demo.gguf")

    def test_server_exit_status_and_requested_stop(self):
        self.exit_status = 17
        self.assertEqual(self.invoke("looped", "demo", "1:3:2"), (17, ""))
        self.stop_requested = True
        self.assertEqual(self.invoke("looped", "demo", "1:3:2"), (0, ""))

    def test_startup_error(self):
        for error in (OSError("busy"), RuntimeError("timeout")):
            with self.subTest(error=error):
                self.failure = error
                status, text = self.invoke("flow", "hf://owner/repo/demo.gguf")
                self.assertEqual(status, 2)
                self.assertEqual(text.strip(), f"binarius: {error}")
                self.assertEqual(len(self.calls), 1)


if __name__ == "__main__":
    unittest.main()
