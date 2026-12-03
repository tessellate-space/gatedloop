"""`gates tests reads` (change `author-read-provenance`, task 1.3, design
D3, D4, D6): the test author's tool calls are logged per agent and closed
into one `author-reads` row in the change's ledger, on its handoff and when
it stops.

These tests pin each row's ledger file, `preflight`, `task`, `agent_id` and
`transcript`, and that `reads` is a list; what `reads` holds is task 1.4's
(`tests/test_author_reads_classify.py`).

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _author_reads_fixture import (  # noqa: E402
    CHANGE, DESIGN, NAMED, SCOPED_AUTHOR, STATE_REL, UNNAMED, ReadsRepo, author_row, entry,
    full_row,
)
from _ledger_fields import LEDGER_FIELDS  # noqa: E402
from _preflight_fixture import git  # noqa: E402


class RecordTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def repo(self, mode="record") -> ReadsRepo:
        return ReadsRepo(Path(self._tmp.name) / str(mode), mode=mode)

    def preflight_dispatch(self, repo: ReadsRepo, agent: str) -> None:
        """A preflight author on `plan/<change>`: its brief, two reads and a
        dry-run handoff."""
        for proc in (repo.brief(agent, preflight=True), repo.read(agent, DESIGN),
                     repo.read(agent, NAMED), repo.handoff(agent, "--dry-run")):
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_a_preflight_handoff_writes_one_row_in_the_change_ledger(self):
        repo = self.repo()
        self.assertEqual(git(repo.root, "branch", "--show-current").stdout.strip(),
                         f"plan/{CHANGE}")
        self.preflight_dispatch(repo, "agent-pre")
        by_file = repo.author_rows_by_file()
        self.assertEqual(list(by_file), [f"{CHANGE}.jsonl"])
        [row] = by_file[f"{CHANGE}.jsonl"]
        self.assertEqual(set(row), set(LEDGER_FIELDS))
        self.assertEqual(row["change"], CHANGE)
        self.assertIs(row["preflight"], True)
        self.assertEqual(row["agent_id"], "agent-pre")
        self.assertIsNone(row["task"])
        self.assertIsNone(row["transcript"])
        self.assertIsInstance(row["reads"], list)

    def test_a_read_after_the_handoff_then_a_stop_writes_a_second_row_and_clears_the_state(self):
        repo = self.repo()
        self.preflight_dispatch(repo, "agent-pre")
        transcript = repo.transcript()
        for proc in (repo.read("agent-pre", UNNAMED), repo.stop("agent-pre", transcript)):
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        by_file = repo.author_rows_by_file()
        self.assertEqual(list(by_file), [f"{CHANGE}.jsonl"])
        first, second = by_file[f"{CHANGE}.jsonl"]
        self.assertIsNone(first["transcript"])
        self.assertIs(second["preflight"], True)
        self.assertEqual(second["agent_id"], "agent-pre")
        self.assertEqual(second["transcript"], str(transcript))
        self.assertIsInstance(second["reads"], list)
        self.assertFalse(repo.log("agent-pre").exists())
        self.assertFalse(repo.meta("agent-pre").exists())

    def test_a_stop_with_nothing_logged_since_the_handoff_writes_no_row(self):
        repo = self.repo()
        self.preflight_dispatch(repo, "agent-pre")
        proc = repo.stop("agent-pre", repo.transcript())
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(len(repo.author_rows("agent-pre")), 1)

    def test_no_brief_off_a_change_branch_writes_no_row_and_removes_the_log(self):
        repo = self.repo()
        repo.read("agent-lost", DESIGN)
        self.assertTrue(repo.log("agent-lost").exists())
        proc = repo.stop("agent-lost", repo.transcript())
        self.assertEqual(repo.author_rows_by_file(), {})
        self.assertFalse(repo.log("agent-lost").exists())
        self.assertNotEqual(proc.stderr.strip(), "")

    def test_another_agent_writes_nothing(self):
        repo = self.repo()
        for proc in (repo.bash("impl-1", f"gates tests brief {CHANGE}", agent_type="tdd-implementer"),
                     repo.read("impl-1", DESIGN, agent_type="tdd-implementer"),
                     repo.stop("impl-1", repo.transcript(), agent_type="tdd-implementer")):
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertFalse((repo.root / STATE_REL).exists())
        self.assertEqual(repo.author_rows_by_file(), {})

    def test_the_plugin_scoped_agent_type_is_recorded(self):
        repo = self.repo()
        repo.bash("agent-scoped", f"gates tests brief {CHANGE}", agent_type=SCOPED_AUTHOR)
        proc = repo.read("agent-scoped", DESIGN, agent_type=SCOPED_AUTHOR)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(repo.log("agent-scoped").exists())
        repo.bash("agent-scoped", f"gates tests handoff {CHANGE}", agent_type=SCOPED_AUTHOR)
        self.assertEqual(len(repo.author_rows("agent-scoped")), 1)

    def test_skip_or_no_key_writes_nothing(self):
        for mode in ("skip", None):
            with self.subTest(mode=mode):
                repo = self.repo(mode)
                for proc in (repo.brief("agent-off"), repo.read("agent-off", DESIGN),
                             repo.handoff("agent-off"), repo.stop("agent-off", repo.transcript())):
                    self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertFalse((repo.root / STATE_REL).exists())
                self.assertEqual(repo.author_rows_by_file(), {})

    def test_a_task_on_the_handoff_sets_the_row_task(self):
        repo = self.repo()
        repo.brief("agent-re")
        repo.read("agent-re", DESIGN)
        proc = repo.handoff("agent-re", "--task", "2.1")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        [row] = repo.author_rows("agent-re")
        self.assertEqual(row["task"], "2.1")
        self.assertIs(row["preflight"], False)
        self.assertIsNone(row["transcript"])

    def test_author_reads_is_never_a_gate_run(self):
        """`gates stats` counts a real gate row under `gates` and an
        `author-reads` row beside it never there (`NON_GATE_EVENTS`)."""
        repo = self.repo()
        repo.append(full_row(gate="ci", exit=0, duration_ms=1000, task="1.1"),
                    author_row([entry(DESIGN, "brief")], task="1.1"))
        r = repo.gates("stats", "--change", CHANGE, "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        [doc] = json.loads(r.stdout)["changes"]
        self.assertEqual(doc["gates"]["ci"]["runs"], 1)
        self.assertNotIn("author-reads", doc["gates"])


if __name__ == "__main__":
    unittest.main()
