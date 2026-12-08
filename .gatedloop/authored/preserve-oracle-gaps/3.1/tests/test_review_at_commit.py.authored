"""Under `loop.review: isolated`, a commit that ticks a task needs that
task's isolated clean review on the staged tree (change
`preserve-oracle-gaps`, D4, at the commit).

`gates discipline check-commit` is what both commit hooks run, so each case
calls it on the staged tree; one case drives `hooks/gate-commit.sh` itself to
show the refusal reaches the agent's commit. Built on `ReviewLane` (a
`MergeRepo` with two open tasks): real repositories and the real shim, since
the condition reads the staged index, `HEAD`'s plan and the branch, which no
cheaper layer holds.

Every case stages a source edit (`thing.txt`) with the tick and a green `ci`,
unless it says otherwise; the two `loop.ci-at: ready` cases stage it
with a green `unit --task 1.1` and no `ci` run.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _merge_fixture import REPO, combined, git  # noqa: E402
from _review_at_commit_fixture import TASKS_REL, ReviewLane  # noqa: E402

GATE_COMMIT_HOOK = REPO / "hooks" / "gate-commit.sh"

OPENING = ("gatedloop: `loop.review: isolated` refuses a commit that ticks a task "
           "without its clean isolated review:")
TASK_LINE = re.compile(r"^  - \d+\.\d+: ")
TASK_ID = re.compile(r"\b\d+\.\d+\b")

# A global `unit` gate beside `ci`: `loop.ci-at: ready` requires one, and
# `MergeRepo`'s base manifest declares only `ci`.
CI_AND_UNIT = 'gatesVersion: 1\ngates:\n  ci: "true"\n  unit: "true"\n'
CI_AT_READY = "loop:\n  ci-at: ready\n  review: isolated\n"


def _ticking(lane: ReviewLane, *tasks: str) -> None:
    """A source edit and the ticks of `tasks`, staged, with `ci` green."""
    lane.write("thing.txt", "thing\n")
    for task in tasks or ("1.1",):
        lane.tick(task)
    lane.stage()
    lane.ci()


class TestIsolatedRefusesATickingCommit(unittest.TestCase):
    def assert_refused(self, r, *needles: str) -> None:
        out = combined(r)
        self.assertEqual(r.returncode, 1, out)
        for needle in needles:
            self.assertIn(needle, out)

    def test_no_review_recorded(self):
        # Fails if a ticking commit passes with no review at all, so skipping
        # the review costs less than running it inline.
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp)
            _ticking(lane)
            self.assert_refused(lane.check_commit(), "1.1", "no review recorded")

    def test_the_refusal_lists_each_task_then_a_remedy_naming_none(self):
        # Fails if the refusal loses D4's shape: its opening line, one
        # `  - <N.M>: <reason>` line per task, then a remedy line that names
        # no task id (one that did would read as a fix for that task only).
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp)
            _ticking(lane)
            r = lane.check_commit()
            self.assert_refused(r, OPENING)
            lines = combined(r).splitlines()
            at = next(i for i, line in enumerate(lines) if OPENING in line)
            after = [line for line in lines[at + 1:] if line.strip()]
            self.assertEqual(after[0], "  - 1.1: no review recorded", lines)
            rest = [line for line in after[1:] if not TASK_LINE.match(line)]
            self.assertTrue(rest, f"no remedy line after the task lines: {lines}")
            self.assertIsNone(TASK_ID.search(rest[0]), rest[0])

    def test_the_latest_review_had_findings(self):
        # Fails if any clean row clears the task rather than its latest one.
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp)
            _ticking(lane)
            lane.subagent("clean", "1.1")
            lane.subagent("findings", "1.1")
            lane.stage_ledger()
            self.assert_refused(lane.check_commit(), "1.1", "findings")

    def test_an_inline_review(self):
        # Fails if an unwitnessed review clears a commit the project isolated.
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp)
            _ticking(lane)
            lane.inline("clean", "1.1")
            lane.stage_ledger()
            self.assert_refused(lane.check_commit(), "1.1", "ran inline")

    def test_a_review_of_another_tree(self):
        # Fails if a review recorded before a later source edit still clears
        # the commit: the reviewer never saw what is committed.
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp)
            _ticking(lane)
            lane.subagent("clean", "1.1")
            lane.write("other.txt", "later\n")
            lane.stage()
            lane.ci()
            self.assert_refused(lane.check_commit(), "1.1", "another tree")

    def test_a_planning_grade_ticking_commit(self):
        # Fails if a tick staged with only plan text skips the review by
        # riding the planning-grade allow.
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp)
            lane.tick("1.1")
            lane.stage(TASKS_REL)
            self.assert_refused(lane.check_commit(), "1.1")

    def test_only_the_unreviewed_task_is_named(self):
        # Fails if a reviewed task is refused beside the unreviewed one, or the
        # unreviewed one is missed when two tasks tick in one commit.
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp)
            _ticking(lane, "1.1", "1.2")
            lane.subagent("clean", "1.1")
            lane.stage_ledger()
            r = lane.check_commit()
            self.assert_refused(r, "1.2")
            lines = combined(r).splitlines()
            self.assertIn("  - 1.2: no review recorded", lines)
            self.assertFalse([line for line in lines if line.startswith("  - 1.1:")], lines)

    def test_a_unit_marker_allow_under_ci_at_ready(self):
        # Fails if the review condition runs only after a `ci` marker, so a
        # project on `loop.ci-at: ready` commits ticks on `unit` with no review.
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp, manifest_extra=CI_AT_READY, manifest=CI_AND_UNIT)
            lane.write("thing.txt", "thing\n")
            lane.tick("1.1")
            lane.stage()
            lane.unit("1.1")
            self.assert_refused(lane.check_commit(), "1.1")

    def test_the_commit_hook_denies_it(self):
        # Fails if the condition lives somewhere the PreToolUse hook does not
        # reach, so the agent's `git commit` still goes through.
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp)
            _ticking(lane)
            event = {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                     "tool_input": {"command": "git commit -m 'task 1.1'"},
                     "cwd": str(lane.lane)}
            r = subprocess.run(["bash", str(GATE_COMMIT_HOOK)], cwd=lane.lane,
                               input=json.dumps(event), capture_output=True, text=True,
                               env=lane.repo.env(CLAUDE_PLUGIN_ROOT=str(REPO)))
            self.assertEqual(r.returncode, 2, combined(r))
            self.assertIn("1.1", combined(r))


class TestCommitsTheConditionLeavesAlone(unittest.TestCase):
    def assert_allowed(self, r) -> None:
        self.assertEqual(r.returncode, 0, combined(r))

    def test_an_isolated_review_of_the_staged_tree(self):
        # Fails if the ledger row staged after the review counts as another
        # tree, so the loop's own order (review, record, stage the row) is refused.
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp)
            _ticking(lane)
            lane.subagent("clean", "1.1")
            lane.stage_ledger()
            self.assert_allowed(lane.check_commit())

    def test_an_isolated_review_after_a_unit_marker_under_ci_at_ready(self):
        # Fails if the `unit`-marker allow refuses a commit whose task has its
        # isolated clean review, so `ci-at: ready` projects cannot commit at all.
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp, manifest_extra=CI_AT_READY, manifest=CI_AND_UNIT)
            lane.write("thing.txt", "thing\n")
            lane.tick("1.1")
            lane.stage()
            lane.unit("1.1")
            lane.subagent("clean", "1.1")
            lane.stage_ledger()
            self.assert_allowed(lane.check_commit())

    def test_a_commit_that_ticks_nothing(self):
        # Fails if a commit staging no new tick (an authoring commit, a sync,
        # a work-in-progress edit) is asked for a review.
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp)
            lane.write("thing.txt", "thing\n")
            lane.tick("1.1")  # in the working tree only
            lane.stage("thing.txt")
            lane.ci()
            self.assert_allowed(lane.check_commit())

    def test_the_default_policy(self):
        # Fails if the review requirement leaks into a project that never set
        # `loop.review`.
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp, manifest_extra="")
            _ticking(lane)
            self.assert_allowed(lane.check_commit())

    def test_a_detached_head(self):
        # Fails if the condition applies off a change branch, refusing the
        # commits `gates merge` makes on a detached HEAD.
        with tempfile.TemporaryDirectory() as tmp:
            lane = ReviewLane(tmp)
            git(lane.lane, "checkout", "-q", "--detach")
            _ticking(lane)
            self.assert_allowed(lane.check_commit())


if __name__ == "__main__":
    unittest.main()
