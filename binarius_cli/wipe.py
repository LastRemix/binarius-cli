# SPDX-License-Identifier: MIT
"""Erase CLI alias records only. Never follow a path stored in a record."""

import os
import sqlite3
import stat
import sys
from contextlib import closing

from . import runtime


def _identity(path):
    for item in (path, *path.parents):
        if item.is_symlink() or getattr(item.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Refusing a linked registry location")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Refusing a shared or non-regular registry")
    for suffix in ("-journal", "-shm", "-wal"):
        if os.path.lexists(str(path) + suffix):
            raise ValueError("Registry is busy or needs recovery. Close other clients first.")
    return info.st_dev, info.st_ino


def _available(root):
    if next(runtime.running(root), None) is not None:
        raise ValueError("Stop managed servers first. No aliases erased.")


def wipe_aliases(store, *, dry_run):
    path = store.root / "aliases.sqlite3"
    if not os.path.lexists(path):
        print("No CLI registry. Nothing to erase.")
        return
    identity = _identity(path)
    uri = path.as_uri() + ("?mode=ro" if dry_run else "?mode=rw")
    try:
        with closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            version = db.execute("PRAGMA data_version").fetchone()
            schema = db.execute(
                "SELECT type,name FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'"
            ).fetchall()
            # Match Store._db's column definitions before asking for confirmation.
            # table_info omits generated columns. table_xinfo includes them.
            if schema != [("table", "aliases")] or db.execute(
                "PRAGMA table_xinfo(aliases)"
            ).fetchall() != [
                # cid, name, type, notnull, default, primary key, hidden
                (0, "name", "TEXT", 0, None, 1, 0),
                (1, "path", "TEXT", 1, None, 0, 0),
                (2, "options", "TEXT", 1, None, 0, 0),
            ]:
                raise ValueError("Unexpected database. No changes made.")
            count = db.execute("SELECT count(*) FROM aliases").fetchone()[0]
            noun = "alias" if count == 1 else "aliases"
            print(f"CLI registry: {ascii(str(path))}")
            print(f"{count} {noun}, including their settings and saved chats.")
            print("Keeps models, exports, credentials and other apps. No secure disk wipe.")
            if dry_run or not count:
                print("No changes made.")
                return
            _available(store.root)
            if not sys.stdin.isatty() or not sys.stdout.isatty():
                raise ValueError("An interactive terminal is required. Use --dry-run to preview.")
            try:
                answer = input("Cannot undo. Type ERASE to confirm: ")
            except EOFError:
                answer = ""
            if answer != "ERASE":
                raise ValueError("Canceled. No changes made.")
            _available(store.root)
            with db:
                db.execute("PRAGMA secure_delete=ON")
                db.execute("BEGIN IMMEDIATE")
                if _identity(path) != identity or db.execute("PRAGMA data_version").fetchone() != version:
                    raise ValueError("Registry changed. Review it again.")
                if db.execute("DELETE FROM aliases").rowcount != count:
                    raise ValueError("Registry changed. No changes made.")
    except sqlite3.Error:
        raise RuntimeError("Could not confirm CLI registry erasure. Check with --dry-run.") from None
    print(f"Erased {count} CLI {noun}.")
