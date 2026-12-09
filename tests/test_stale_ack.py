"""`gates ledger ack-stale` (change `stale-marker-guard`, design D4).

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _stale_marker_fixture import (  # noqa: E402
    CHANGE, LEDGER_REL, git, gates, head, ledger_bytes,
    ledger_rows, make_repo, normalized_staged_tree, run_final_gates, stage_tasks_edit,
    staged_names,
)

PREFIX = "gatedloop: "
BLANK = PREFIX + "ack-stale needs a non-blank --reason saying why this commit must land after the final gates."
NO_EVIDENCE = PREFIX + "nothing to acknowledge: the head's tree has no green verify and no live-check."
LEDGER_ONLY = PREFIX + "nothing to acknowledge: the staged diff changes only ledger rows."


def no_branch(branch):
    return PREFIX + f"nothing to acknowledge: the branch '{branch}' names no active change."


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = make_repo(self._tmp.name)

    def assertRefused(self, r, line, before):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(r.stderr.strip(), line)
        self.assertEqual(ledger_bytes(self.repo), before)
        self.assertEqual(ledger_rows(self.repo, "stale-ack"), [])


class TestRecorded(Base):
    def test_it_records_one_row_and_stages_the_ledger(self):
        # fails if no row is written, the row binds the wrong sha/tree/detail,
        # or the ledger is not staged into the commit it acknowledges
        run_final_gates(self.repo)
        stage_tasks_edit(self.repo)
        r = gates(self.repo, "ledger", "ack-stale", "--reason", "record walkthrough notes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rows = ledger_rows(self.repo, "stale-ack")
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["sha"], head(self.repo))
        self.assertEqual(row["tree"], normalized_staged_tree(self.repo))
        self.assertEqual(row["detail"], "record walkthrough notes")
        self.assertIsNone(row["exit"])
        self.assertEqual(row["change"], CHANGE)
        self.assertIn(LEDGER_REL, staged_names(self.repo))
        self.assertIn("acknowledged", r.stdout)

    def test_a_second_ack_on_the_same_head_and_tree_adds_a_row(self):
        # fails if a repeat acknowledgement is refused or replaces the first
        run_final_gates(self.repo)
        stage_tasks_edit(self.repo)
        first = gates(self.repo, "ledger", "ack-stale", "--reason", "record walkthrough notes")
        self.assertEqual(first.returncode, 0, first.stderr)
        second = gates(self.repo, "ledger", "ack-stale", "--reason", "fix after a red live-check")
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        details = [r["detail"] for r in ledger_rows(self.repo, "stale-ack")]
        self.assertEqual(details, ["record walkthrough notes", "fix after a red live-check"])


class TestRefusals(Base):
    def test_only_the_ledger_staged(self):
        # fails if a ledger-only diff can be acknowledged
        run_final_gates(self.repo)
        git(self.repo, "add", "--", LEDGER_REL)
        before = ledger_bytes(self.repo)
        r = gates(self.repo, "ledger", "ack-stale", "--reason", "why")
        self.assertRefused(r, LEDGER_ONLY, before)

    def test_on_main(self):
        # fails if an acknowledgement is recorded off a change branch
        run_final_gates(self.repo)
        git(self.repo, "checkout", "-q", "main")
        stage_tasks_edit(self.repo)
        before = ledger_bytes(self.repo)
        r = gates(self.repo, "ledger", "ack-stale", "--reason", "why")
        self.assertRefused(r, no_branch("main"), before)

    def test_on_a_plan_branch(self):
        # fails if a plan/<name> branch counts as a change branch
        run_final_gates(self.repo)
        git(self.repo, "checkout", "-q", "-b", f"plan/{CHANGE}")
        stage_tasks_edit(self.repo)
        before = ledger_bytes(self.repo)
        r = gates(self.repo, "ledger", "ack-stale", "--reason", "why")
        self.assertRefused(r, no_branch(f"plan/{CHANGE}"), before)

    def test_without_completion_evidence(self):
        # fails if an acknowledgement is recorded with no verify row or live-check marker
        stage_tasks_edit(self.repo)
        before = ledger_bytes(self.repo)
        r = gates(self.repo, "ledger", "ack-stale", "--reason", "why")
        self.assertRefused(r, NO_EVIDENCE, before)

    def test_a_blank_reason(self):
        # fails if a blank reason is accepted
        run_final_gates(self.repo)
        stage_tasks_edit(self.repo)
        before = ledger_bytes(self.repo)
        r = gates(self.repo, "ledger", "ack-stale", "--reason", "  ")
        self.assertRefused(r, BLANK, before)


class TestNotAGateRun(Base):
    def test_stats_counts_no_stale_ack_gate_run(self):
        # fails if `stale-ack` is not a non-gate event and shows up as a gate
        run_final_gates(self.repo)
        stage_tasks_edit(self.repo)
        self.assertEqual(gates(self.repo, "ledger", "ack-stale", "--reason", "why").returncode, 0)
        r = gates(self.repo, "stats", "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        data = json.loads(r.stdout)
        changes = data["changes"]
        self.assertTrue(changes, r.stdout)
        for ch in changes:
            # `stats` lists non-gate events apart from gate runs: the row
            # may appear under `events`, never as a gate with runs.
            self.assertNotIn("stale-ack", ch.get("gates") or {}, r.stdout)
        events = [ch.get("events") or {} for ch in changes]
        self.assertEqual(sum(e.get("stale-ack", 0) for e in events), 1, r.stdout)


if __name__ == "__main__":
    unittest.main()
