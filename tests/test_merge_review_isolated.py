"""The `loop.review` policy at `gates merge` step 1 (change
`review-provenance`, task 4.2).

Under `isolated`, step 1 refuses a change whose latest clean review row, for
any task or for the authored set, is not `via: subagent` (a row with no `via`
counts as inline). Under `recorded` (the default) it prints the inline count
and refuses nothing. A task not ticked on the branch with no clean review row
is not refused. Built on `MergeRepo`: real repositories, a bare origin, the real shim.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _merge_fixture import CHANGE, MergeRepo, combined  # noqa: E402
from _provenance_fixture import gates, payload  # noqa: E402

ISOLATED = "loop:\n  review: isolated\n"
INLINE_LINE = "ran inline"


class _Lane:
    """A change with one committed task and a proven head, ready for reviews."""

    def __init__(self, tmp, manifest_extra=""):
        self.tmp = Path(tmp)
        self.repo = MergeRepo(self.tmp, manifest_extra=manifest_extra)
        self.lane = self.repo.start_change(lane=True)
        self.repo.task_commit("thing.txt", "thing\n", "add the thing")
        self.repo.prove_head()
        self.n = 0

    def inline(self, *args):
        r = self.repo.gates("review", "record", "clean", *args, cwd=self.lane)
        assert r.returncode == 0, r.stdout + r.stderr

    def subagent(self, *args):
        self.n += 1
        transcript = self.tmp / f"agent-{self.n}.jsonl"
        transcript.write_text("{}\n")
        r = gates(self.lane, "review", "provenance",
                  stdin=json.dumps(payload(self.lane, "convention-review", f"agent-{self.n}", transcript)))
        assert r.returncode == 0, r.stdout + r.stderr
        self.inline(*args)

    def stop_without_verdict(self):
        """The reviewer subagent stops again on the same tree, its last message
        carrying no verdict (the payload's key left out)."""
        self.n += 1
        transcript = self.tmp / f"agent-{self.n}.jsonl"
        transcript.write_text("{}\n")
        r = gates(self.lane, "review", "provenance",
                  stdin=json.dumps(payload(self.lane, "convention-review", f"agent-{self.n}",
                                           transcript, message=None)))
        assert r.returncode == 0, r.stdout + r.stderr

    def legacy_row(self, task=None, scope=None):
        """A clean review row written before `via` existed: no such key."""
        self.repo.append_lane_row({"ts": "2026-11-01T00:00:00+00:00", "gate": "review", "exit": 0,
                                   "change": CHANGE, "task": task, "tree": "0" * 40,
                                   "attempt": 1, "scope": scope})


class TestIsolatedRefuses(unittest.TestCase):
    def test_an_inline_task_review_is_refused_naming_the_task(self):
        # Fails if an unwitnessed review passes a project that asked for isolation.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _Lane(tmp, ISOLATED)
            lane.inline("--task", "1.1")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 1, combined(r))
            self.assertIn("1.1", combined(r))
            self.assertIn("inline", combined(r))
            self.assertEqual(lane.repo.pushes(), 0)

    def test_an_inline_authored_set_review_is_refused_naming_the_set(self):
        # Fails if the authored-set review is exempt from the policy.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _Lane(tmp, ISOLATED)
            lane.inline("--scope", "authored")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 1, combined(r))
            self.assertIn("authored set", combined(r))

    def test_a_legacy_row_with_no_via_counts_as_inline(self):
        # Fails if a row written before this change reads as isolated, or as
        # an error, when the policy is turned on for an in-flight change.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _Lane(tmp, ISOLATED)
            lane.legacy_row(task="1.1")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 1, combined(r))
            self.assertIn("1.1", combined(r))

    def test_every_offender_is_named_in_one_refusal(self):
        # Fails if the refusal stops at the first offender and hides the rest.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _Lane(tmp, ISOLATED)
            lane.inline("--task", "1.1")
            lane.inline("--scope", "authored")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 1, combined(r))
            self.assertIn("1.1", combined(r))
            self.assertIn("authored set", combined(r))


class TestIsolatedPasses(unittest.TestCase):
    def test_a_later_subagent_review_supersedes_an_inline_one(self):
        # Fails if the check reads any row rather than the latest clean one,
        # so re-running the review as the subagent could never clear it.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _Lane(tmp, ISOLATED)
            lane.inline("--task", "1.1")
            lane.subagent("--task", "1.1")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 0, combined(r))

    def test_an_all_subagent_review_set_merges(self):
        # Fails if the policy refuses the case it exists to allow.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _Lane(tmp, ISOLATED)
            lane.subagent("--task", "1.1")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 0, combined(r))

    def test_an_unticked_task_with_no_clean_review_is_not_refused(self):
        # Fails if a task not ticked on the branch is refused for a missing review.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _Lane(tmp, ISOLATED)
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 0, combined(r))

    def test_an_inline_findings_row_is_not_a_clean_review(self):
        # Fails if a non-clean row is read as the review the policy judges.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _Lane(tmp, ISOLATED)
            lane.subagent("--task", "1.1")
            lane.stop_without_verdict()        # same tree, no verdict: findings stays inline
            r = lane.repo.gates("review", "record", "findings", "--task", "1.1", cwd=lane.lane)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("returned no verdict", r.stderr)
            # The latest *clean* row (the subagent's) is what is judged.
            m = lane.repo.merge()
            self.assertEqual(m.returncode, 0, combined(m))


class TestRecordedReportsOnly(unittest.TestCase):
    def test_the_default_prints_the_inline_count_and_does_not_refuse(self):
        # Fails if the default policy refuses (breaking hosts with no nested
        # subagents) or stays silent about how many reviews ran inline.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _Lane(tmp)
            lane.inline("--task", "1.1")
            lane.inline("--task", "2.1")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 0, combined(r))
            self.assertIn("gatedloop: merge — 2 review(s) ran inline "
                          "(loop.review: recorded; set isolated to refuse them)", combined(r))

    def test_an_explicit_recorded_behaves_as_the_default(self):
        # Fails if naming the default changes the behaviour.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _Lane(tmp, "loop:\n  review: recorded\n")
            lane.inline("--task", "1.1")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 0, combined(r))
            self.assertIn("1 review(s) ran inline", combined(r))

    def test_no_inline_reviews_prints_no_line(self):
        # Fails if the count line appears at 0.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _Lane(tmp)
            lane.subagent("--task", "1.1")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 0, combined(r))
            self.assertNotIn(INLINE_LINE, combined(r))

    def test_no_reviews_at_all_prints_no_line(self):
        # Fails if the absence of any review is reported as inline reviews.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _Lane(tmp)
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 0, combined(r))
            self.assertNotIn(INLINE_LINE, combined(r))


if __name__ == "__main__":
    unittest.main()
