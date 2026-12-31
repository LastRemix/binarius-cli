"""Run beside stub executables with no model, credentials or GPU."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

client, launcher = (Path(v).resolve() for v in sys.argv[1:3])
del sys.argv[1:3]

class Contract(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="cli check ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for exe in (client, launcher):
            shutil.copy2(exe, self.root / exe.name)
        self.gguf = self.root / "a b.gguf"
        self.gguf.write_bytes(b"GGUF")
        self.native = self.root / "local.binarius"
        self.native.write_bytes(b"NINFER\0\3")

    def call(self, *args, cli=launcher, code=2):
        result = subprocess.run([self.root / cli.name, *args], cwd=self.root,
            capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, code, result.stderr)
        return result.stdout

    def stub(self, name):
        path = self.root / name
        path.write_text("#!/usr/bin/env python3\nimport json,sys\nprint(json.dumps(sys.argv[1:]))\nsys.exit(17)\n")
        path.chmod(0o700)
        return path

    def test_legacy(self):
        args = ["model with spaces.binarius", "--prompt", "a b", "--nitro", "4", "", "$HOME"]
        self.call(*args, cli=client)
        self.stub("binarius-core")
        self.assertEqual(json.loads(self.call(*args, cli=client, code=17)), args)

    def test_launch(self):
        self.call("native", self.native)
        server = self.stub("binarius-serve")
        for mode, path in (("native", self.native), ("translate", self.gguf)):
            for value in (";", "two words", "", "--help"):
                got = self.call(mode, path.name, "--model-id", value, code=17)
                self.assertEqual(json.loads(got), [str(path), "--model-id", value])
        server.chmod(0o600)
        self.call("translate", self.gguf)

    def test_optional(self):
        self.call("convert", self.gguf, "copy.binarius")
        self.stub("binarius-convert")
        for flag,verb in (([],"build"),(["--plan"],"plan"),(["--verify"],"verify")):
            got = self.call("convert", self.gguf.name, "copy.binarius", *flag, code=17)
            self.assertEqual(json.loads(got), [verb,self.gguf.name,"copy.binarius"])
        self.call("convert", self.gguf, "copy.binarius", "--bad")
        self.assertFalse((self.root / "copy.binarius").exists())

    def test_refuse_parts(self):
        self.stub("binarius-serve")
        self.call("native", self.gguf)
        self.call("translate", self.native)
        for invalid in (b"", b"NINPRT\0\3", b"NINFER\0\2", b"GGUF"):
            self.native.write_bytes(invalid)
            self.call("native", self.native)
        self.assertIn("translate", self.call("--help", code=0))

if __name__ == "__main__":
    unittest.main()
