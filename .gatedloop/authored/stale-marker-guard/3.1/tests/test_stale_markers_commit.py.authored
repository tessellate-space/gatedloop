"""The commit check's stale-evidence report under the default
(`loop.stale-markers` absent -> allow), change `stale-marker-guard`, D1/D2/D5.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _stale_marker_fixture import (  # noqa: E402
    LEDGER_REL, check_commit, git, gates, make_repo, run_final_gates,
    stage_source_with_ci, stage_tasks_edit,
)


def stales_line(text):
    return [ln for ln in text.splitlines() if "stales" in ln]


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = make_repo(self._tmp.name)


class TestReported(Base):
    def test_a_tasks_record_after_the_final_gates(self):
        # fails if the commit is refused, or the report omits the stale
        # evidence, the re-runs, the ordering rule or the refuse hint
        run_final_gates(self.repo)
        stage_tasks_edit(self.repo)
        r = check_commit(self.repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for text in ("verify", "live-check", "gates run verify", "gates run live-check",
                     "record task outputs before the final gates", "only ledger rows",
                     "loop.stale-markers: refuse"):
            self.assertIn(text, r.stdout)

    def test_a_full_ci_marker_is_named_too(self):
        # fails if the head's unscoped ci marker is left out of the stale evidence
        self.assertEqual(gates(self.repo, "run", "ci").returncode, 0)
        run_final_gates(self.repo)
        stage_source_with_ci(self.repo)
        r = check_commit(self.repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lines = stales_line(r.stdout)
        self.assertTrue(lines, r.stdout)
        self.assertTrue(any(re.search(r"\bci\b", ln) for ln in lines), lines)
        self.assertIn("gates run ci", r.stdout)

    def test_the_verdict_token_is_still_planning(self):
        # fails if the new check changes the verdict file for a tasks.md commit
        run_final_gates(self.repo)
        stage_tasks_edit(self.repo)
        verdict = Path(self._tmp.name).parent / f"{Path(self._tmp.name).name}.verdict"
        self.addCleanup(lambda: verdict.unlink(missing_ok=True))
        r = check_commit(self.repo, "--verdict-file", str(verdict))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(verdict.read_text().strip(), "planning")


class TestSilent(Base):
    def test_a_ci_marker_alone_is_not_evidence(self):
        # fails if a ci marker alone triggers the report through the task loop
        self.assertEqual(gates(self.repo, "run", "ci").returncode, 0)
        stage_source_with_ci(self.repo)
        r = check_commit(self.repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(stales_line(r.stdout + r.stderr), [])

    def test_a_ledger_only_commit(self):
        # fails if a ledger-only commit is reported as staling the evidence
        run_final_gates(self.repo)
        git(self.repo, "add", "--", LEDGER_REL)
        r = check_commit(self.repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(stales_line(r.stdout + r.stderr), [])

    def test_on_main(self):
        # fails if the report appears on the merge target
        run_final_gates(self.repo)
        git(self.repo, "checkout", "-q", "main")
        stage_tasks_edit(self.repo)
        r = check_commit(self.repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(stales_line(r.stdout + r.stderr), [])

    def test_on_a_detached_head(self):
        # fails if the report appears on the detached HEAD `gates merge` commits on
        run_final_gates(self.repo)
        git(self.repo, "checkout", "-q", "--detach")
        stage_tasks_edit(self.repo)
        r = check_commit(self.repo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(stales_line(r.stdout + r.stderr), [])


class TestDenialUnchanged(Base):
    def test_a_source_change_without_ci_is_denied_as_before(self):
        # fails if the report replaces or hides the existing ci refusal
        run_final_gates(self.repo)
        (self.repo / "src" / "app.py").write_text("x = 3\n")
        git(self.repo, "add", "--", "src/app.py")
        r = check_commit(self.repo)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("no 'ci' marker found", r.stdout + r.stderr)
        self.assertEqual(stales_line(r.stdout + r.stderr), [])


if __name__ == "__main__":
    unittest.main()
