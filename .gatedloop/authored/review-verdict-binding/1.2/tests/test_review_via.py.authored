"""`via` on `review` rows (change `review-provenance`, task 2.1).

`gates review record` joins the tree it stamps against the change's
`review-provenance` rows (written by task 1.1's `gates review provenance`)
and records `via: subagent` on a match, `via: inline` otherwise, printing
which at the end of its existing line. Black-box, with real repositories.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _provenance_fixture import ProvRepo, gates  # noqa: E402


def _reviews(repo):
    return [x for x in repo.rows() if x["gate"] == "review"]


class TestViaPerTask(unittest.TestCase):
    def test_a_review_on_a_tree_with_provenance_is_subagent(self):
        # Fails if the row is not joined to the host's record, so an isolated
        # review reads like any other.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            self.assertEqual(repo.provenance().returncode, 0)
            r = repo.review("clean", "--task", "1.1")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(_reviews(repo)[-1]["via"], "subagent")
            line = r.stdout.strip().splitlines()[-1]
            self.assertIn("recorded convention review (clean) for task 1.1", line)
            self.assertTrue(line.endswith(" via: subagent"), line)

    def test_a_review_with_no_provenance_is_inline(self):
        # Fails if a review nobody witnessed is ever stamped as isolated.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            r = repo.review("clean", "--task", "1.1")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(_reviews(repo)[-1]["via"], "inline")
            self.assertTrue(r.stdout.strip().splitlines()[-1].endswith(" via: inline"), r.stdout)

    def test_a_findings_verdict_is_stamped_too(self):
        # Fails if only clean verdicts carry `via`: the merge policy reads the
        # latest clean row, but every row states how its review ran.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            self.assertEqual(repo.provenance(message="Reviewed.\n\nverdict: findings").returncode, 0)
            r = repo.review("findings", "--task", "1.1")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            row = _reviews(repo)[-1]
            self.assertEqual((row["exit"], row["via"]), (1, "subagent"))

    def test_provenance_for_another_tree_does_not_join(self):
        # Fails if the join ignores the tree, so a stale subagent run vouches
        # for a different staged state.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            self.assertEqual(repo.provenance().returncode, 0)
            repo.stage()                       # the index moves on: tree U
            r = repo.review("clean", "--task", "1.1")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(_reviews(repo)[-1]["via"], "inline")


class TestViaAuthoredScope(unittest.TestCase):
    def test_the_authored_set_review_is_stamped_subagent(self):
        # Fails if `--scope authored` rows skip the join.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            self.assertEqual(repo.provenance().returncode, 0)
            r = repo.review("clean", "--scope", "authored")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            row = _reviews(repo)[-1]
            self.assertEqual((row["scope"], row["via"]), ("authored", "subagent"))

    def test_the_authored_set_review_without_provenance_is_inline(self):
        # Fails if `--scope authored` rows default to anything but `inline`.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            r = repo.review("clean", "--scope", "authored")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            row = _reviews(repo)[-1]
            self.assertEqual((row["scope"], row["via"]), ("authored", "inline"))


class TestStagedAfterTheReview(unittest.TestCase):
    def test_more_staged_between_review_and_record_reads_inline(self):
        # Fails if staging after the subagent stopped still reads `subagent`:
        # the review saw a different tree than the one now being stamped.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            self.assertEqual(repo.provenance().returncode, 0)
            repo.stage()
            r = repo.review("clean", "--task", "1.2")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(_reviews(repo)[-1]["via"], "inline")

    def test_a_later_review_on_the_new_tree_with_its_own_provenance_is_subagent(self):
        # Fails if an earlier inline row sticks: each record joins afresh.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            self.assertEqual(repo.provenance().returncode, 0)
            repo.stage()
            repo.review("clean", "--task", "1.1")
            self.assertEqual(repo.provenance().returncode, 0)
            repo.review("clean", "--task", "1.1")
            self.assertEqual([x["via"] for x in _reviews(repo)], ["inline", "subagent"])


class TestViaOnOtherRows(unittest.TestCase):
    def test_a_non_review_row_carries_via_as_none(self):
        # Fails if `via` leaks onto rows that are not reviews, or is omitted
        # from them (the union rule: every row carries every key).
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            r = gates(repo.root, "run", "ci", "--task", "1.1")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            ci = [x for x in repo.rows() if x["gate"] == "ci"][-1]
            self.assertIn("via", ci)
            self.assertIsNone(ci["via"])

    def test_the_provenance_row_carries_via_as_none(self):
        # Fails if the provenance row claims how a review ran itself.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            self.assertEqual(repo.provenance().returncode, 0)
            row = [x for x in repo.rows() if x["gate"] == "review-provenance"][-1]
            self.assertIn("via", row)
            self.assertIsNone(row["via"])


if __name__ == "__main__":
    unittest.main()
