"""`gates review provenance` (change `review-provenance`, task 1.1).

The command is called only by the SubagentStop hook. It turns the host's
record that the `convention-review` subagent stopped into a
`review-provenance` ledger row, and refuses input that does not look like
that record. Black-box: the shim runs as a subprocess against real git
repositories, as the hook runs it.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _provenance_fixture import (  # noqa: E402
    CHANGE, GATES_SHIM, SUBAGENT_NAMES, ProvRepo, all_rows, gates, git, tree_of,
)


def _shim():
    loader = importlib.machinery.SourceFileLoader("gates_shim_provenance", str(GATES_SHIM))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


class TestProvenanceRow(unittest.TestCase):
    def test_both_agent_type_forms_append_a_row(self):
        # Fails if the shim accepts only one spelling, so the row goes missing
        # under the install whose agent type carries (or lacks) the prefix.
        for agent_type in SUBAGENT_NAMES:
            with self.subTest(agent_type=agent_type), tempfile.TemporaryDirectory() as tmp:
                repo = ProvRepo(tmp)
                tree = repo.stage()
                transcript = repo.transcript()
                r = repo.provenance(agent_type=agent_type, agent_id="agent-42", transcript=transcript)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                rows = [x for x in repo.rows() if x["gate"] == "review-provenance"]
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["agent_id"], "agent-42")
                self.assertEqual(rows[0]["transcript"], str(transcript))
                self.assertEqual(rows[0]["tree"], tree)
                self.assertEqual(rows[0]["change"], CHANGE)

    def test_the_row_carries_every_ledger_field(self):
        # Fails if the row omits a key: an omitted field cannot be
        # reconstructed later, so unused ones are `None`.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            self.assertEqual(repo.provenance().returncode, 0)
            row = repo.rows()[-1]
            self.assertEqual(set(row), set(_shim().LEDGER_ROW_FIELDS))

    def test_ledger_fields_name_agent_id_and_transcript(self):
        # Fails if the union field set does not grow, so the row has nowhere
        # to put the id and the transcript.
        fields = _shim().LEDGER_ROW_FIELDS
        self.assertIn("agent_id", fields)
        self.assertIn("transcript", fields)

    def test_provenance_is_not_a_gate_run(self):
        # Fails if `gates stats` counts the host's record as a gate run.
        self.assertIn("review-provenance", _shim().NON_GATE_EVENTS)


class TestProvenanceRefusals(unittest.TestCase):
    def test_a_missing_agent_id_is_refused(self):
        # Fails if input with no agent id (hand-typed, not from the host) is accepted.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            r = repo.provenance(agent_id=None)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("agent_id", r.stdout + r.stderr)
            self.assertEqual(all_rows(repo.root), [])

    def test_a_missing_transcript_file_is_refused(self):
        # Fails if a transcript path that is not a file is accepted, which is
        # the whole difference between the host's record and a typed one.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            ghost = Path(tmp) / "never-written.jsonl"
            r = repo.provenance(transcript=ghost)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("transcript", (r.stdout + r.stderr).lower())
            self.assertEqual(all_rows(repo.root), [])

    def test_no_transcript_path_at_all_is_refused(self):
        # Fails if an absent `agent_transcript_path` is read as acceptable.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            r = repo.provenance(transcript=None)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertEqual(all_rows(repo.root), [])

    def test_another_agent_type_is_refused(self):
        # Fails if any subagent's stop becomes review provenance.
        for agent_type in ("test-author", "merge-runner", "tdd-implementer", None):
            with self.subTest(agent_type=agent_type), tempfile.TemporaryDirectory() as tmp:
                repo = ProvRepo(tmp)
                repo.stage()
                r = repo.provenance(agent_type=agent_type)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertEqual(all_rows(repo.root), [])

    def test_unparseable_input_is_refused(self):
        # Fails if garbage on stdin is swallowed instead of refused loudly.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            r = gates(repo.root, "review", "provenance", stdin="not json")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertEqual(all_rows(repo.root), [])


class TestOffAChangeBranch(unittest.TestCase):
    def test_the_merge_target_writes_no_row_and_exits_0(self):
        # Fails if a review on `main` mints a ledger keyed on a non-change.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp, on_change=False)
            repo.stage()
            r = repo.provenance()
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(all_rows(repo.root), [])

    def test_a_plan_branch_writes_no_row_and_exits_0(self):
        # Fails if the plan loop's own reviews on `plan/<change>` leave rows.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp, on_change=False)
            git(repo.root, "checkout", "-q", "-b", f"plan/{CHANGE}")
            repo.stage()
            r = repo.provenance()
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(all_rows(repo.root), [])


class TestPayloadCwd(unittest.TestCase):
    def test_the_payload_cwd_picks_the_worktree_not_the_process_cwd(self):
        # Fails if the shim resolves the repository from its own cwd: the hook
        # runs in the session's directory, the review in a lane worktree, and
        # the row would land in (or be refused by) the wrong ledger and tree.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp, on_change=False)          # primary stays on main
            lane = Path(tmp) / "lane"
            git(repo.root, "worktree", "add", "-q", "-b", CHANGE, str(lane), "main")
            lane_tree = repo.stage(root=lane)
            transcript = repo.transcript()
            r = repo.provenance(cwd=lane, transcript=transcript, process_cwd=repo.root)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            rows = [x for x in all_rows(lane) if x["gate"] == "review-provenance"]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["tree"], lane_tree)
            self.assertNotEqual(rows[0]["tree"], tree_of(repo.root))
            self.assertEqual(all_rows(repo.root), [])


if __name__ == "__main__":
    unittest.main()
