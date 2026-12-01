"""`hooks/record-review-provenance.sh` and its `SubagentStop` registration
(change `review-provenance`, task 1.2).

The hook pipes the host's SubagentStop payload to `gates review provenance`
and never blocks the host: it always exits 0, reporting a failure on stderr
as `record-ask.sh` does. Driven with real git repositories and a recorded
payload.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _provenance_fixture import (  # noqa: E402
    REPO, SUBAGENT_NAMES, ProvRepo, all_rows, env, payload,
)

HOOK = REPO / "hooks" / "record-review-provenance.sh"
HOOKS_JSON = REPO / "hooks" / "hooks.json"


def _run_hook(cwd, body: dict, plugin_root=REPO) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(HOOK)], cwd=cwd, input=json.dumps(body), capture_output=True, text=True,
        env=env(CLAUDE_PLUGIN_ROOT=str(plugin_root)),
    )


class TestHookRecords(unittest.TestCase):
    def test_a_recorded_payload_appends_one_row(self):
        # Fails if the hook script is missing or does not hand the payload to
        # the shim, so a subagent review leaves no provenance.
        for agent_type in SUBAGENT_NAMES:
            with self.subTest(agent_type=agent_type), tempfile.TemporaryDirectory() as tmp:
                repo = ProvRepo(tmp)
                tree = repo.stage()
                r = _run_hook(repo.root, payload(repo.root, agent_type, "agent-9", repo.transcript()))
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                rows = [x for x in repo.rows() if x["gate"] == "review-provenance"]
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["agent_id"], "agent-9")
                self.assertEqual(rows[0]["tree"], tree)

    def test_another_agent_leaves_no_row_and_the_hook_still_exits_0(self):
        # Fails if the hook records (or blocks on) a subagent that is not the reviewer.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            r = _run_hook(repo.root, payload(repo.root, "test-author", "agent-3", repo.transcript()))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(all_rows(repo.root), [])


class TestHookNeverBlocks(unittest.TestCase):
    def test_a_failing_shim_leaves_exit_0_no_row_and_stderr(self):
        # Fails if a recording failure propagates as a non-zero hook exit,
        # which would block the host's subagent stop, or is swallowed silently.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            fake = Path(tmp) / "fake-plugin"
            (fake / "bin").mkdir(parents=True)
            shim = fake / "bin" / "gates"
            shim.write_text('#!/bin/sh\ncat >/dev/null\necho "boom: provenance refused" >&2\nexit 1\n')
            shim.chmod(0o755)
            r = _run_hook(repo.root, payload(repo.root, "convention-review", "agent-1", repo.transcript()),
                          plugin_root=fake)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("boom", r.stderr)
            self.assertEqual(all_rows(repo.root), [])

    def test_a_refusal_by_the_real_shim_still_exits_0(self):
        # Fails if the hook turns the shim's own refusal (no transcript on
        # disk) into a blocking exit.
        with tempfile.TemporaryDirectory() as tmp:
            repo = ProvRepo(tmp)
            repo.stage()
            r = _run_hook(repo.root, payload(repo.root, "convention-review", "agent-1",
                                             Path(tmp) / "absent.jsonl"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stderr.strip())
            self.assertEqual(all_rows(repo.root), [])


class TestHooksJson(unittest.TestCase):
    def test_subagent_stop_registers_the_script_for_the_reviewer_only(self):
        # Fails if the script is not registered, or its matcher also fires for
        # other subagents or misses the plugin-scoped agent name.
        hooks = json.loads(HOOKS_JSON.read_text())["hooks"]
        entries = hooks.get("SubagentStop", [])
        found = [e for e in entries
                 if any("record-review-provenance.sh" in h.get("command", "") for h in e.get("hooks", []))]
        self.assertEqual(len(found), 1, "exactly one SubagentStop entry runs the script")
        self.assertEqual(found[0].get("matcher"), "^(gatedloop:)?convention-review$")
        command = found[0]["hooks"][0]["command"]
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/hooks/record-review-provenance.sh", command)


if __name__ == "__main__":
    unittest.main()
