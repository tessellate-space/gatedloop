"""A byte-identical re-handoff keeps a reopened task's placement (change
`lock-parity`, task 2.1, design D4; test-discipline's "A byte-identical
re-handoff keeps a reopened task's placement").

Task 1.1 is completed, then takes a test defect. When its tests are handed
off again unchanged, the voided placement is back in force: once the holding
files are gone and committed, the lock passes with no re-place and no new
red run. A changed re-handoff, or one after a defect in flight, stays void.

Real git: the lock reads the placement, the defect and the re-handoff from
the ledger a real lane commits, and `--ref` from that commit; both readers
are asserted, so no cheaper layer can stand in.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from _lock_fixture import TEST_REL, TEST_V1, LockRepo
from _lock_parity_fixture import REVISED, clear_holding, completed_lane, defect_at, hold, plan
from _merge_fixture import CHANGE, combined


class Readers:
    def readers(self, repo: LockRepo) -> dict:
        return {
            "staged": repo.gates("tests", "check", cwd=repo.lane),
            "--ref HEAD": repo.check_ref("HEAD"),
        }

    def rehandoff(self, repo: LockRepo, content: str, *extra: str) -> None:
        """Hold 1.1's test, hand it off per task, then commit with the
        holding files removed."""
        hold(repo, "1.1", TEST_REL, content)
        repo.must("tests", "handoff", CHANGE, "--task", "1.1", *extra)
        clear_holding(repo, "1.1")
        repo.gated_commit("re-hand off 1.1")


class ReopenedTest(Readers, unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = completed_lane(Path(self._tmp.name))
        defect_at(self.repo, "1.1")

    def tearDown(self):
        self._tmp.cleanup()

    def assert_all(self, code: int):
        for label, r in self.readers(self.repo).items():
            with self.subTest(reader=label):
                self.assertEqual(r.returncode, code, combined(r))

    def test_an_identical_rehandoff_keeps_the_placement(self):
        """Fails if the identical re-handoff leaves 1.1's placement void, so
        its placed test has no placement in force without a re-place."""
        self.rehandoff(self.repo, TEST_V1)

        self.assert_all(0)

    def test_an_identical_defence_keeps_the_placement(self):
        """Fails if a `--defend` re-handoff is treated differently from a
        plain one that carries the same bytes."""
        self.rehandoff(self.repo, TEST_V1, "--defend", "the placed test is right", "--cite", ".gates.yaml:1")

        self.assert_all(0)

    def test_a_changed_rehandoff_still_needs_placing(self):
        """Fails if any re-handoff of a reopened task restores its placement:
        a changed test was never placed or run red."""
        self.rehandoff(self.repo, REVISED)

        self.assert_all(1)


class InFlightTest(Readers, unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = LockRepo(Path(self._tmp.name))
        plan(self.repo)
        self.repo.start_change(lane=True)
        self.repo.author()
        self.repo.void("1.1")

    def tearDown(self):
        self._tmp.cleanup()

    def test_an_identical_rehandoff_after_a_defect_in_flight_stays_void(self):
        """Fails if the kept placement extends to a task voided in flight,
        whose placed path the implementer already restored to its base."""
        self.rehandoff(self.repo, TEST_V1)

        for label, r in self.readers(self.repo).items():
            with self.subTest(reader=label):
                self.assertEqual(r.returncode, 1, combined(r))


if __name__ == "__main__":
    unittest.main()
