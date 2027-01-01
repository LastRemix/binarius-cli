"""Resumable text tasks. Model output is data and is never executed."""

import re
import sqlite3
from contextlib import closing

from .chat import _endpoint, _turn


def configure(parser):
    parser.allow_abbrev = False
    from pathlib import Path
    parser.add_argument("model", nargs="?")
    parser.add_argument("goal", nargs="?")
    parser.add_argument("--workdir", type=Path, required=True, help="New private directory for a task, or existing task to open")
    parser.add_argument("--url", help="Local HTTP server (default http://127.0.0.1:8080)")
    parser.add_argument("--expect", help="Also require an exact answer, ignoring surrounding whitespace")
    parser.add_argument("--no-thinking", action="store_true")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--start", action="store_true", help="Approve a plan or retry a rejected result")
    actions.add_argument("--resume", action="store_true", help="Continue interrupted work, keeping approval gates")
    actions.add_argument("--show", action="store_true", help="Read saved progress without sending a request")


def _local(url):
    if not re.fullmatch(r"http://127\.0\.0\.1:[1-9][0-9]{0,4}/?", url):
        raise ValueError("Use http://127.0.0.1:PORT for Infinity")
    return _endpoint(url)


def _ask(row, prompt, limit):
    history = []
    _turn(_local(row["url"]), row["model"], prompt, history,
          {"max_tokens": limit, "temperature": 0, "enable_thinking": bool(row["thinking"])},
          "Answer the current text task directly. Never claim external actions or tool use.",
          None, local=True, emit=False)
    result = history[-1]["content"].strip()
    if not result:
        raise RuntimeError("Empty answer. Retry with --resume.")
    return result


def _advance(db, approve):
    # Keep a single writer through each turn. A failed turn rolls back to its own boundary.
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM task WHERE id=1").fetchone()
        if not row:
            raise ValueError("Missing Infinity task")
        state, goal = row["state"], row["goal"]
        if approve:
            if state not in ("waiting", "blocked"):
                raise ValueError("Use --resume for an interrupted task or --show to inspect it")
            db.execute("UPDATE task SET state='working' WHERE id=1")
        elif state == "planning":
            plan = _ask(row, "Write a brief plan for this task. Do not solve it yet.\n" + goal, 1024)
            db.execute("UPDATE task SET state='waiting', plan=? WHERE id=1", (plan,))
            return False
        elif state == "working":
            prompt = f"Complete the task. Give only the requested result.\nTask: {goal}\nApproved plan: {row['plan']}"
            if row["review"]:
                prompt += "\nPrevious review: " + row["review"]
            result = _ask(row, prompt, 2048)
            db.execute("UPDATE task SET state='reviewing', result=?, review=NULL WHERE id=1", (result,))
        elif state == "reviewing":
            if row["expected"] is not None and row["result"] != row["expected"]:
                review = "Exact answer mismatch"
            else:
                review = _ask(row, "Check the following answer against the task. Reply exactly PASS if correct, "
                              f"otherwise give one reason.\nTask: {goal}\nAnswer: {row['result']}", 512)
            db.execute("UPDATE task SET state=?, review=? WHERE id=1",
                       ("complete" if review == "PASS" else "blocked", review))
            return False
        elif state in ("waiting", "complete", "blocked"):
            return False
        else:
            raise ValueError("Unknown task state")
    return True


def run(args):
    root = args.workdir.expanduser().absolute()
    path = root / "task.sqlite3"
    create = not (args.start or args.resume or args.show)
    if create:
        if not (args.model and args.model.strip() and args.goal and args.goal.strip()):
            raise ValueError("Use infinity MODEL GOAL to plan, or --start, --resume or --show")
        if args.expect is not None and not args.expect.strip():
            raise ValueError("Expected a nonempty answer")
        url = args.url if args.url is not None else "http://127.0.0.1:8080"
        _local(url)
        root.mkdir(mode=0o700)
        path.touch(mode=0o600, exist_ok=False)
    elif any(x is not None for x in (args.url, args.expect, args.model, args.goal)) or args.no_thinking:
        raise ValueError("Open the original task with --workdir only")
    if root.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError("Expected an existing Infinity task in a real directory")
    try:
        mode = "ro" if args.show else "rw"
        with closing(sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True, timeout=0)) as db:
            db.row_factory = sqlite3.Row
            if create:
                with db:
                    db.execute("CREATE TABLE task(id INTEGER PRIMARY KEY, state TEXT, model TEXT, goal TEXT, "
                               "url TEXT, expected TEXT, thinking INTEGER, plan TEXT, result TEXT, review TEXT)")
                    db.execute("INSERT INTO task VALUES(1,'planning',?,?,?,?,?,NULL,NULL,NULL)",
                               (args.model, args.goal, url, args.expect.strip() if args.expect else None, not args.no_thinking))
            if not args.show:
                approve = args.start
                while _advance(db, approve):
                    approve = False
            row = db.execute("SELECT * FROM task WHERE id=1").fetchone()
            if row is None:
                raise ValueError("Missing task")
            for field in ("state", "model", "goal", "plan", "result", "review"):
                if row[field]:
                    print(field, "".join(c if c.isprintable() or c == "\n" else " " for c in row[field]))
            if row["state"] in ("waiting", "blocked"):
                print("Review the plan and use --start with the same --workdir to proceed.")
            return int(row["state"] == "blocked")
    except sqlite3.Error:
        raise RuntimeError("Task busy or invalid. Check --workdir and retry.") from None
