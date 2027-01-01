import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from binarius_cli import infinity


class Infinity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "first task"
        self.answers = ["Compute the product", "323", "PASS"]
        self.turns = []

        def turn(url, model, prompt, history, *args, **kw):
            self.turns.append((url, model, prompt))
            self.assertTrue(kw["local"])
            answer = self.answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            history.append({"content": answer})

        mock = patch.object(infinity, "_turn", turn)
        mock.start()
        self.addCleanup(mock.stop)

    def run_task(self, *args):
        from binarius_cli import main
        with patch("sys.argv", ["binarius", "infinity", "--workdir", str(self.path), *args]):
            with redirect_stdout(io.StringIO()) as text:
                status = main.main()
        return status, text.getvalue()

    def plan(self):
        return self.run_task("local", "What is 19 times 17?", "--expect", "323")

    def test_plan_approval_and_completed_replay(self):
        self.assertIn("Compute", self.plan()[1])
        self.assertIn("--start", self.run_task("--resume")[1])
        self.assertEqual(len(self.turns), 1)
        code, result = self.run_task("--start")
        self.assertEqual(code, 0)
        self.assertIn("323", result)
        self.assertIn("complete", result)
        self.assertIn("323", self.turns[-1][2])
        self.assertIn("Compute", self.turns[1][2])
        for mode in ("--resume", "--show"):
            self.assertEqual(self.run_task(mode), (code, result))
        self.assertEqual(len(self.turns), 3)

    def test_disconnect_before_review(self):
        self.plan()
        self.answers.insert(1, RuntimeError("offline"))
        with self.assertRaises(RuntimeError):
            self.run_task("--start")
        self.assertIn("323", self.run_task("--show")[1])
        self.assertIn("complete", self.run_task("--resume")[1])
        self.assertEqual(len(self.turns), 4)

    def test_rejected_review_requires_new_explicit_start(self):
        self.answers = ["plan", "323", "PASS? unsure", "323", "PASS"]
        self.plan()
        self.assertEqual(self.run_task("--start")[0], 1)
        self.assertIn("blocked", self.run_task("--resume")[1])
        self.assertEqual(len(self.turns), 3)
        self.assertEqual(self.run_task("--start")[0], 0)

    def test_model_cannot_override_expected_answer(self):
        self.answers = ["plan", "324", "PASS"]
        self.plan()
        code, out = self.run_task("--start")
        self.assertEqual(code, 1)
        self.assertIn("mismatch", out)

    def test_no_overwrite_or_remote(self):
        for url in ("http://example.org", "http://127.0.0.1:123@outside", "http://127.0.0.1:65536"):
            with self.assertRaises(ValueError):
                self.run_task("local", "goal", "--url", url)
        self.assertFalse(self.path.exists())
        self.plan()
        with self.assertRaises((ValueError, OSError)):
            self.plan()
        self.assertEqual(len(self.turns), 1)

    def test_failed_planning_resumes_at_plan_and_waits(self):
        self.answers.insert(0, RuntimeError("offline"))
        with self.assertRaises(RuntimeError):
            self.plan()
        self.assertIn("--start", self.run_task("--resume")[1])
        self.assertEqual(len(self.turns), 2)
        self.assertEqual(self.run_task("--start")[0], 0)

    def test_scrub_terminal_controls(self):
        self.answers[0] = "a\x1b[2J\rb\u0090"
        shown = self.plan()[1]
        for c in "\x1b\r\u0090":
            self.assertNotIn(c, shown)
