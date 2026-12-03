"""A handoff that keeps a placement clears its holding files, and the
per-task handoff refuses when the completion walk cannot run (change
`lock-parity`, task 2.2, design D2 and D4; test-discipline's "A handoff that
keeps a placement clears its holding files" and "A per-task handoff with no
merge target").

Completed task 1.1 takes a test defect and is handed off again unchanged.
A real per-task handoff removes 1.1's holding files and names them; a dry
run removes nothing. With no merge target, every per-task handoff refuses
with the walk's cause, records no row and removes no holding file.

Real git: whether 1.1 was completed is read by walking the lane's commits
from the merge target, and a missing target is git's state.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from _lock_fixture import TEST_REL, TEST_V1, TEST_V2
from _lock_parity_fixture import (
    HOLDING, NO_TARGET, PREFLIGHT, REMEDY, REVISED, completed_lane, defect_at, drop_lane_target, hold,
    ledger_bytes,
)
from _merge_fixture import CHANGE, combined


class Base(unittest.TestCase):
    HALT = False

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = completed_lane(Path(self._tmp.name), halt=self.HALT)
        defect_at(self.repo, "1.1")

    def tearDown(self):
        self._tmp.cleanup()

    def handoff(self, *extra: str):
        return self.repo.gates("tests", "handoff", CHANGE, *extra, cwd=self.repo.lane)


class KeptPlacementTest(Base):
    def test_a_real_handoff_removes_and_names_the_holding_files(self):
        """Fails if the kept placement leaves 1.1's holding files behind,
        which the lock then reads as tests held and not placed."""
        held = hold(self.repo, "1.1", TEST_REL, TEST_V1)

        r = self.handoff("--task", "1.1")

        self.assertEqual(r.returncode, 0, combined(r))
        self.assertFalse(held.exists(), "the kept placement's holding file is removed")
        self.assertIn(f"{HOLDING}/1.1", combined(r))

    def test_a_dry_run_removes_nothing(self):
        """Fails if the dry run removes a holding or preflight file: it
        records no row, so nothing may change on disk."""
        held = hold(self.repo, "1.1", TEST_REL, TEST_V1)
        stored = hold(self.repo, "1.1", TEST_REL, TEST_V1, root=PREFLIGHT)

        r = self.handoff("--task", "1.1", "--dry-run")

        self.assertEqual(r.returncode, 0, combined(r))
        self.assertTrue(held.exists())
        self.assertTrue(stored.exists())


class NoTargetTest(Base):
    """A halt at completed 1.1, its defect, and no merge target."""

    HALT = True

    def setUp(self):
        super().setUp()
        drop_lane_target(self.repo)

    def test_every_per_task_handoff_refuses_and_changes_nothing(self):
        """Fails if a per-task handoff computes the reopened set by reading
        every task as uncompleted, and records or removes anything."""
        cases = {
            "identical re-handoff of 1.1": ("1.1", TEST_V1, ()),
            "changed re-handoff of 1.1": ("1.1", REVISED, ()),
            "unrelated task 1.2": ("1.2", TEST_V2, ()),
            "per-task dry run of 1.1": ("1.1", TEST_V1, ("--dry-run",)),
        }
        for label, (task, content, extra) in cases.items():
            with self.subTest(case=label):
                held = hold(self.repo, task, TEST_REL, content)
                if extra:
                    hold(self.repo, task, TEST_REL, content, root=PREFLIGHT)
                before = ledger_bytes(self.repo)

                r = self.handoff("--task", task, *extra)

                out = combined(r)
                self.assertEqual(r.returncode, 1, out)
                self.assertIn(NO_TARGET, out)
                self.assertIn(REMEDY, out)
                self.assertEqual(ledger_bytes(self.repo), before, "a refused handoff writes no row")
                self.assertTrue(held.exists(), "a refused handoff removes no holding file")


if __name__ == "__main__":
    unittest.main()
