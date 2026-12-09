"""A ticked task with no clean review at `gates merge` step 1 (change
`preserve-oracle-gaps`, D4, at the merge).

A task is ticked on the branch when the head's `tasks.md` checks it and the
merge target's copy does not, or, when the target's copy cannot be read,
whenever the head checks it. Under `loop.review: isolated` step 1 refuses
each such task with no clean review row; under `recorded` (or no key) it
refuses none and prints how many there are. Built on `ReviewLane` (a
`MergeRepo` with two open tasks): the merge is git's, so these tests sit on
the git layer on purpose. The ticks are committed with the task, past any
commit hook, as a commit made outside an agent session would be.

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

from _merge_fixture import combined, git  # noqa: E402
from _review_at_commit_fixture import TASKS_REL, ReviewLane  # noqa: E402

REFUSAL = "refuses a ticked task with no clean review"
ADVISORY = "ticked task(s) have no clean review"


def _committed(tmp, *ticks: str, manifest_extra: str | None = None) -> ReviewLane:
    """The lane with `ticks` written before the task commit, so they are
    committed with it, and the head proven."""
    lane = ReviewLane(tmp) if manifest_extra is None else ReviewLane(tmp, manifest_extra)
    for task in ticks:
        lane.tick(task)
    lane.repo.task_commit("thing.txt", "thing\n", "the task")
    lane.repo.prove_head()
    return lane


class TestIsolatedRefusesAMissingReview(unittest.TestCase):
    def test_a_ticked_task_with_no_review_is_refused(self):
        # Fails if a task committed without any review reaches main under a
        # policy that refuses even an inline one.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _committed(tmp, "1.1")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 1, combined(r))
            self.assertIn(f"{REFUSAL}: 1.1", combined(r))
            self.assertEqual(lane.repo.pushes(), 0)

    def test_the_target_plan_unreadable_counts_every_checked_task(self):
        # Fails if an unreadable target copy reads as "nothing ticked", so
        # removing the plan from the target waves every task through.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _committed(tmp, "1.1")
            primary = lane.repo.primary
            git(primary, "rm", "-q", TASKS_REL)
            git(primary, "commit", "-q", "-m", "the target drops the plan")
            git(primary, "push", "-q", "origin", "HEAD:main")
            lane.repo.push_log.write_text("")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 1, combined(r))
            self.assertIn(f"{REFUSAL}: 1.1", combined(r))


class TestIsolatedLeavesAlone(unittest.TestCase):
    def test_every_ticked_task_with_an_isolated_clean_review_merges(self):
        # Fails if a reviewed ticked task is refused as missing its review.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _committed(tmp, "1.1", "1.2")
            lane.subagent("clean", "1.1")
            lane.subagent("clean", "1.2")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 0, combined(r))
            self.assertNotIn(REFUSAL, combined(r))

    def test_an_unticked_task_with_no_review_is_not_refused(self):
        # Fails if a task the branch did not tick is asked for a review.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _committed(tmp)
            r = lane.repo.merge()
            self.assertNotIn(REFUSAL, combined(r))


class TestRecordedReportsMissingReviews(unittest.TestCase):
    def test_the_default_counts_ticked_tasks_with_no_review_and_proceeds(self):
        # Fails if the default refuses (new adopter-facing behaviour must stay
        # opt-in) or stays silent about ticked tasks nobody reviewed.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _committed(tmp, "1.1", "1.2", manifest_extra="")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 0, combined(r))
            self.assertIn("gatedloop: merge — 2 ticked task(s) have no clean review "
                          "(loop.review: recorded; set isolated to refuse them)", combined(r))
            self.assertNotIn(REFUSAL, combined(r))

    def test_every_ticked_task_reviewed_prints_no_line(self):
        # Fails if the advisory line appears at a count of 0.
        with tempfile.TemporaryDirectory() as tmp:
            lane = _committed(tmp, "1.1", "1.2", manifest_extra="")
            lane.inline("clean", "1.1")
            lane.subagent("clean", "1.2")
            r = lane.repo.merge()
            self.assertEqual(r.returncode, 0, combined(r))
            self.assertNotIn(ADVISORY, combined(r))


if __name__ == "__main__":
    unittest.main()
