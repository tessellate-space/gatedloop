"""reviewer-lane-cwd: the convention-review Bash hook accepts one leading
`cd <absolute worktree path> &&` when the path is a worktree of the same
repository as the session's working directory, and denies every other `cd`.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_gate_reviewer_bash import ALLOWED_SET  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / "hooks" / "gate-reviewer-bash.sh"


def _env() -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["CLAUDE_PLUGIN_ROOT"] = str(REPO)
    return env


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                   text=True, env=_env())


def _call(command, cwd, agent_type="convention-review"):
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash",
               "agent_type": agent_type, "cwd": str(cwd),
               "tool_input": {"command": command}}
    return subprocess.run(["bash", str(HOOK)], input=json.dumps(payload),
                          capture_output=True, text=True, env=_env())


class ReviewerLaneCd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp()).resolve()
        cls.main = cls.tmp / "main"
        cls.main.mkdir()
        _git(cls.main, "init", "-q", "-b", "main")
        _git(cls.main, "config", "user.email", "t@example.com")
        _git(cls.main, "config", "user.name", "T")
        (cls.main / "f").write_text("x\n")
        _git(cls.main, "add", "f")
        _git(cls.main, "commit", "-q", "-m", "one")
        cls.b = cls.tmp / "lane-b"
        cls.c = cls.tmp / "lane-c"
        _git(cls.main, "worktree", "add", "-q", "-b", "lane-b", str(cls.b))
        _git(cls.main, "worktree", "add", "-q", "-b", "lane-c", str(cls.c))
        cls.other = cls.tmp / "other"
        cls.other.mkdir()
        _git(cls.other, "init", "-q", "-b", "main")
        cls.plain = cls.tmp / "plain"
        cls.plain.mkdir()
        cls.nogit = cls.tmp / "nogit"
        cls.nogit.mkdir()
        (cls.b / "sub").mkdir()
        cls.link = cls.tmp / "link-b"
        cls.link.symlink_to(cls.b)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def assertAllowed(self, command, cwd=None):
        r = _call(command, cwd or self.main)
        self.assertEqual(r.returncode, 0, f"{command!r}: {r.stderr}")

    def assertDenied(self, command, cwd=None):
        r = _call(command, cwd or self.main)
        self.assertEqual(r.returncode, 2, f"{command!r} should be denied")

    def test_allowed_lane_reads(self):
        b, m = self.b, self.main
        for cmd in (
            f"cd {b} && git diff --staged",
            f"cd {b} && gates rules",
            f"cd {b} && ./bin/gates tests show add-thing",
            f"cd {b} && git diff && git diff --staged",
            f"cd {m} && git status",
            f"cd {self.link} && git diff",
        ):
            with self.subTest(cmd=cmd):
                self.assertAllowed(cmd)

    def test_allowed_from_a_sibling_worktree_cwd(self):
        self.assertAllowed(f"cd {self.b} && git diff", cwd=self.c)

    def test_denied_forms(self):
        b = self.b
        for cmd in (
            f"cd {self.other} && git diff",
            f"cd {self.plain} && git diff",
            f"cd {b}/sub && git diff",
            f"cd {self.tmp}/missing && git diff",
            "cd lane-b && git diff",
            "cd ~/x && git diff",
            'cd "$LANE" && git diff',
            f"cd -P {b} && git diff",
            f"cd {b}; git diff",
            f"cd {b} || git diff",
            f"cd {b}",
            f"git diff && cd {b} && git diff",
            f"cd {b} && cd {self.c} && git diff",
            f"cd {b} && git commit -m x",
            f"cd {b} && git diff --ext-diff",
            f"cd {b} && git diff > out",
            f"cd {b} && git -C {self.c} diff",
            f"git -C {b} diff",
        ):
            with self.subTest(cmd=cmd):
                self.assertDenied(cmd)

    def test_cwd_outside_any_repository_names_no_lane(self):
        self.assertDenied(f"cd {self.b} && git diff", cwd=self.nogit)

    def test_other_agents_untouched(self):
        r = _call(f"cd {self.other} && git commit -m x", self.main,
                  agent_type="tdd-implementer")
        self.assertNotEqual(r.returncode, 2)


class DenialMessageNamesLaneForm(unittest.TestCase):
    def test_denial_stderr_teaches_the_cd_prefix_and_keeps_phrases(self):
        with tempfile.TemporaryDirectory() as d:
            r = _call(f"cd {d} && git diff", d)
        self.assertEqual(r.returncode, 2)
        self.assertIn("cd <absolute worktree path> &&", r.stderr)
        for cmd in ALLOWED_SET:
            self.assertIn(cmd, r.stderr)


if __name__ == "__main__":
    unittest.main()
