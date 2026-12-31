"""Exercise Windows launchers against a native argument probe, without a model."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

client, launcher, probe = (Path(v).resolve() for v in sys.argv[1:4])
del sys.argv[1:4]


class WindowsContract(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="cli check ")
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)
        self.bin = self.cwd / "aplicación & 試験"
        self.bin.mkdir()
        for exe in (client, launcher):
            shutil.copy2(exe, self.bin / exe.name)
        self.native = self.cwd / "café 月.binarius"
        self.native.write_bytes(b"NINFER\0\3")
        self.gguf = self.cwd / "a b 🦊.gguf"
        self.gguf.write_bytes(b"GGUF")

    def call(self, *args, cli=launcher, code=2):
        result = subprocess.run([self.bin / cli.name, *args], cwd=self.cwd,
                                input=b"X", capture_output=True, timeout=10)
        self.assertEqual(result.returncode, code, result.stderr)
        if code == 513:
            self.assertEqual(result.stderr.strip(), b"probe stderr")
            return json.loads(result.stdout)
        self.assertNotIn(b"probe stderr", result.stderr)
        return result

    def test_core(self):
        args = ["texto con espacios", "", "a\tb", "🚀", "%PATH%", "&|<>^",
                'x"y', '"', "a\\", "b c\\\\", "--prompt", "uno\ndos"]
        args += ["inicio" + "\\" * n + '"fin' for n in range(1, 6)]
        shutil.copy2(probe, self.cwd / "binarius-core.exe")
        self.call(*args, cli=client)  # Never use the working directory.
        shutil.copy2(probe, self.bin / "binarius-core.exe")
        got = self.call(*args, cli=client, code=513)
        self.assertEqual(got, [str(self.bin / client.name), *args])

    def test_long_command_line(self):
        # Requoting every simple token would exceed the Win32 command line limit.
        args = ["1234567"] * 3800
        shutil.copy2(probe, self.bin / "binarius-core.exe")
        got = self.call(*args, cli=client, code=513)
        self.assertEqual(got[1:], args)
        shutil.copy2(probe, self.bin / "binarius-serve.exe")
        got = self.call("translate", self.gguf.name, *args, code=513)
        self.assertEqual(got[1:], [str(self.gguf), *args])

    def test_server(self):
        self.call("native", self.native)
        shutil.copy2(probe, self.bin / "binarius-serve.exe")
        options = ["--model-id", 'valor "月"\\', "", "a\tb", "x & y", "--help"]
        options += ["a" + "\\" * n + '"b' for n in range(1, 6)]
        for mode, path in (("native", self.native), ("translate", self.gguf)):
            with self.subTest(mode=mode):
                got = self.call(mode, path.name, *options, code=513)
                self.assertEqual(got[1:], [str(path), *options])

    def test_convert(self):
        dest = "copia 月.binarius"
        self.call("convert", self.gguf, dest)
        shutil.copy2(probe, self.bin / "binarius-convert.exe")
        for verb, flags in (("build", []), ("plan", ["--plan"]), ("verify", ["--verify"])):
            got = self.call("convert", self.gguf.name, dest, *flags, code=513)
            self.assertEqual(got[1:], [verb, self.gguf.name, dest])
        self.call("convert", self.gguf, dest, "--bad")
        self.call("convert", self.gguf, "copy.gguf")
        self.assertFalse((self.cwd / dest).exists())

    def test_invalid(self):
        for tool in ("binarius-serve.exe", "binarius-convert.exe"):
            shutil.copy2(probe, self.bin / tool)
        self.call("native", self.gguf)
        self.call("translate", self.native)
        self.call("unknown", self.gguf)
        self.call("translate", "missing.gguf")
        for header in (b"", b"NINPRT\0\3", b"NINFER\0\2", b"NINFER\0", b"GGUF"):
            self.native.write_bytes(header)
            self.call("native", self.native)
        self.gguf.write_bytes(b"GGUX")
        self.call("translate", self.gguf)
        self.call("convert", self.gguf, "copy.binarius")
        for flag in ("-h", "--help"):
            self.assertIn(b"translate", self.call(flag, code=0).stdout)

    def test_unusable_neighbor(self):
        target = self.bin / "binarius-serve.exe"
        target.write_bytes(b"not an executable")
        self.call("translate", self.gguf)
        target.unlink()
        os.link(self.bin / launcher.name, target)
        self.assertIn(b"unavailable", self.call("native", self.native).stderr)


if __name__ == "__main__":
    unittest.main()
