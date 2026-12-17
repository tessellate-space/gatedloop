"""The reviewer's `cd` lane: dot components, prunable and bare worktrees."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from _reviewer_hook import call


def git(cwd, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True, env=env)


class LanePaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._tmp.name).resolve()
        cls.main = cls.tmp / "main"
        cls.main.mkdir()
        git(cls.main, "init", "-b", "main")
        git(cls.main, "config", "user.email", "t@example.com")
        git(cls.main, "config", "user.name", "T")
        git(cls.main, "config", "commit.gpgsign", "false")
        (cls.main / "a.txt").write_text("a\n")
        git(cls.main, "add", "-A")
        git(cls.main, "commit", "-m", "init")
        cls.lane_b = cls.tmp / "lane-b"
        git(cls.main, "worktree", "add", "-b", "b", str(cls.lane_b), "main")
        (cls.lane_b / "sub").mkdir()
        cls.link = cls.tmp / "link"
        os.symlink(cls.lane_b / "sub", cls.link)
        cls.lane_gone = cls.tmp / "lane-gone"
        git(cls.main, "worktree", "add", "-b", "gone", str(cls.lane_gone), "main")
        shutil.rmtree(cls.lane_gone)
        cls.bare = cls.tmp / "bare.git"
        git(cls.tmp, "clone", "--bare", str(cls.main), str(cls.bare))
        cls.lane_x = cls.tmp / "lane-x"
        git(cls.tmp, "-C", str(cls.bare), "worktree", "add", "-b", "x", str(cls.lane_x))

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_denied_from_main(self):
        b = self.lane_b
        for command in [
            f"cd {self.tmp}/link/.. && git diff",       # symlink resolves into lane-b
            f"cd {b}/. && git diff",
            f"cd {b}/./ && git status",
            f"cd {b}/sub/.. && git diff",
            f"cd {self.lane_gone} && git diff",         # prunable entry
        ]:
            with self.subTest(command=command):
                self.assertEqual(call(command, self.main).returncode, 2)

    def test_allowed_from_main(self):
        for command in [f"cd {self.lane_b} && git diff", f"cd {self.lane_b}/ && git diff"]:
            with self.subTest(command=command):
                self.assertEqual(call(command, self.main).returncode, 0)

    def test_bare_repository_is_not_a_lane(self):
        # fails if the bare entry of `git worktree list` counts as a worktree
        r = call(f"cd {self.bare} && git log -1", self.lane_x)
        self.assertEqual(r.returncode, 2)

    def test_real_worktree_of_bare_repository_allowed(self):
        r = call(f"cd {self.lane_x} && git status", self.lane_x)
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
