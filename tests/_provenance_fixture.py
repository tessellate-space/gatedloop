"""Shared fixture for the review-provenance tests (change `review-provenance`).

A throwaway repository with change `add-thing` on its own branch, the
host's SubagentStop payload as Claude Code sends it, and readers for the
change's ledger. Used by the shim tests, the hook test, the `via` tests and
the merge-policy tests, so no test file copies it (`gatedloop.test-quality`
item 8).

Stdlib only, per `zero-dep-shim`. Not a test module (no `test` prefix).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"

CHANGE = "add-thing"
MANIFEST = 'gatesVersion: 1\ngates:\n  ci: "true"\n'
SUBAGENT_NAMES = ("convention-review", "gatedloop:convention-review")


def env(**extra) -> dict:
    """The parent environment minus every GIT_* variable, with the agent
    session marker pinned on, so a test behaves the same locally and in CI."""
    e = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    e["CLAUDECODE"] = "1"
    for k, v in extra.items():
        if v is None:
            e.pop(k, None)
        else:
            e[k] = v
    return e


def git(cwd, *args) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, env=env())
    if r.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed in {cwd}: {r.stderr}")
    return r.stdout.strip()


def gates(cwd, *args, stdin=None, **extra_env) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(GATES_SHIM), *args],
        cwd=cwd, input=stdin, capture_output=True, text=True, env=env(**extra_env),
    )


def tree_of(cwd) -> str:
    """`git write-tree` of `cwd`'s index: what a review would be stamped on."""
    return git(cwd, "write-tree")


def read_rows(root, change=CHANGE) -> list:
    p = Path(root) / ".gatedloop" / "runs" / f"{change}.jsonl"
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def all_rows(root) -> list:
    """Every row of every ledger file under `root`."""
    runs = Path(root) / ".gatedloop" / "runs"
    rows = []
    if runs.is_dir():
        for f in sorted(runs.glob("*.jsonl")):
            rows += [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
    return rows


DEFAULT_MESSAGE = "Reviewed the staged diff.\n\nverdict: clean"


def payload(cwd, agent_type="convention-review", agent_id="agent-7",
            transcript=None, message=DEFAULT_MESSAGE, **overrides) -> dict:
    """A SubagentStop payload. `agent_id` / `transcript` / `message` of `None`
    leave the key out, as a hand-written payload that forgot it would. `message`
    is the payload's `last_assistant_message`: by default a reply ending
    `verdict: clean`, so every caller's subagent returns a clean verdict unless
    a test passes another; any other value, a non-string included, is sent as
    given."""
    p = {"hook_event_name": "SubagentStop", "session_id": "s1", "cwd": str(cwd),
         "agent_type": agent_type}
    if agent_id is not None:
        p["agent_id"] = agent_id
    if transcript is not None:
        p["agent_transcript_path"] = str(transcript)
    if message is not None:
        p["last_assistant_message"] = message
    p.update(overrides)
    return p


class ProvRepo:
    """A repository on `main` with change `add-thing` planned, and the
    change's own branch checked out (`on_change=True`)."""

    def __init__(self, tmp, manifest: str = MANIFEST, on_change: bool = True):
        self.tmp = Path(tmp)
        self.root = self.tmp / "repo"
        self.root.mkdir()
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.email", "t@example.com")
        git(self.root, "config", "user.name", "T")
        (self.root / ".gates.yaml").write_text(manifest)
        d = self.root / "openspec" / "changes" / CHANGE
        d.mkdir(parents=True)
        (d / "proposal.md").write_text("# Proposal: Add the thing\n")
        (d / "tasks.md").write_text("## 1. Do it\n\n- [ ] 1.1 Add the thing\n- [ ] 2.1 Add another\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "plan")
        if on_change:
            git(self.root, "checkout", "-q", "-b", CHANGE)
        self.n = 0

    def transcript(self, name="agent.jsonl") -> Path:
        p = self.tmp / name
        p.write_text('{"type":"assistant"}\n')
        return p

    def stage(self, root=None, content=None) -> str:
        """Stage one new file, so the index tree changes; returns the tree."""
        root = Path(root or self.root)
        self.n += 1
        (root / f"file{self.n}.txt").write_text(content or f"content {self.n}\n")
        git(root, "add", "-A")
        return tree_of(root)

    def provenance(self, cwd=None, agent_type="convention-review", agent_id="agent-7",
                   transcript="default", process_cwd=None,
                   message=DEFAULT_MESSAGE) -> subprocess.CompletedProcess:
        """Run `gates review provenance` the way the hook does: the payload
        on stdin, from `process_cwd` (default: the payload's own `cwd`)."""
        cwd = Path(cwd or self.root)
        if transcript == "default":
            transcript = self.transcript()
        body = json.dumps(payload(cwd, agent_type, agent_id, transcript, message))
        return gates(process_cwd or cwd, "review", "provenance", stdin=body)

    def review(self, verdict="clean", *args, cwd=None) -> subprocess.CompletedProcess:
        return gates(cwd or self.root, "review", "record", verdict, *args)

    def rows(self, change=CHANGE) -> list:
        return read_rows(self.root, change)
