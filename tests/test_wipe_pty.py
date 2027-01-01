"""Linux PTY integration checks for the checkout's CLI, using disposable data."""
import os
import select
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path

from binarius_cli.store import Store


ROOT = Path(__file__).resolve().parents[1]
PROMPT = b"Type ERASE to confirm: "


@unittest.skipUnless(sys.platform == "linux", "requires a Linux PTY")
class WipePtyTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="wipe-pty-", dir=ROOT)
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.registry = self.home / "synthetic registry"
        self.db = self.registry / "aliases.sqlite3"
        self.weights = {
            self.home / "outside.gguf": b"GGUF-outside",
            self.registry / "models" / "inside.gguf": b"GGUF-inside",
        }
        store = Store(self.registry)
        for index, (path, data) in enumerate(self.weights.items()):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            store.create(f"private-alias-{index}", path, options={"system": "private-value"})
        self.before = self.db.read_bytes()

    def invoke(self, *args, reply=None, redirect=None):
        env = {
            "HOME": str(self.home),
            "BINARIUS_HOME": str(self.registry),
            "TMPDIR": str(self.home),
            "SQLITE_TMPDIR": str(self.home),
            "PYTHONNOUSERSITE": "1",
            "PYTHONUTF8": "1",
        }
        cmd = [sys.executable, "-B", "-m", "binarius_cli", "self-destruct", *args]
        master, slave = os.openpty()
        try:
            self.assertTrue(os.isatty(slave))
            with subprocess.Popen(
                cmd, cwd=ROOT, env=env, start_new_session=True,
                stdin=subprocess.PIPE if redirect == "stdin" else slave,
                stdout=subprocess.PIPE if redirect == "stdout" else slave,
                stderr=subprocess.STDOUT,
            ) as child:
                try:
                    output = b""
                    if reply is not None:
                        # Never confirm until the CLI identifies this exact disposable database.
                        deadline = time.monotonic() + 10
                        while PROMPT not in output:
                            ready, _, _ = select.select(
                                [master], [], [], max(0, deadline - time.monotonic())
                            )
                            self.assertTrue(ready, "Timed out waiting for confirmation")
                            output += os.read(master, 4096)
                        self.assertIn(ascii(str(self.db)).encode(), output)
                        self.assertIn(b"2 aliases", output)
                        self.assertEqual(self.db.read_bytes(), self.before)
                        self.assertEqual(os.write(master, reply), len(reply))

                    piped = b"ERASE\n" if redirect == "stdin" else None
                    captured, _ = child.communicate(input=piped, timeout=10)
                    output += captured or b""
                    # Keep our slave open until the last read so Linux never returns EIO at EOF.
                    while select.select([master], [], [], 0)[0]:
                        output += os.read(master, 4096)
                finally:
                    if child.poll() is None:
                        child.kill()
        finally:
            os.close(slave)
            os.close(master)

        self.assertEqual(output.count(PROMPT), int(reply is not None))
        self.assertIn(ascii(str(self.db)).encode(), output)
        self.assertIn(b"2 aliases", output)
        self.assertNotIn(b"private-alias", output)
        self.assertNotIn(b"private-value", output)
        for path, data in self.weights.items():
            self.assertEqual(path.read_bytes(), data)
        return child.returncode, output

    def test_exact_confirmation(self):
        code, output = self.invoke(reply=b"ERASE\n")
        self.assertEqual(code, 0, output)
        self.assertIn(b"Erased 2 CLI aliases.", output)
        with closing(sqlite3.connect(self.db.as_uri() + "?mode=ro", uri=True)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM aliases").fetchone(), (0,))

    def test_cancel_keeps_registry(self):
        for reply in (b"erase\n", b"ERASE \n", b"\n", b"\x04"):
            with self.subTest(reply=reply):
                code, output = self.invoke(reply=reply)
                self.assertEqual(code, 2, output)
                self.assertIn(b"Canceled. No changes made.", output)
                self.assertEqual(self.db.read_bytes(), self.before)

    def test_rejects_either_redirected_stream(self):
        for stream in ("stdin", "stdout"):
            with self.subTest(stream=stream):
                code, output = self.invoke(redirect=stream)
                self.assertEqual(code, 2, output)
                self.assertIn(b"An interactive terminal is required", output)
                self.assertEqual(self.db.read_bytes(), self.before)

    def test_preview_does_not_prompt(self):
        code, output = self.invoke("--dry-run")
        self.assertEqual(code, 0, output)
        self.assertIn(b"No changes made.", output)
        self.assertEqual(self.db.read_bytes(), self.before)
