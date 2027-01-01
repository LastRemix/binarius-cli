"""The command may affect only the synthetic alias registry in this directory."""
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing, redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from binarius_cli import main
from binarius_cli.store import Store


class WipeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "private folder"
        self.db = self.root / "aliases.sqlite3"
        self.store = Store(self.root)
        self.model = self.root.parent / "outside.gguf"
        self.model.write_bytes(b"GGUF")

    def invoke(self, *args, tty=True, reply="ERASE", output_tty=None):
        output = StringIO()
        if output_tty is None:
            output_tty = tty
        with patch.dict(os.environ, HOME=str(self.model.parent), USERPROFILE=str(self.model.parent),
                        BINARIUS_HOME=str(self.root)), \
             patch.object(sys, "argv", ["binarius", "self-destruct", *args]), \
             patch.object(sys, "stdin", StringIO("ERASE\n")), \
             redirect_stdout(output), redirect_stderr(output), \
             patch.object(sys.stdin, "isatty", return_value=tty), \
             patch.object(output, "isatty", return_value=output_tty), \
             patch("builtins.input", side_effect=reply if callable(reply) else None,
                   return_value=reply) as ask:
            code = main.entry()
        result = output.getvalue()
        self.assertNotIn("SECRET", result)
        return code, result, ask.call_count

    def seed(self):
        self.store.create("SECRET", self.model, options={"system": "SECRET"})
        self.store.copy("SECRET", "other")

    def test_absent(self):
        self.assertEqual(self.invoke("--dry-run")[0], 0)
        self.assertEqual(self.invoke()[0], 0)
        self.assertFalse(self.root.exists())

    def test_preview_no_change(self):
        self.seed()
        before = self.db.read_bytes()
        code, text, calls = self.invoke("--dry-run", tty=False)
        self.assertEqual((code, calls), (0, 0))
        self.assertIn("2 aliases", text)
        self.assertIn("models", text.lower())
        self.assertEqual(self.db.read_bytes(), before)

    def test_no_pipe_or_fuzzy_confirmation(self):
        self.seed()
        for tty, reply in [(False, "ERASE"), (True, "erase"), (True, " ERASE"), (True, "")]:
            self.assertNotEqual(self.invoke(tty=tty, reply=reply)[0], 0)
            self.assertEqual(len(self.store.list()), 2)

    def test_confirmed_only_registry_and_repeat(self):
        self.seed()
        path = self.root / "models" / "saved.gguf"
        path.parent.mkdir()
        path.write_bytes(b"GGUF")
        self.store.create("local", path, options={"messages": [{"role":"user","content":"SECRET"}]})
        extra = self.root / "notes"
        extra.write_text("retain")
        self.assertEqual(self.invoke()[0], 0)
        self.assertEqual(self.store.list(), [])
        self.assertEqual(self.invoke()[2], 0)
        self.assertEqual(self.model.read_bytes(), b"GGUF")
        self.assertEqual(path.read_bytes(), b"GGUF")
        self.assertEqual(extra.read_text(), "retain")

    def test_concurrent_update(self):
        self.seed()
        def changed(*args):
            self.store.remove(["other"])
            self.store.copy("SECRET", "new")
            return "ERASE"
        self.assertNotEqual(self.invoke(reply=changed)[0], 0)
        self.assertEqual(len(self.store.list()), 2)

    def test_managed_server_is_untouched(self):
        self.seed()
        with patch.object(main.runtime, "running", return_value=iter([(None, {})])):
            self.assertNotEqual(self.invoke()[0], 0)
        self.assertEqual(len(self.store.list()), 2)

    def test_shared_file_refused(self):
        self.seed()
        os.link(self.db, self.root.parent / "linked")
        self.assertNotEqual(self.invoke()[0], 0)
        self.assertEqual(len(self.store.list()), 2)

    def test_foreign_trigger_refused(self):
        self.seed()
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript("CREATE TABLE extra(v); INSERT INTO extra VALUES(1); "
                             "CREATE TRIGGER other AFTER DELETE ON aliases BEGIN DELETE FROM extra; END;")
            self.assertNotEqual(self.invoke()[0], 0)
            self.assertEqual(db.execute("SELECT v FROM extra").fetchone(), (1,))
        self.assertEqual(len(self.store.list()), 2)

    def test_eof(self):
        self.seed()
        def interrupted(*args):
            raise EOFError()
        self.assertNotEqual(self.invoke(reply=interrupted)[0], 0)
        self.assertEqual(len(self.store.list()), 2)

    def test_unexpected_trigger_with_similar_prefix(self):
        self.seed()
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript("CREATE TRIGGER sqliteXtest AFTER DELETE ON aliases BEGIN SELECT 1; END;")
        self.assertNotEqual(self.invoke()[0], 0)
        self.assertEqual(len(self.store.list()), 2)

    def test_stop_required_if_server_starts_after_prompt(self):
        self.seed()
        with patch.object(main.runtime, "running", side_effect=[iter([]), iter([(None, {})])]):
            self.assertNotEqual(self.invoke()[0], 0)
        self.assertEqual(len(self.store.list()), 2)

    def test_linked_directory(self):
        self.seed()
        actual = self.root
        self.root = actual.parent / "shortcut"
        try:
            self.root.symlink_to(actual, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        if not self.root.exists() and not os.path.lexists(self.root):
            self.skipTest("Host did not create the requested directory link")
        self.assertTrue((self.root / "aliases.sqlite3").samefile(self.db))
        self.assertNotEqual(self.invoke()[0], 0)
        self.assertEqual(len(self.store.list()), 2)

    def test_rollback_with_locked_db(self):
        self.seed()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("BEGIN IMMEDIATE")
            self.assertNotEqual(self.invoke()[0], 0)
        self.assertEqual(len(self.store.list()), 2)

    def test_reparse_point_in_parent(self):
        self.seed()
        original = type(self.root).lstat
        from types import SimpleNamespace

        def reparse(path):
            if path == self.root:
                return SimpleNamespace(st_mode=original(path).st_mode, st_file_attributes=0x400)
            return original(path)

        with patch.object(type(self.root), "lstat", reparse):
            self.assertNotEqual(self.invoke()[0], 0)
        self.assertEqual(len(self.store.list()), 2)

    def test_other_table_with_same_column_names_is_preserved(self):
        self.root.mkdir()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE aliases(name TEXT, path TEXT, options BLOB)")
            db.execute("INSERT INTO aliases VALUES ('SECRET', 'other', X'01')")
        before = self.db.read_bytes()
        for args in (("--dry-run",), ()):
            with self.subTest(args=args):
                code, _, calls = self.invoke(*args)
                self.assertEqual((code, calls), (2, 0))
                self.assertEqual(self.db.read_bytes(), before)

    def test_pending_recovery_files_are_untouched(self):
        self.seed()
        before = self.db.read_bytes()
        for suffix in ("-journal", "-wal", "-shm"):
            with self.subTest(suffix=suffix):
                sidecar = self.db.with_name(self.db.name + suffix)
                sidecar.write_bytes(b"synthetic")
                try:
                    for args in (("--dry-run",), ()):
                        code, _, calls = self.invoke(*args)
                        self.assertEqual((code, calls), (2, 0))
                        self.assertEqual(self.db.read_bytes(), before)
                        self.assertEqual(sidecar.read_bytes(), b"synthetic")
                finally:
                    sidecar.unlink()

    def test_interrupted_confirmation(self):
        self.seed()
        before = self.db.read_bytes()

        def cancel(*args):
            raise KeyboardInterrupt

        code, _, calls = self.invoke(reply=cancel)
        self.assertEqual((code, calls), (130, 1))
        self.assertEqual(self.db.read_bytes(), before)

    def test_single_stale_alias_then_empty_registry(self):
        self.store.create("SECRET", self.model)
        self.model.rename(self.model.with_suffix(".moved"))
        code, text, calls = self.invoke()
        self.assertEqual((code, calls), (0, 1))
        self.assertIn("Erased 1 CLI alias.", text)
        self.assertEqual(self.model.with_suffix(".moved").read_bytes(), b"GGUF")
        code, text, calls = self.invoke(tty=False)
        self.assertEqual((code, calls), (0, 0))
        self.assertIn("0 aliases", text)

    def test_rollback_when_commit_is_blocked(self):
        self.seed()
        original = self.store.list()
        with closing(sqlite3.connect(self.db)) as reader:
            # A shared read lock allows BEGIN IMMEDIATE and DELETE but blocks COMMIT.
            reader.execute("PRAGMA journal_mode=DELETE").fetchone()
            reader.execute("BEGIN")
            reader.execute("SELECT count(*) FROM aliases").fetchone()
            code, message, calls = self.invoke()
            self.assertEqual((code, calls), (2, 1))
            self.assertNotIn("Erased", message)
        self.assertEqual(self.store.list(), original)

    def test_redirected_input_or_output_skips_confirmation(self):
        self.seed()
        before = self.db.read_bytes()
        for tty in (False, True):
            with self.subTest(stdin=tty):
                code, _, calls = self.invoke(tty=tty, output_tty=not tty)
                self.assertEqual((code, calls), (2, 0))
                self.assertEqual(self.db.read_bytes(), before)

    @unittest.skipIf(sqlite3.sqlite_version_info < (3, 31), "SQLite lacks generated columns")
    def test_additional_generated_field_is_not_a_cli_registry(self):
        self.seed()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("ALTER TABLE aliases ADD COLUMN extra TEXT AS (name) VIRTUAL")
        before = self.db.read_bytes()
        code, _, calls = self.invoke()
        self.assertEqual((code, calls), (2, 0))
        self.assertEqual(self.db.read_bytes(), before)
