# SPDX-License-Identifier: MIT
"""Transactional local aliases. Model files are opened only for header checks."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path, PureWindowsPath

_PART = r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9_-])?"
_ALIAS = re.compile(rf"(?:{_PART}/)?{_PART}(?::{_PART})?")
_HEADERS = {".gguf": b"GGUF", ".binarius": b"NINFER\0\3"}


def _name(value: str) -> str:
    if not isinstance(value, str) or ".." in value or not _ALIAS.fullmatch(value):
        raise ValueError("Expected a local alias such as model or owner/model:tag")
    return value


def _local(value: Path | str) -> Path:
    if not isinstance(value, (str, Path)) or not value:
        raise ValueError("Expected a local file path")
    path = Path(value)
    # Check both separators even when a Modelfile moves between platforms.
    win = PureWindowsPath(path)
    if (
        ".." in win.parts
        or win.drive.startswith("\\")
        or (win.drive and not win.root)
        or ":" in str(path).removeprefix(win.drive)
        or "\0" in str(path)
    ):
        raise ValueError("Expected a local path without parent traversal")
    return path


def _model(path: Path) -> str:
    path = _local(path)
    header = _HEADERS.get(path.suffix)
    if header is None:
        raise ValueError("Expected a .gguf or .binarius file")
    try:
        target = path.resolve(strict=True)
        if target.suffix != path.suffix or not target.is_file():
            raise ValueError("Expected a regular model file")
        with target.open("rb") as stream:
            if stream.read(len(header)) != header:
                raise ValueError("Model signature does not match its extension")
    except (OSError, RuntimeError):
        raise OSError("Cannot open local model file") from None
    return str(target)


def _encode(options: dict) -> str:
    if not isinstance(options, dict):
        raise ValueError("Options must be a JSON object")
    try:
        data = json.dumps(options, allow_nan=False)
        if json.loads(data) != options:
            raise ValueError
        return data
    except (TypeError, ValueError, RecursionError):
        raise ValueError("Options must contain JSON values and string keys") from None


def _directives(text: str):
    lines = iter(text.splitlines())
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split(None, 1)
        if len(fields) != 2:
            raise ValueError("Missing Modelfile argument")
        op, text = fields[0].upper(), fields[1]
        key = None
        if op in ("PARAMETER", "MESSAGE"):
            fields = text.split(None, 1)
            if len(fields) != 2:
                raise ValueError("Expected a name and a value")
            key, text = fields[0].lower(), fields[1]

        quoted = text.startswith('"')
        if text.startswith('"""'):
            parts = []
            rest = text[3:]
            while True:
                part, sep, tail = rest.partition('"""')
                parts.append(part)
                if sep:
                    if tail.strip():
                        raise ValueError("Unexpected text after quoted value")
                    break
                rest = next(lines, None)
                if rest is None:
                    raise ValueError("Unterminated multiline value")
            text = "\n".join(parts)
        elif quoted:
            if len(text) < 2 or not text.endswith('"'):
                raise ValueError("Unterminated quoted value")
            # Do not treat backslashes in a Windows path as escape sequences.
            text = text[1:-1]
        yield op, key, text, quoted


def _apply(options: dict, directives) -> None:
    for op, key, value, quoted in directives:
        if op in ("SYSTEM", "TEMPLATE"):
            options[op.lower()] = value
        elif op == "MESSAGE":
            messages = options.setdefault("messages", [])
            if key not in ("user", "assistant", "system") or not isinstance(messages, list):
                raise ValueError("Invalid MESSAGE role or history")
            messages.append({"role": key, "content": value})
        elif op == "PARAMETER":
            if not re.fullmatch(r"[a-z][a-z0-9_]*", key) or key in (
                "messages",
                "template",
                "system",
            ):
                raise ValueError("Invalid PARAMETER name")
            if key == "stop":
                stops = options.setdefault("stop", [])
                if not isinstance(stops, list):
                    raise ValueError("Expected a list of stop strings")
                stops.append(value)
            elif not quoted and value.lower() in ("true", "false"):
                options[key] = value.lower() == "true"
            elif not quoted and re.fullmatch(r"[+-]?\d+", value):
                options[key] = int(value)
            elif not quoted and re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", value):
                options[key] = float(value)
            else:
                options[key] = value
        else:
            raise ValueError("Unsupported or duplicate Modelfile directive")


