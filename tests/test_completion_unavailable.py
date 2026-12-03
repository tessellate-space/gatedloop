"""The completion walk refuses rather than degrades (change `lock-parity`,
task 1.2, design D2; test-discipline's "The completion walk refuses when it
cannot run").

A `halt` row names completed task 1.1, so the lock must know where 1.1 was
completed. Where no merge target resolves, or the head shares no
merge-base with it, every reader of the walk refuses with the cause and the
remedy, writes nothing, and never reads 1.1 as uncompleted. A lane with no
such row is judged as before.

Real git throughout: a shallow clone, a detached checkout and missing
remote-tracking refs are git's state, and they are what the walk cannot
read; no cheaper layer can produce them.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from _lock_fixture import TEST_REL, TEST_V1, TEST_V2
from _lock_parity_fixture import (
    HOLDING, NO_MERGE_BASE, NO_TARGET, PREFLIGHT, REMEDY, completed_lane, drop_lane_target,
    forge_clone, hold, ledger_bytes, push_head,
)
from _merge_fixture import CHANGE, combined


class Base(unittest.TestCase):
    HALT = True

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = completed_lane(Path(self._tmp.name), halt=self.HALT)

    def tearDown(self):
        self._tmp.cleanup()

    def assert_refused(self, r, cause: str = NO_TARGET):
        out = combined(r)
        self.assertEqual(r.returncode, 1, out)
        self.assertIn(cause, out)
        self.assertIn(REMEDY, out)


class AtTheForgeTest(Base):
    """`gates tests check --ref` in a clone that cannot walk."""

    def test_a_detached_checkout_with_no_target_refuses_with_the_cause(self):
        """Fails if the walk, with no target, reads 1.1 as uncompleted and
        reports its placement void instead of refusing with the cause."""
        sha = push_head(self.repo)
        clone = forge_clone(self.repo, sha, drop_target=True)

        self.assert_refused(self.repo.check_ref(sha, "--change", CHANGE, cwd=clone))

    def test_a_shallow_checkout_refuses_with_the_missing_merge_base(self):
        """Fails if the walk, with a target but no merge-base, walks the head
        alone and reports a voided placement instead of the cause."""
        sha = push_head(self.repo)
        clone = forge_clone(self.repo, sha, shallow=True)

        self.assert_refused(self.repo.check_ref(sha, "--change", CHANGE, cwd=clone), NO_MERGE_BASE)


class NothingToWalkTest(Base):
    """No `halt` or `test-defect` row: the walk never runs."""

    HALT = False

    def test_both_checkouts_pass_as_before(self):
        """Fails if the refusal fires without a row that needs the walk."""
        sha = push_head(self.repo)
        clones = {
            "no target": forge_clone(self.repo, sha, name="no-target", drop_target=True),
            "shallow": forge_clone(self.repo, sha, name="shallow", shallow=True),
        }
        for label, clone in clones.items():
            with self.subTest(clone=label):
                r = self.repo.check_ref(sha, "--change", CHANGE, cwd=clone)
                self.assertEqual(r.returncode, 0, combined(r))


class InTheLaneTest(Base):
    """The lane's repository with no merge target: each other reader of the
    walk refuses with the cause and writes nothing."""

    def setUp(self):
        super().setUp()
        drop_lane_target(self.repo)
        self.ledger = ledger_bytes(self.repo)

    def assert_nothing_written(self):
        self.assertEqual(ledger_bytes(self.repo), self.ledger, "a refused command writes no row")

    def test_the_staged_check_refuses(self):
        """Fails if the commit-time check degrades where `--ref` refuses."""
        self.assert_refused(self.repo.gates("tests", "check", cwd=self.repo.lane))

    def test_a_full_handoff_refuses_and_writes_no_row(self):
        """Fails if the full-set check falls back to reading every task as
        uncompleted and records the handoff."""
        self.assert_refused(self.repo.gates("tests", "handoff", CHANGE, cwd=self.repo.lane))
        self.assert_nothing_written()

    def test_a_full_dry_run_refuses(self):
        """Fails if the dry run of the full handoff skips the walk the real
        handoff refuses on."""
        for task, rel, content in (("1.1", TEST_REL, TEST_V1), ("1.2", TEST_REL, TEST_V2),
                                   ("1.3", "NO-TESTS", "docs only\n")):
            hold(self.repo, task, rel, content, root=PREFLIGHT)

        self.assert_refused(self.repo.gates("tests", "handoff", CHANGE, "--dry-run", cwd=self.repo.lane))
        self.assert_nothing_written()

    def test_a_behaviour_free_restore_refuses_and_writes_nothing(self):
        """Fails if the per-task handoff of behaviour-free 1.3, its holding
        directory empty, restores its NO-TESTS file and records a row."""
        reason = self.repo.lane / HOLDING / "1.3" / "NO-TESTS"
        reason.unlink()

        self.assert_refused(self.repo.gates("tests", "handoff", CHANGE, "--task", "1.3", cwd=self.repo.lane))
        self.assertFalse(reason.exists(), "a refused restore writes no NO-TESTS file")
        self.assert_nothing_written()

    def test_show_exits_1_with_the_cause(self):
        """Fails if `gates tests show` reports placements it could not judge."""
        self.assert_refused(self.repo.gates("tests", "show", CHANGE, cwd=self.repo.lane))


if __name__ == "__main__":
    unittest.main()
