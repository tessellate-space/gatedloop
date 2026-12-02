"""One verdict on one commit, wherever the lock runs (change `lock-parity`,
task 4.1, design D7; test-discipline's "The lock gives one verdict on one
commit wherever it runs").

For each committed lane state with a clean tree, three readers judge the
same head:

1. `gates tests check` in the lane (the commit hooks' reader);
2. `gates tests check --ref HEAD` in the lane;
3. `gates tests check --ref <sha> --change <c>` in a full clone of `origin`
   detached at the head, with no `origin/HEAD` and no local `main` -- what a
   pull request's CI checkout leaves.

They give one exit code, and on a refusal the same first problem. The
states are the ones #251 traced: a clean lane, a halt at a completed task
(#257), a reopened task re-placed with no new red run (#255), a
byte-identical re-handoff of a reopened task (D4), and a placed test edited
past the hooks, which must refuse everywhere.

Real git: the third reader's whole difference is which refs a CI checkout
has, which only a real clone reproduces.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from _lock_fixture import TEST_EDITED, TEST_REL, TEST_V1
from _lock_parity_fixture import (
    REVISED, clear_holding, completed_lane, defect_at, first_problem, forge_clone, hold, push_head,
)
from _merge_fixture import CHANGE, combined


class ParityTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = completed_lane(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def verdicts(self) -> dict:
        repo = self.repo
        sha = push_head(repo)
        clone = forge_clone(repo, sha)
        return {
            "lane": repo.gates("tests", "check", cwd=repo.lane),
            "lane --ref HEAD": repo.check_ref("HEAD"),
            "forge --ref": repo.check_ref(sha, "--change", CHANGE, cwd=clone),
        }

    def assert_one_verdict(self, code: int) -> str:
        """One exit code across the readers; on a refusal, one subject of
        the first problem, which is returned."""
        results = self.verdicts()
        outputs = {label: combined(r) for label, r in results.items()}
        self.assertEqual({r.returncode for r in results.values()}, {code}, outputs)
        subjects = {first_problem(r) for r in results.values()}
        if code:
            self.assertEqual(len(subjects), 1, outputs)
        return subjects.pop()

    def rehandoff(self, content: str) -> None:
        hold(self.repo, "1.1", TEST_REL, content)
        self.repo.must("tests", "handoff", CHANGE, "--task", "1.1")

    def test_a_clean_lane(self):
        self.assert_one_verdict(0)

    def test_a_halt_at_a_completed_task(self):
        self.repo.must("halt", "record", "stalled", "--task", "1.1")
        self.repo.gated_commit("halt at 1.1")

        self.assert_one_verdict(0)

    def test_a_reopened_task_re_placed_with_no_new_red_run(self):
        defect_at(self.repo, "1.1")
        self.rehandoff(REVISED)
        self.repo.place("1.1")
        self.repo.gated_commit("re-place 1.1")

        self.assert_one_verdict(0)

    def test_a_byte_identical_rehandoff_of_a_reopened_task(self):
        defect_at(self.repo, "1.1")
        self.rehandoff(TEST_V1)
        clear_holding(self.repo, "1.1")
        self.repo.gated_commit("re-hand off 1.1")

        self.assert_one_verdict(0)

    def test_a_placed_test_edited_past_the_hooks(self):
        self.repo.edit_past_the_hooks(TEST_REL, TEST_EDITED)

        self.assertEqual(self.assert_one_verdict(1), TEST_REL)


if __name__ == "__main__":
    unittest.main()
