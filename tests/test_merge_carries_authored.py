"""The merge of a change may carry that change's own held tests (openspec
change `merge-carries-authored`, design D1-D3).

Real git in temporary repositories with a bare remote, and the real hook
installed by `gates hook install --commit-only`: the refusal under test is
the git-layer hook firing on the step-3 squash commit, which only a real
`gates merge` shows. The refusal cases drive `gates tests check` against a
hand-made merge-state record on a detached HEAD.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _hook_fixture import gate_free_path
from _merge_fixture import CHANGE, MergeRepo, combined, git

HELD = f".gatedloop/authored/{CHANGE}/1.1/tests/test_widget.py.authored"
MARKER = f".gatedloop/authored/{CHANGE}/1.2/NO-TESTS"
OTHER = ".gatedloop/authored/other-change/1.1/tests/test_other.py.authored"


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        patch = mock.patch.dict(os.environ, {"PATH": gate_free_path()})
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("CLAUDE_PLUGIN_ROOT", None)
        self.repo = MergeRepo(self.tmp)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, root, rel, text):
        f = Path(root) / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)


class MergeCarriesAuthoredFiles(_Base):
    def test_agent_session_merge_carries_the_changes_held_files(self):
        lane = self.repo.start_change(lane=True)
        r = self.repo.gates("hook", "install", "--commit-only", cwd=lane)
        self.assertEqual(r.returncode, 0, combined(r))
        self.write(lane, HELD, "def test_widget():\n    assert True\n")
        self.write(lane, MARKER, "no behaviour change\n")
        self.repo.task_commit("feature.txt", "the thing\n", "add the thing")
        self.repo.prove_head()

        r = self.repo.merge(CLAUDECODE="1")

        self.assertEqual(r.returncode, 0, combined(r))
        for rel in (HELD, MARKER):
            shown = subprocess.run(
                ["git", "show", f"main:{rel}"], cwd=self.repo.bare,
                capture_output=True, text=True,
            )
            self.assertEqual(shown.returncode, 0, f"{rel} missing on target: {shown.stderr}")


class TestsCheckOnADetachedHead(_Base):
    """`gates tests check` while a merge record exists, HEAD detached."""

    def setUp(self):
        super().setUp()
        p = self.repo.primary
        self.repo.start_change(lane=False)
        self.write(p, HELD, "held content\n")
        self.write(p, OTHER, "other content\n")
        git(p, "add", "-A")
        git(p, "commit", "-q", "-m", "held tests on the branch", "--no-verify")
        git(p, "checkout", "-q", "--detach", "main")

    def record(self, pid):
        gitdir = Path(git(self.repo.primary, "rev-parse", "--absolute-git-dir"))
        path = gitdir / "gatedloop" / "merge-state"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "change": CHANGE, "position": "squash", "target": "main",
            "pid": pid, "ts": "2026-01-01T00:00:00+00:00",
        }))

    def stage_from_branch(self, rel):
        git(self.repo.primary, "checkout", CHANGE, "--", rel)

    def check(self):
        return self.repo.gates("tests", "check", cwd=self.repo.primary, CLAUDECODE="1")

    def dead_pid(self):
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait()
        return child.pid

    def test_the_changes_own_identical_path_is_allowed_under_a_live_record(self):
        self.record(os.getpid())
        self.stage_from_branch(HELD)
        r = self.check()
        self.assertEqual(r.returncode, 0, combined(r))

    def test_another_changes_path_is_refused_under_a_live_record(self):
        self.record(os.getpid())
        self.stage_from_branch(OTHER)
        r = self.check()
        self.assertEqual(r.returncode, 1, combined(r))
        self.assertIn(OTHER, combined(r))

    def test_a_path_that_differs_from_the_branch_is_refused(self):
        self.record(os.getpid())
        self.write(self.repo.primary, HELD, "altered content\n")
        git(self.repo.primary, "add", HELD)
        r = self.check()
        self.assertEqual(r.returncode, 1, combined(r))
        self.assertIn(HELD, combined(r))

    def test_a_record_of_a_dead_process_grants_nothing(self):
        self.record(self.dead_pid())
        self.stage_from_branch(HELD)
        r = self.check()
        self.assertEqual(r.returncode, 1, combined(r))
        self.assertIn(HELD, combined(r))

    def test_no_record_grants_nothing(self):
        self.stage_from_branch(HELD)
        r = self.check()
        self.assertEqual(r.returncode, 1, combined(r))
        self.assertIn(HELD, combined(r))


if __name__ == "__main__":
    unittest.main()
