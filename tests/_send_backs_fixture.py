"""Shared harness for the plan-send-backs tests (stdlib only, per `zero-dep-shim`).

Builds throwaway git repositories holding one plan, drives `bin/gates` as a
subprocess, and reads or hand-writes the change's durable ledger. Hand-writing
a `plan-returned` row (`append_row`) lets a test pin what the *other* readers
do with such a row without depending on the writer that task 1.1 adds.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"

CHANGE = "plan-x"

CLASSES = ("scope", "approach", "spec-gap", "decision", "collision",
           "drift", "safety", "nit", "other")
SENDERS = ("human", "reviewer")

# Every field of a ledger row at HEAD, plus the three this change appends.
ROW_FIELDS = (
    "ts", "gate", "exit", "duration_ms", "change", "task", "tree", "attempt",
    "approved_by", "sha", "verdict", "outcome", "precondition",
    "precondition_exit", "scope", "cause", "detail", "session", "accepted_by",
    "author", "tests", "base", "no_behaviour", "note", "restart_available",
    "characterization", "kind", "tokens", "window", "messages", "source",
    "loop", "round", "plan_sha", "tasks_sha", "signals", "floor", "classifier",
    "override", "tier", "checker", "report", "snapshot",
    "by", "words", "ref", "v",
)

PROPOSAL = "# Proposal\n\nA throwaway plan.\n"
DESIGN = "# Design\n\nNothing to decide.\n"
SPEC = ("## ADDED Requirements\n\n### Requirement: R\nThe system SHALL do R.\n\n"
        "#### Scenario: S\n- **WHEN** a\n- **THEN** b\n")
TASKS = "- [ ] 1.1 Do the thing in `src/a.py`\n"


def env():
    e = dict(os.environ)
    e["CLAUDECODE"] = "1"
    return e


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True,
                          capture_output=True, text=True).stdout


def run(root, *args, shim=None):
    return subprocess.run([sys.executable, str(shim or GATES_SHIM), *args],
                          cwd=root, capture_output=True, text=True, env=env())


def manifest(loop_lines=("plan-preflight: run",)):
    lines = ["gatesVersion: 1", "approval:", "  plan: self", "gates:",
             '  ci: "true"', '  unit: "true"']
    if loop_lines:
        lines.append("loop:")
        lines += [f"  {x}" for x in loop_lines]
    return "\n".join(lines) + "\n"


def make_repo(tmp, loop_lines=("plan-preflight: run",), tasks=TASKS, change=CHANGE):
    """A git repository on `main` holding one committed plan."""
    root = Path(tmp)
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "T")
    (root / ".gates.yaml").write_text(manifest(loop_lines))
    d = root / "openspec" / "changes" / change
    (d / "specs" / "cap").mkdir(parents=True)
    (d / "proposal.md").write_text(PROPOSAL)
    (d / "design.md").write_text(DESIGN)
    (d / "specs" / "cap" / "spec.md").write_text(SPEC)
    (d / "tasks.md").write_text(tasks)
    (d / ".openspec.yaml").write_text("schema: spec-driven\ncreated: 2026-01-01\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    return root


def ledger_path(root, change=CHANGE):
    return Path(root) / ".gatedloop" / "runs" / f"{change}.jsonl"


def ledger_bytes(root, change=CHANGE):
    p = ledger_path(root, change)
    return p.read_bytes() if p.exists() else None


def rows(root, change=CHANGE):
    p = ledger_path(root, change)
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def open_round(root, change=CHANGE, ok=True):
    """Open round 1 of the full tier (the light floor needs a classifier
    verdict first, so record the shim's `unavailable` one)."""
    c = run(root, "plan", "classify", change, "--unavailable", "timeout")
    assert c.returncode == 0, c.stdout + c.stderr
    r = run(root, "plan", "round", change, "--tier", "full")
    if ok:
        assert r.returncode == 0, r.stdout + r.stderr
    return r


def approval_sha(root, change=CHANGE):
    r = run(root, "approval", "sha", change)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def append_row(root, change=CHANGE, **fields):
    """Hand-write one full-width ledger row, as the shim's writer would."""
    row = {k: None for k in ROW_FIELDS}
    row.update({"ts": "2026-11-20T10:00:00+00:00", "change": change, "v": 1,
                "session": "s1"})
    row.update(fields)
    p = ledger_path(root, change)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")
    return row


def returned_row(root, change=CHANGE, by="human", cls="scope",
                 words="words", ref=None, detail=None, **extra):
    """A `plan-returned` row carrying the plan's current digests."""
    return append_row(root, change, gate="plan-returned", by=by, cause=cls,
                      words=words, ref=ref, detail=detail,
                      plan_sha=approval_sha(root, change), loop=1, **extra)


def normalise(text):
    """Strip what differs between two otherwise identical repositories."""
    text = re.sub(r"[0-9a-f]{40,64}", "<sha>", text)
    text = re.sub(r"\d{4}-\d\d-\d\dT[\d:.]+(\+00:00|Z)?", "<ts>", text)
    text = re.sub(r"/[^\s'\"]*(?:tmp|T)[^\s'\"]*", "<path>", text)
    return text