class Store:
    def __init__(self, root: Path):
        self.root = _local(root).absolute()

    @contextmanager
    def _db(self, *, write=False):
        try:
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            path = self.root / "aliases.sqlite3"
            if self.root.is_symlink() or path.is_symlink():
                raise ValueError("Invalid alias registry location")
            with closing(sqlite3.connect(path)) as db, db:
                # Serialize read-modify-write operations across CLI processes.
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                db.execute(
                    "CREATE TABLE IF NOT EXISTS aliases ("
                    "name TEXT PRIMARY KEY, path TEXT NOT NULL, options TEXT NOT NULL)"
                )
                yield db
        except sqlite3.Error:
            raise RuntimeError("Cannot access the local alias registry") from None
        except (OSError, UnicodeError):
            raise OSError("Cannot access local files") from None

    @staticmethod
    def _record(row) -> dict:
        if row is None:
            raise ValueError("Unknown local alias")
        name, path, data = row
        try:
            options = json.loads(data)
            if (
                not isinstance(options, dict)
                or not isinstance(path, str)
                or not Path(path).is_absolute()
            ):
                raise ValueError
            return {"name": _name(name), "path": str(_local(path)), "options": options}
        except (TypeError, ValueError, RecursionError):
            raise RuntimeError("Invalid local alias record") from None

    def _lookup(self, db, name):
        row = db.execute(
            "SELECT name, path, options FROM aliases WHERE name = ?", (_name(name),)
        ).fetchone()
        return self._record(row)

    @staticmethod
    def _put(db, name, source, options):
        db.execute(
            "INSERT OR REPLACE INTO aliases (name, path, options) VALUES (?, ?, ?)",
            (_name(name), _model(source), _encode(options)),
        )

    def create(self, name: str, source: Path, *, options=None) -> None:
        with self._db(write=True) as db:
            self._put(db, name, source, {} if options is None else options)

    def get(self, name: str) -> dict:
        with self._db() as db:
            result = self._lookup(db, name)
        result["path"] = _model(Path(result["path"]))
        return result

    def list(self) -> list[dict]:
        # Keep stale aliases visible so that users can still remove them.
        with self._db() as db:
            rows = db.execute("SELECT name, path, options FROM aliases ORDER BY name")
            return [self._record(row) for row in rows]

    def copy(self, source: str, dest: str) -> None:
        with self._db(write=True) as db:
            old = self._lookup(db, source)
            self._put(db, dest, Path(old["path"]), old["options"])

    def remove(self, names: list[str]) -> None:
        if not isinstance(names, list) or not names:
            raise ValueError("Expected a non-empty list of aliases")
        with self._db(write=True) as db:
            for name in dict.fromkeys(_name(item) for item in names):
                if not db.execute("DELETE FROM aliases WHERE name = ?", (name,)).rowcount:
                    raise ValueError("Unknown local alias")

    def create_file(self, name: str, modelfile: Path) -> None:
        _name(name)
        file = _local(modelfile)
        try:
            if not file.is_file():
                raise ValueError("Expected a regular Modelfile")
            with file.open("rb") as stream:
                # A model can be many GiB. Reject an accidental input before
                # reading it as a UTF-8 configuration file.
                prefix = stream.read(8)
                if prefix.startswith((b"GGUF", b"NINFER", b"NINPRT")):
                    raise ValueError("Expected a Modelfile, not model data")
                text = (prefix + stream.read()).decode("utf-8-sig")
        except UnicodeError:
            raise ValueError("Modelfile must be UTF-8") from None
        except OSError:
            raise OSError("Cannot open local Modelfile") from None
        directives = _directives(text)
        op, _, base, _ = next(directives, (None, None, None, None))
        if op != "FROM" or not base or "\0" in text:
            raise ValueError("Modelfile must start with FROM")
        with self._db(write=True) as db:
            if Path(base).suffix in _HEADERS:
                source = file.parent / _local(base)
                options = {}
            else:
                parent = self._lookup(db, base)
                source = Path(parent["path"])
                options = parent["options"]
            _apply(options, directives)
            self._put(db, name, source, options)
