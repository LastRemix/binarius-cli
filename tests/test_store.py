"""Local alias contracts. All model files are header-only test doubles."""

import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from binarius_cli.store import Store


class StoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.root = self.base / "registry"
        self.store = Store(self.root)
        self.gguf = self.base / "café 月.gguf"
        self.gguf.write_bytes(b"GGUF")
        self.native = self.base / "tiny.binarius"
        self.native.write_bytes(b"NINFER\0\3")
        self.file = self.base / "Modelfile"

    def create_file(self, text, name="derived"):
        self.file.write_text(text, encoding="utf-8")
        self.store.create_file(name, self.file)
        return self.store.get(name)

    def test_persist_order_and_replace(self):
        self.assertEqual(self.store.list(), [])
        self.store.create("team/small:v1.2", self.gguf, options={"num_ctx": 32})
        self.store.create("a", self.native)
        other = Store(self.root)
        expected = [
            {"name": "a", "path": str(self.native), "options": {}},
            {"name": "team/small:v1.2", "path": str(self.gguf), "options": {"num_ctx": 32}},
        ]
        self.assertEqual(other.list(), expected)
        self.assertEqual(other.get("a"), expected[0])
        other.create("a", self.gguf, options={"temperature": 0})
        self.assertEqual(len(self.store.list()), 2)
        self.assertEqual(self.store.get("a")["path"], str(self.gguf))

    def test_copy_and_remove_only_metadata(self):
        options = {"stop": ["a"]}
        self.store.create("one", self.gguf, options=options)
        self.store.copy("one", "org/two:latest")
        options["stop"].append("b")
        self.store.create("one", self.native)
        item = self.store.get("org/two:latest")
        self.assertEqual(item["options"], {"stop": ["a"]})
        self.assertEqual(item["path"], str(self.gguf))
        self.assertFalse(list(self.root.rglob("*.gguf")))
        self.store.remove(["one", "org/two:latest"])
        self.assertEqual(self.store.list(), [])
        self.assertEqual(self.gguf.read_bytes(), b"GGUF")
        self.assertEqual(self.native.read_bytes(), b"NINFER\0\3")

    def test_each_operation_checks_names(self):
        self.store.create("ok", self.native)
        for bad in (
            "",
            ".",
            "..",
            "/root",
            "a/../b",
            "a/b/c",
            "owner/",
            "x:",
            "x:y:z",
            "a//b",
            "a:../x",
            "C:\\path",
            "bad\n",
            "a b",
            None,
        ):
            with self.subTest(name=bad):
                calls = [
                    (self.store.get, bad),
                    (self.store.create, bad, self.native),
                    (self.store.copy, "ok", bad),
                    (self.store.copy, bad, "ok"),
                    (self.store.remove, ["ok", bad]),
                ]
                for func, *args in calls:
                    with self.assertRaises(ValueError):
                        func(*args)
        self.assertEqual([x["name"] for x in self.store.list()], ["ok"])

    def test_invalid_source_cannot_replace_existing_alias(self):
        self.store.create("ok", self.gguf)
        for suffix, data in (
            ("gguf", b""),
            ("gguf", b"GGU"),
            ("gguf", b"gguf"),
            ("binarius", b"NINFER\0\2"),
            ("binarius", b"NINPRT\0\3"),
            ("binarius", b"GGUF"),
            ("txt", b"GGUF"),
        ):
            path = self.base / ("wrong." + suffix)
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                self.store.create("ok", path)
        for path in (self.base, self.base / "missing.gguf", self.root / ".." / self.gguf.name):
            with self.assertRaises((ValueError, OSError)):
                self.store.create("ok", path)
        self.assertEqual(self.store.get("ok")["path"], str(self.gguf))

    def test_non_json_options_cannot_overwrite(self):
        self.store.create("ok", self.native)
        for opts in ([], "not a mapping", {"v": object()}, {"v": float("nan")}):
            with self.assertRaises(ValueError):
                self.store.create("ok", self.gguf, options=opts)
        self.assertEqual(self.store.get("ok")["options"], {})

    def test_atomic_batch_remove_and_missing_source(self):
        self.store.create("ok", self.gguf)
        for names in ([], "ok", ["ok", "absent"]):
            with self.assertRaises(ValueError):
                self.store.remove(names)
        with self.assertRaises(ValueError):
            self.store.copy("missing", "ok")
        self.assertEqual(self.store.get("ok")["path"], str(self.gguf))

    def test_stale_alias_can_be_listed_and_removed(self):
        self.store.create("ok", self.native)
        self.native.write_bytes(b"invalid")
        with self.assertRaises(ValueError):
            self.store.get("ok")
        self.native.unlink()
        self.assertEqual(self.store.list()[0]["name"], "ok")
        self.store.remove(["ok"])

    def test_modelfile_local_and_literal_text(self):
        result = self.create_file(
            '# comment\nfrom "café 月.gguf"\nSYSTEM """line 1\n# line 2"""\n'
            "PARAMETER temperature 0.25\nPARAMETER num_ctx 512\n"
            'PARAMETER stop "END #1"\nPARAMETER stop "END #2"\n'
            'TEMPLATE """{{ .Prompt }}"""\nMESSAGE user Hello\n'
            'MESSAGE assistant """Hello\nworld"""\n'
        )
        self.assertEqual(result["path"], str(self.gguf))
        self.assertEqual(
            result["options"],
            {
                "temperature": 0.25,
                "num_ctx": 512,
                "stop": ["END #1", "END #2"],
                "system": "line 1\n# line 2",
                "template": "{{ .Prompt }}",
                "messages": [
                    {"role": "user", "content": "Hello"},
                    {"role": "assistant", "content": "Hello\nworld"},
                ],
            },
        )

    def test_modelfile_alias_is_snapshot(self):
        self.store.create(
            "owner/model:tag",
            self.native,
            options={
                "temperature": 1,
                "system": "old",
                "messages": [{"role": "user", "content": "a"}],
            },
        )
        result = self.create_file(
            "\ufeffFROM owner/model:tag\nPARAMETER temperature 0\n"
            "PARAMETER enable_thinking false\nMESSAGE assistant b\n"
        )
        self.assertEqual(result["path"], str(self.native))
        self.assertEqual(result["options"]["temperature"], 0)
        self.assertIs(result["options"]["enable_thinking"], False)
        self.assertEqual(result["options"]["system"], "old")
        self.assertEqual(len(result["options"]["messages"]), 2)
        self.assertEqual(len(self.store.get("owner/model:tag")["options"]["messages"]), 1)
        self.store.remove(["owner/model:tag"])
        self.assertEqual(self.store.get("derived"), result)

    def test_modelfile_errors_leave_alias_unchanged(self):
        self.store.create("derived", self.gguf)
        for text in (
            "",
            "# only",
            "SYSTEM no source",
            "FROM missing",
            "FROM tiny.binarius\nFROM tiny.binarius",
            "FROM ../tiny.binarius",
            "FROM https://example.invalid/model.gguf",
            "FROM tiny.binarius\nEXEC bad",
            'FROM tiny.binarius\nSYSTEM """open',
            "FROM tiny.binarius\nPARAMETER x",
            "FROM tiny.binarius\nMESSAGE invalid text",
            "FROM tiny.binarius\nPARAMETER system bad",
        ):
            with self.subTest(text=text), self.assertRaises((ValueError, OSError)):
                self.create_file(text)
        self.file.write_bytes(b"\xff")
        with self.assertRaises(ValueError):
            self.store.create_file("derived", self.file)
        self.assertEqual(self.store.get("derived")["path"], str(self.gguf))

    def test_no_input_or_driver_details_in_errors(self):
        marker = "private-example"
        with patch("binarius_cli.store.sqlite3.connect", side_effect=sqlite3.Error(marker)):
            with self.assertRaises(RuntimeError) as err:
                self.store.create("ok", self.gguf)
            self.assertNotIn(marker, str(err.exception))
        with self.assertRaises((ValueError, OSError)) as err:
            self.store.create("ok", self.base / (marker + ".gguf"))
        self.assertNotIn(marker, str(err.exception))
        with self.assertRaises(ValueError) as err:
            self.create_file("FROM tiny.binarius\nUNKNOWN " + marker)
        self.assertNotIn(marker, str(err.exception))

    def test_bad_path_types_are_validation_errors(self):
        with self.assertRaises(ValueError):
            self.store.create("ok", None)
        with self.assertRaises(ValueError):
            self.store.create_file("ok", None)
        self.assertEqual(self.store.list(), [])

    def test_model_header_instead_of_modelfile_stops_at_header(self):
        from io import BytesIO

        class HeaderOnly(BytesIO):
            def read(self, size=-1):
                if self.tell() or not 0 < size <= 8:
                    raise AssertionError("unexpected read past signature")
                return super().read(size)

        self.file.touch()
        for header in (b"GGUF", b"NINFER\0\3"):
            with patch.object(Path, "open", return_value=HeaderOnly(header)):
                with self.assertRaises(ValueError):
                    self.store.create_file("bad", self.file)

    def test_non_local_and_parent_references_rejected_before_open(self):
        for path in (
            r"\\server\share\model.gguf",
            "node/../model.gguf",
            r"some\..\model.gguf",
            "https://example.invalid/x.gguf",
        ):
            with (
                self.subTest(path=path),
                patch.object(Path, "resolve", side_effect=AssertionError("unexpected resolution")),
                self.assertRaises(ValueError),
            ):
                self.store.create("test", Path(path))

    def test_invalid_database_is_preserved(self):
        self.root.mkdir()
        data = self.root / "aliases.sqlite3"
        data.write_bytes(b"not a database")
        with self.assertRaises(RuntimeError):
            self.store.list()
        self.assertEqual(data.read_bytes(), b"not a database")

    def test_parallel_writers_keep_independent_entries(self):
        def write(i):
            Store(self.root).create(f"m{i}", self.native, options={"index": i})

        with ThreadPoolExecutor(max_workers=4) as workers:
            list(workers.map(write, range(12)))
        self.assertEqual(sorted(x["options"]["index"] for x in self.store.list()), list(range(12)))
