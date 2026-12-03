"""The test author's side of a preserve task: the brief, the handoff and the
placement (openspec change `preserve-oracle`, design D6).

A task tagged `[oracle: <gate> preserve]` gets a NO-TESTS reason and nothing
else: the brief says so, the handoff refuses held tests or a
CHARACTERIZATION reason for it and records its NO-TESTS, and its placement
places nothing and names the gate that must stay green.

Real repositories (`_preserve_fixture.PreserveRepo`), driven through the shim.
Stdlib only, per `zero-dep-shim`.

Run with:  python3 -m unittest discover -s tests
"""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _merge_fixture import CHANGE, combined, git  # noqa: E402
from _preserve_fixture import HELD, HOLDING, PreserveRepo  # noqa: E402

GUARD = "def test_parse_guard():\n    assert parse('a') == ['a']\n"


class TestTheBrief(unittest.TestCase):
    """Regression guarded: an author told to write red tests for a refactor."""

    def test_the_brief_lists_the_task_as_preserve_on_its_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp))
            r = repo.gates("tests", "brief", CHANGE, cwd=repo.lane)
            self.assertEqual(r.returncode, 0, combined(r))
            line = next((x for x in r.stdout.splitlines() if x.startswith("2.1:")), "")
            self.assertIn("preserve on `unit`", line, r.stdout)
            self.assertIn("NO-TESTS", line)


class TestTheHandoff(unittest.TestCase):
    """Regressions guarded: tests handed off for a task whose plan places
    none, a refused handoff leaving a row behind, and the task's own
    reason refused as if it needed tests."""

    def test_tests_or_a_characterization_reason_are_refused_and_nothing_is_recorded(self):
        cases = {
            "held tests": {"tests/test_parser_guard.py": GUARD},
            "a characterization reason": {"tests/test_parser_guard.py": GUARD,
                                          "CHARACTERIZATION": "pins today's parse\n"},
        }
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp))
            for name, held in cases.items():
                with self.subTest(name):
                    shutil.rmtree(repo.lane / HOLDING, ignore_errors=True)
                    repo.hold({**HELD, "2.1": held})
                    r = repo.handoff()
                    out = combined(r)
                    self.assertNotEqual(r.returncode, 0, out)
                    for wanted in ("2.1", "unit preserve", "places no tests"):
                        self.assertIn(wanted, out)
                    self.assertEqual(repo.handoff_rows(), [])

    def test_a_no_tests_reason_is_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp))
            repo.hold(HELD)
            r = repo.handoff()
            self.assertEqual(r.returncode, 0, combined(r))
            self.assertEqual(len(repo.handoff_rows()), 1)


class TestThePlacement(unittest.TestCase):
    """Regression guarded: a preserve task placed with no word of the rule it
    now runs under, or with files written."""

    def test_placing_a_preserve_task_places_nothing_and_names_the_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp))
            repo.author()
            repo.must("task", "start", "2.1")
            r = repo.gates("tests", "place", "2.1", cwd=repo.lane)
            out = combined(r)
            self.assertEqual(r.returncode, 0, out)
            self.assertIn("gates run unit --task 2.1", out)
            self.assertIn("test path", out.lower())
            changed = [x.split(None, 1)[1] for x in git(repo.lane, "status", "--porcelain",
                                                        "--untracked-files=all").splitlines()
                       if x.strip()]
            self.assertEqual([p for p in changed if not p.startswith(".gatedloop/")], [],
                             "placing a preserve task writes no file outside gatedloop's state")


if __name__ == "__main__":
    unittest.main()
