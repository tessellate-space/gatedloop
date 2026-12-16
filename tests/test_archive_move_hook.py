"""`hooks/gate-archive.sh` guards an archive done by `mv`/`git mv` of the
change directory, the way upstream's archive skill does it
(openspec-2-compat D4): merge precedes archive on that path too.

Drives the real hook with `EpicRepo`, as `tests/test_epic_archive_hook.py`
does.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _epic_fixture import GATES_SHIM, HOOKS, EpicRepo, clean_env, git  # noqa: E402

DATE = "2026-12-16"


def mv_command(change: str, prefix: str = "") -> str:
    return f"mv {prefix}openspec/changes/{change} {prefix}openspec/changes/archive/{DATE}-{change}"


def park(repo: EpicRepo, change: str) -> None:
    """A change that exists only on another branch, so it is not on `main`."""
    git(repo.root, "checkout", "-q", "-b", f"park-{change}")
    repo.change(change)
    repo.commit(f"add {change}")
    git(repo.root, "checkout", "-q", "main")
    (repo.root / "openspec" / "changes").mkdir(parents=True, exist_ok=True)


def run_hook(command: str, cwd: Path) -> subprocess.CompletedProcess:
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash",
               "tool_input": {"command": command}, "cwd": str(cwd)}
    return subprocess.run(["bash", str(HOOKS / "gate-archive.sh")], input=json.dumps(payload),
                          cwd=cwd, capture_output=True, text=True, env=clean_env(), timeout=120)


class MoveGuard(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        root = Path(self._tmp.name) / "repo"
        root.mkdir()
        self.repo = EpicRepo(root)

    def test_an_mv_archive_of_an_unmerged_change_is_denied_naming_it(self):
        park(self.repo, "add-x")
        r = self.repo.hook("gate-archive.sh", mv_command("add-x"))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("add-x", r.stderr)

    def test_an_mv_archive_of_a_change_on_main_is_allowed(self):
        self.repo.change("add-x")
        self.repo.commit("add add-x")
        r = self.repo.hook("gate-archive.sh", mv_command("add-x"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_git_mv_of_an_unmerged_change_is_denied(self):
        park(self.repo, "add-x")
        r = self.repo.hook("gate-archive.sh", "git " + mv_command("add-x"))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("add-x", r.stderr)

    def test_a_cd_then_mv_is_denied(self):
        park(self.repo, "add-x")
        r = self.repo.hook("gate-archive.sh", f"cd {self.repo.root} && {mv_command('add-x')}")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("add-x", r.stderr)

    def test_a_non_archive_mv_inside_a_change_is_allowed(self):
        park(self.repo, "add-x")
        r = self.repo.hook("gate-archive.sh",
                           "mv openspec/changes/add-x/a.md openspec/changes/add-x/b.md")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_an_unrelated_command_is_allowed(self):
        park(self.repo, "add-x")
        r = self.repo.hook("gate-archive.sh", "ls openspec/changes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_an_absolute_mv_runs_the_check_in_the_changes_repository(self):
        park(self.repo, "add-x")
        other_root = Path(self._tmp.name) / "other"
        other_root.mkdir()
        other = EpicRepo(other_root)
        r = run_hook(mv_command("add-x", prefix=f"{self.repo.root}/"), other.root)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("add-x", r.stderr)
        self.assertTrue(str(self.repo.root) in r.stderr or str(self.repo.root.resolve()) in r.stderr,
                        r.stderr)

    def test_an_absolute_mv_of_a_merged_change_from_another_repository_is_allowed(self):
        self.repo.change("add-x")
        self.repo.commit("add add-x")
        other_root = Path(self._tmp.name) / "other"
        other_root.mkdir()
        other = EpicRepo(other_root)
        r = run_hook(mv_command("add-x", prefix=f"{self.repo.root}/"), other.root)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_git_cwd_prints_the_sources_parent_for_an_absolute_move(self):
        (self.repo.root / "openspec" / "changes").mkdir(parents=True, exist_ok=True)
        other_root = Path(self._tmp.name) / "other"
        other_root.mkdir()
        other = EpicRepo(other_root)
        payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(other.root),
                   "tool_input": {"command": mv_command("add-x", prefix=f"{self.repo.root}/")}}
        r = subprocess.run([sys.executable, str(GATES_SHIM), "hook", "git-cwd", "openspec-archive"],
                           input=json.dumps(payload), cwd=other.root, capture_output=True, text=True,
                           env=clean_env(), timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(os.path.realpath(r.stdout.strip()),
                         os.path.realpath(str(self.repo.root / "openspec" / "changes")))


if __name__ == "__main__":
    unittest.main()
