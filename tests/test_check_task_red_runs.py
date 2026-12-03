"""`gates tests check --task` keeps the red-run condition for every task
(change `lock-parity`, task 1.3, design D3; test-discipline's "--task keeps
the red-run condition for every task").

Task 1.1 is placed and committed with no red run after its placement; task
1.2 is placed and has had its red run. A check scoped to 1.2 must still
refuse 1.1's missing red run, as `--ref` and the commit hooks do.

Real git: the lock reads placements and red runs from the ledger a real lane
writes and the index it stages, through the shim.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from _lock_fixture import LockRepo
from _lock_parity_fixture import plan
from _merge_fixture import combined, git


class ScopedRedRunTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = LockRepo(Path(self._tmp.name))
        plan(self.repo)
        self.repo.start_change(lane=True)
        self.repo.author()

    def tearDown(self):
        self._tmp.cleanup()

    def check_1_2(self):
        self.repo.place("1.2")
        self.repo.red("1.2")
        git(self.repo.lane, "add", "-A")
        return self.repo.gates("tests", "check", "--task", "1.2", cwd=self.repo.lane)

    def test_task_1_2_refuses_task_1_1s_missing_red_run(self):
        """Fails if `--task 1.2` filters the red-run condition to 1.2, so a
        local scoped run passes a gap `--ref` refuses."""
        self.repo.do_task("1.1", red=False)

        r = self.check_1_2()

        self.assertEqual(r.returncode, 1, combined(r))
        self.assertIn("task 1.1", r.stderr)

    def test_task_1_2_passes_once_1_1_had_its_red_run(self):
        """Fails if the scoped check refuses for something other than 1.1's
        red run: with that run recorded, the same lane passes."""
        self.repo.do_task("1.1")

        r = self.check_1_2()

        self.assertEqual(r.returncode, 0, combined(r))


if __name__ == "__main__":
    unittest.main()
