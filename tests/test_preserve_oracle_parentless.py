"""A parentless commit inside a preserve task's range (change
`preserve-oracle-gaps`, D1).

The lane's first-parent history holds an orphan commit R, which edits
`tests/test_parser.py` during preserve task 1.1, merged with the target as
its second parent. The walk reaches R and diffs it with `--root`, so every
path in it counts as added, and the lock refuses the edited test, in staged
mode and under `--ref`. The fix is already in the shim: these tests pin it.

They sit on the git layer on purpose: what is under test is how the lock
reads a commit git reports with no parent, which no cheaper layer can show.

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
from _preserve_fixture import PARSER_TEST_EDITED, PreserveRepo  # noqa: E402

# The preserve task is the plan's first, so no other task's tick can set the
# walk's start past R.
TASKS = """\
## 1. Parser

- [ ] 1.1 Refactor the parser in `src/parser.py` [oracle: unit preserve]
"""


def _parentless_history(tmp) -> tuple[PreserveRepo, str]:
    """D1's history in the lane: 1.1 handed off and started, then an orphan R
    (the lane's tree with an edited test) and a merge M of R and the target,
    which becomes the lane's head. Returns the repository and R."""
    repo = PreserveRepo(Path(tmp), tasks=TASKS)
    repo.author({"1.1": "a refactor: every existing test stays as it is"})
    repo.must("task", "start", "1.1")
    lane = repo.lane
    repo.write("tests/test_parser.py", PARSER_TEST_EDITED)
    git(lane, "add", "-A")
    tree = git(lane, "write-tree")
    orphan = git(lane, "commit-tree", tree, "-m", "an orphan carrying the lane")
    merge = git(lane, "commit-tree", tree, "-p", orphan, "-p", "main",
                "-m", "merge the target into the orphan")
    git(lane, "reset", "-q", "--hard", merge)
    # The premise, checked rather than assumed: the first-parent walk from
    # the merge-base reaches R, or the lock tests below would pass vacuously.
    base = git(lane, "merge-base", merge, "main")
    walked = git(lane, "rev-list", "--first-parent", f"{base}..{merge}").split()
    if orphan not in walked:
        raise AssertionError(f"fixture: the first-parent walk {base}..{merge} misses R {orphan}")
    return repo, orphan


class TestParentlessCommitInPreserveRange(unittest.TestCase):
    def assert_refused_naming_the_orphan(self, r, orphan: str) -> None:
        out = combined(r)
        self.assertEqual(r.returncode, 1, out)
        self.assertIn("tests/test_parser.py", out)
        self.assertIn("1.1", out)
        self.assertIn(orphan[:7], out)

    def test_staged_mode_refuses_the_test_edited_in_the_orphan(self):
        # Fails if the staged check lists nothing for a parentless commit (the
        # `--root` diff without `--no-commit-id`), letting 1.1 commit a test edit.
        with tempfile.TemporaryDirectory() as tmp:
            repo, orphan = _parentless_history(tmp)
            repo.tick("1.1")
            repo.green("1.1")
            self.assert_refused_naming_the_orphan(repo.check(), orphan)

    def test_ref_mode_refuses_the_test_edited_in_the_orphan(self):
        # Fails if `--ref` lists nothing for a parentless commit, so a pushed
        # head that edited a test during the refactor passes the forge check.
        with tempfile.TemporaryDirectory() as tmp:
            repo, orphan = _parentless_history(tmp)
            repo.tick("1.1")
            repo.green("1.1")
            repo.commit_past_hooks("task 1.1")
            self.assert_refused_naming_the_orphan(repo.check_ref("HEAD"), orphan)


if __name__ == "__main__":
    unittest.main()
