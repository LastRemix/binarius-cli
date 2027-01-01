"""Infinity recovery through the CLI, with synthetic tasks and no model server."""
import io
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from binarius_cli import infinity, main


class InfinityRecovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1])
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        env = patch.dict(os.environ, HOME=str(home), USERPROFILE=str(home),
                         BINARIUS_HOME=str(home / "registry"), SQLITE_TMPDIR=str(home))
        env.start()
        self.addCleanup(env.stop)
        self.root = home / "task with spaces"
        self.path = self.root / "task.sqlite3"
        self.prompts = []

    def cli(self, *args, replies=(), code=0):
        remaining = list(replies)

        def turn(endpoint, model, prompt, history, options, *extra, **flags):
            self.assertTrue(remaining, f"Unexpected turn for {args}")
            self.assertEqual(endpoint, "http://127.0.0.1:8122/v1/chat/completions")
            self.assertEqual(model, "synthetic")
            self.assertFalse(options["enable_thinking"])
            self.assertTrue(flags["local"])
            self.assertFalse(flags["emit"])
            self.prompts.append(prompt)
            reply = remaining.pop(0)
            if isinstance(reply, BaseException):
                raise reply
            history.append({"role": "assistant", "content": reply() if callable(reply) else reply})

        output = io.StringIO()
        argv = ["binarius", "infinity", "--workdir", str(self.root), *args]
        with patch.object(infinity, "_turn", turn), patch("sys.argv", argv), \
                redirect_stdout(output), redirect_stderr(output):
            actual = main.entry()
        self.assertEqual(actual, code, output.getvalue())
        self.assertFalse(remaining, f"Missing turn for {args}")
        return output.getvalue()

    def plan(self, reply, *, code=0):
        self.cli("synthetic", "Write done", "--expect", " done ", "--no-thinking",
                 "--url", "http://127.0.0.1:8122", replies=[reply], code=code)

    def show(self, state, plan=None, result=None, review=None):
        before = self.path.read_bytes()
        with patch.object(sqlite3, "connect", wraps=sqlite3.connect) as connect:
            text = self.cli("--show", code=int(state == "blocked"))
            connect.assert_called_once()
            self.assertEqual(connect.call_args.args[0], self.path.as_uri() + "?mode=ro")
            self.assertTrue(connect.call_args.kwargs["uri"])
        self.assertEqual(self.path.read_bytes(), before)
        expected = (state, plan, result, review)
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)) as db:
            rows = db.execute("SELECT state, plan, result, review FROM task").fetchall()
            self.assertEqual(rows, [expected])
        for key, value in zip(("state", "plan", "result", "review"), expected):
            lines = [line for line in text.splitlines() if line.startswith(key + " ")]
            self.assertEqual(lines, [] if value is None else [f"{key} {value}"])
        self.assertEqual("--start" in text, state in ("waiting", "blocked"))

    def test_planning_cut_does_not_approve(self):
        self.plan(KeyboardInterrupt(), code=130)
        self.show("planning")
        self.cli("--start", code=2)
        self.cli("--resume", replies=["make a list"])
        self.show("waiting", "make a list")
        self.cli("--resume")
        self.show("waiting", "make a list")
        self.assertEqual(self.prompts[0], self.prompts[1])

    def test_retry_failed_work_without_replanning(self):
        self.plan("approved outline")
        self.cli("--start", replies=[RuntimeError("interrupted work")], code=2)
        self.show("working", "approved outline")
        self.cli("--start", code=2)
        self.cli("--resume", replies=[" \n "], code=2)
        self.show("working", "approved outline")
        self.cli("--resume", replies=["done", "PASS"])
        self.assertEqual(self.prompts[1:4], [self.prompts[1]] * 3)
        self.assertIn("approved outline", self.prompts[1])
        self.show("complete", "approved outline", "done", "PASS")

    def test_interrupt_after_approval_and_before_review(self):
        self.plan("outline")
        advance = infinity._advance

        def cut_after_commit(db, approve):
            if advance(db, approve):
                raise KeyboardInterrupt
            self.fail("Expected a pending turn")

        with patch.object(infinity, "_advance", cut_after_commit):
            self.cli("--start", code=130)
            self.show("working", "outline")
            self.cli("--resume", replies=["done"], code=130)
            self.show("reviewing", "outline", "done")
        self.cli("--start", code=2)
        self.cli("--resume", replies=[KeyboardInterrupt()], code=130)
        self.show("reviewing", "outline", "done")
        self.cli("--resume", replies=["PASS"])
        self.assertEqual(self.prompts[-2], self.prompts[-1])
        self.assertIn("done", self.prompts[-1])
        self.show("complete", "outline", "done", "PASS")
        self.cli("--resume")
        self.cli("--start", code=2)

    def test_mismatch_and_rejection_require_separate_approvals(self):
        self.plan("outline")
        self.cli("--start", replies=["incorrect"], code=1)
        self.cli("--resume", code=1)
        self.show("blocked", "outline", "incorrect", "Exact answer mismatch")
        self.cli("--start", replies=["done", "needs context"], code=1)
        self.assertIn("Exact answer mismatch", self.prompts[-2])
        self.cli("--resume", code=1)
        self.show("blocked", "outline", "done", "needs context")
        self.cli("--start", replies=[KeyboardInterrupt()], code=130)
        self.cli("--resume", replies=["done", " PASS\n"])
        self.assertEqual(self.prompts[-3], self.prompts[-2])
        self.assertIn("needs context", self.prompts[-2])
        self.show("complete", "outline", "done", "PASS")

    def test_second_connection_during_active_turn(self):
        self.plan("outline")

        def competing_client():
            # A second connection opens while the first holds its real write reservation.
            self.show("working", "outline")
            for action in ("--resume", "--start"):
                self.assertIn("busy", self.cli(action, code=2))
            return "done"

        self.cli("--start", replies=[competing_client, "PASS"])
        self.assertEqual(len(self.prompts), 3)
        self.show("complete", "outline", "done", "PASS")

    def test_show_missing_task_and_reject_changed_inputs(self):
        self.cli("--show", code=2)
        self.assertFalse(self.root.exists())
        self.plan("outline")
        for action in ("--resume", "--show", "--start"):
            for override in (("--url", "http://127.0.0.1:8123"), ("--expect", "other"),
                             ("--no-thinking",), ("other", "new goal")):
                with self.subTest(action=action, override=override):
                    self.cli(action, *override, code=2)
        self.show("waiting", "outline")

    def test_cut_before_approval_commit_still_needs_start(self):
        self.plan("outline")
        connect = sqlite3.connect

        class InterruptedWriter(sqlite3.Connection):
            def execute(db, sql, *params):
                cursor = super().execute(sql, *params)
                if sql.strip().upper().startswith("UPDATE"):
                    raise KeyboardInterrupt
                return cursor

        def interrupted(*args, **kwargs):
            return connect(*args, **kwargs, factory=InterruptedWriter)

        with patch.object(sqlite3, "connect", interrupted):
            self.cli("--start", code=130)
        self.show("waiting", "outline")
        self.cli("--resume")
        self.show("waiting", "outline")
        self.cli("--start", replies=["done", "PASS"])
        self.show("complete", "outline", "done", "PASS")
