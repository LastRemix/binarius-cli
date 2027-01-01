"""Check the installed command dispatcher in a directory with spaces."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

client = Path(sys.argv.pop(1)).resolve()


class Commands(unittest.TestCase):
    def test_installed(self):
        with tempfile.TemporaryDirectory(prefix="cli commands ") as tmp:

            def run(*args):
                result = subprocess.run(
                    [client, *args],
                    cwd=tmp,
                    input=b"",
                    capture_output=True,
                    env=dict(os.environ, BINARIUS_HOME=tmp, BINARIUS_PYTHON=sys.executable),
                    timeout=15,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout.decode("utf-8")

            self.assertIn("1.2.0", run("-v"))
            names = set(run("completion", "bash").split("'")[1].split())
            self.assertTrue(
                {
                    "infinity",
                    "self-destruct",
                    "flow",
                    "remix",
                    "looped",
                    "uncensor",
                    "constellation",
                    "ressonance",
                    "nitro",
                    "run",
                    "ps",
                    "create",
                    "show",
                    "list",
                    "stop",
                    "serve",
                    "pull",
                    "push",
                    "rm",
                    "cp",
                    "fetch",
                }.issubset(names)
            )
            for cmd in names:
                self.assertIn("usage:", run("help", cmd).lower())
            model = Path(tmp) / "test & 月.gguf"
            model.write_bytes(b"GGUF")
            run("pull", str(model), "--as", "demo")
            self.assertEqual(Path(json.loads(run("show", "demo"))["path"]), model.resolve())
            self.assertIn("demo", run("ls"))
            self.assertIn("1 alias", run("self-destruct", "--dry-run"))
            self.assertIn("demo", run("ls"))
            run("rm", "demo")


if __name__ == "__main__":
    unittest.main()
