"""`loop.stale-markers: refuse` and the acknowledgement, through the commit
check and both commit hooks (change `stale-marker-guard`, design D4/D5).

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _stale_marker_fixture import (  # noqa: E402
    HOOKS, LEDGER_REL, MANIFEST, REPO, TASKS_REL, check_commit, env, git, gates, make_repo,
    run_final_gates, stage_source_with_ci, stage_tasks_edit,
)

REFUSE = MANIFEST + "loop:\n  stale-markers: refuse\n"


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = make_repo(self._tmp.name, REFUSE)

    def ack(self, reason):
        r = gates(self.repo, "ledger", "ack-stale", "--reason", reason)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class TestCheckCommit(Base):
    def test_refused_without_an_acknowledgement(self):
        # fails if refuse allows the stale-making commit, or the denial omits its parts
        run_final_gates(self.repo)
        stage_tasks_edit(self.repo)
        r = check_commit(self.repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        for text in ("verify", "gates run verify", "record task outputs before the final gates",
                     "gates ledger ack-stale"):
            self.assertIn(text, r.stderr)

    def test_allowed_once_acknowledged(self):
        # fails if an acknowledgement does not unlock the commit or its reason is not shown
        run_final_gates(self.repo)
        stage_tasks_edit(self.repo)
        self.ack("fix after a red live-check")
        r = check_commit(self.repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("fix after a red live-check", r.stdout)

    def test_the_latest_reason_wins(self):
        # fails if an earlier reason is shown after a corrected acknowledgement
        run_final_gates(self.repo)
        stage_tasks_edit(self.repo)
        self.ack("fix after a red live-check")
        self.ack("corrected reason")
        r = check_commit(self.repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("corrected reason", r.stdout)
        self.assertNotIn("fix after a red live-check", r.stdout)

    def test_an_acknowledgement_covers_only_its_tree(self):
        # fails if staging more after the acknowledgement is still allowed
        run_final_gates(self.repo)
        stage_tasks_edit(self.repo)
        self.ack("fix after a red live-check")
        stage_source_with_ci(self.repo)
        r = check_commit(self.repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_an_acknowledgement_covers_only_its_head(self):
        # fails if a row keyed on an earlier head still allows the commit
        run_final_gates(self.repo)
        stage_tasks_edit(self.repo)
        self.ack("fix after a red live-check")
        git(self.repo, "restore", "--staged", "--", TASKS_REL)
        git(self.repo, "commit", "-q", "-m", "ledger only")
        git(self.repo, "add", "--", TASKS_REL)
        r = check_commit(self.repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("gates ledger ack-stale", r.stderr)


class TestHooks(Base):
    def test_the_bash_hook_denies(self):
        # fails if the tool-layer hook lets the stale-making commit through
        run_final_gates(self.repo)
        stage_tasks_edit(self.repo)
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git commit -m x"},
                              "cwd": str(self.repo)})
        r = subprocess.run(["bash", str(HOOKS / "gate-commit.sh")], input=payload, cwd=self.repo,
                           capture_output=True, text=True, env=env(), timeout=120)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("gates ledger ack-stale", r.stderr)

    def test_the_git_hook_denies_then_allows_after_the_acknowledgement(self):
        # fails if the git-layer hook disagrees with the tool-layer one
        run_final_gates(self.repo)
        e = env(CLAUDE_PLUGIN_ROOT=str(REPO))
        inst = subprocess.run([sys.executable, str(REPO / "bin" / "gates"), "hook", "install"],
                              cwd=self.repo, capture_output=True, text=True, env=e, timeout=60)
        self.assertEqual(inst.returncode, 0, inst.stdout + inst.stderr)
        stage_tasks_edit(self.repo)
        denied = subprocess.run(["git", "commit", "-q", "-m", "x"], cwd=self.repo,
                                capture_output=True, text=True, env=e, timeout=120)
        self.assertNotEqual(denied.returncode, 0)
        self.assertIn("gates ledger ack-stale", denied.stdout + denied.stderr)
        self.ack("fix after a red live-check")
        ok = subprocess.run(["git", "commit", "-q", "-m", "x"], cwd=self.repo,
                            capture_output=True, text=True, env=e, timeout=120)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)


if __name__ == "__main__":
    unittest.main()
