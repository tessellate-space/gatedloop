"""A sync after a fresh restart carries only the merge (change
`lock-parity`, task 3.2, design D6; test-discipline's "A sync after a fresh
restart carries only the merge").

Task 1.2 was placed, run red, halted in flight and restarted; the halted
attempt's placed test is left in the worktree, which the restart counts as
clean. A sync of the target that stages only the merge's result passes and
is committed. The same sync with the leftover staged is refused, naming the
path as the restarted attempt's leftover and how to unstage it.

Real git: the sync is `git merge --no-commit` of a target that moved, and
the lock reads `MERGE_HEAD` and the index, which only a real repository has.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from _lock_fixture import TEST_REL
from _lock_parity_fixture import completed_lane, target_commit
from _merge_fixture import LEDGER_REL, combined, git


class RestartedThenSyncedTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = repo = completed_lane(Path(self._tmp.name))
        repo.place("1.2")
        repo.red("1.2")
        repo.must("halt", "record", "stalled", "--task", "1.2")
        # The restart refuses a dirty tree, ledger included: the red run and
        # the halt are committed on their own first, as the loop does. Only
        # the ledger is staged, so the placed test stays the attempt's.
        git(repo.lane, "add", LEDGER_REL)
        git(repo.lane, "commit", "-q", "-m", "ledger: red run and halt at 1.2", "--", LEDGER_REL)
        repo.must("attempt", "restart", "1.2")
        self.commit_staged("ledger rows before the sync", LEDGER_REL)

        target_commit(repo, {"upstream.txt": "from the target\n"})
        git(repo.lane, "merge", "--no-commit", "--no-ff", "origin/main")

    def tearDown(self):
        self._tmp.cleanup()

    def commit_staged(self, subject: str, *paths: str) -> str:
        """A gated commit of what is staged (plus `paths`), never `add -A`:
        the restarted attempt's leftovers stay out of it."""
        lane = self.repo.lane
        if paths:
            git(lane, "add", *paths)
        self.repo.must("run", "ci")
        git(lane, "add", LEDGER_REL)
        git(lane, "commit", "-q", "--no-edit", "-m", subject)
        return self.repo.head()

    def check(self):
        return self.repo.gates("tests", "check", cwd=self.repo.lane)

    def test_a_sync_staging_only_the_merge_passes_and_commits(self):
        """Fails if the restarted task's unstaged leftovers make the sync's
        own merge commit impossible."""
        r = self.check()
        self.assertEqual(r.returncode, 0, combined(r))

        merge = self.commit_staged("sync the target")

        parents = git(self.repo.lane, "rev-list", "--parents", "-n", "1", merge).split()
        self.assertEqual(len(parents), 3, "the commit is a merge of two parents")

    def test_the_staged_leftover_is_named_with_how_to_unstage_it(self):
        """Fails if the refusal of a staged leftover does not say what it is,
        leaving the implementer to read three unrelated messages."""
        git(self.repo.lane, "add", TEST_REL)

        r = self.check()

        self.assertEqual(r.returncode, 1, combined(r))
        self.assertIn(TEST_REL, r.stderr)
        self.assertIn("git restore --staged", r.stderr)


if __name__ == "__main__":
    unittest.main()
