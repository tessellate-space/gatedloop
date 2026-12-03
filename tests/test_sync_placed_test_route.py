"""A sync names its route for a placed test both sides changed (change
`lock-parity`, task 3.1, design D5; test-discipline's "A sync names the route
for a placed test both sides changed").

Completed task 1.1 placed `TEST_REL`; the merge target changed another part
of the same file. git's automatic merge of the test is staged during
`git merge --no-commit` of the target. The lock still refuses it, and its
refusal names the route -- abort, a `setup` defect, re-hand off, place, sync
-- instead of the general "never edits an authored test" text, which stays
for an edit outside a merge.

Real git: an automatic merge and `MERGE_HEAD` exist only in a real
repository, and the lock reads both.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _lock_fixture
from _lock_fixture import TEST_REL, LockRepo
from _lock_parity_fixture import done, plan, target_commit
from _merge_fixture import combined, git

TASKS = "## 1. Do it\n\n- [ ] 1.1 Add the thing\n- [ ] 1.2 Document it\n"
GENERAL = "never edits an authored test"

# Far-apart regions, so git merges both sides' edits without a conflict.
BASE = "import thing\n\n\n# the thing's tests\n\n\n# kept\n# kept\n# kept\n\n\n# end\n"
PLACED = BASE.replace("# the thing's tests\n", "def test_thing():\n    assert thing.thing() == 1\n")
UPSTREAM = BASE.replace("import thing\n", "import thing  # upstream\n")


class BothSidesChangedTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = repo = LockRepo(Path(self._tmp.name))
        plan(repo, TASKS, {TEST_REL: BASE})
        repo.start_change(lane=True)
        with mock.patch.dict(_lock_fixture.AUTHORED, {"1.1": {TEST_REL: PLACED}}, clear=True), \
                mock.patch.dict(_lock_fixture.BEHAVIOUR_FREE, {"1.2": "docs only"}, clear=True):
            repo.author(with_base=False)
        done(repo, "1.1")

    def tearDown(self):
        self._tmp.cleanup()

    def check(self):
        return self.repo.gates("tests", "check", cwd=self.repo.lane)

    def test_the_automatic_merge_of_a_placed_test_names_the_route(self):
        """Fails if the sync's refusal of a placed test both sides changed
        sends the implementer down the general route, which cannot fix it."""
        target_commit(self.repo, {TEST_REL: UPSTREAM}, "the target changes the test")
        git(self.repo.lane, "merge", "--no-commit", "--no-ff", "origin/main")
        self.assertNotIn(git(self.repo.lane, "show", f":{TEST_REL}"), (PLACED, UPSTREAM))

        r = self.check()

        self.assertEqual(r.returncode, 1, combined(r))
        for needle in (TEST_REL, "1.1", "git merge --abort", f"--kind setup --cite {TEST_REL}"):
            self.assertIn(needle, r.stderr)
        self.assertNotIn(GENERAL, r.stderr)

    def test_outside_a_merge_the_general_refusal_is_unchanged(self):
        """Fails if the sync wording leaks to a plain edit of a placed test,
        which is the implementer's to undo, not a sync's."""
        self.repo.write(TEST_REL, PLACED.replace("== 1", "== 2"))
        git(self.repo.lane, "add", "-A")

        r = self.check()

        self.assertEqual(r.returncode, 1, combined(r))
        self.assertIn(GENERAL, r.stderr)
        self.assertNotIn("git merge --abort", r.stderr)


if __name__ == "__main__":
    unittest.main()
