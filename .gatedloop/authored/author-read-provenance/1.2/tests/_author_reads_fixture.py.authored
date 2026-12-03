"""Shared fixture for the tests of change `author-read-provenance`.

`ReadsRepo` is `_preflight_fixture.PreflightRepo` (a project on `main`, change
`add-widget` planned on `plan/add-widget`) with a few more committed files,
so every class a recorded read can take has a real path to point at:

- `src/widget.py`, which task 1.1's line names (an `interface` path);
- `tests/test_gadget.py`, which task 1.2 declares under `rewrites:`;
- `tests/test_widget.py`, the test sharing `src/widget.py`'s stem, which
  makes `tests/` a directory the brief looks in for helpers;
- `tests/_widget_fixture.py`, a helper beside the tests the brief lists;
- `tests/test_other.py`, a test nothing declares or places;
- `tests/test_placed.py`, a test a `tests-handoff` row can name;
- `src/x.py` and `src/other.py`, source paths no task names.

It drives `gates tests reads` the way the hook does, with the host's
`PreToolUse` and `SubagentStop` payloads on stdin, and reads back the
change's ledger. `full_row` / `author_row` hand-write a full-width ledger
row, so the readers of an `author-reads` row (`gates tests show`, the merge)
are tested without depending on its writer. Shared by every test module of
the change, so no test file copies a payload or a row (`gatedloop.test-
quality` item 8).

Stdlib only, per `zero-dep-shim`. Not a test module (no `test` prefix).
"""

from __future__ import annotations

import datetime
import functools
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

from _ledger_fields import LEDGER_FIELDS
from _preflight_fixture import CHANGE, MANIFEST, PreflightRepo, env, git, write

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"
HOOK = REPO / "hooks" / "record-author-reads.sh"
HOOKS_JSON = REPO / "hooks" / "hooks.json"
BUILTIN_RULES = (REPO / "rules" / "loop-rules.md").resolve()

AUTHOR = "test-author"
SCOPED_AUTHOR = "gatedloop:test-author"
STATE_REL = ".gatedloop/out/author-reads"

CHANGE_DIR = f"openspec/changes/{CHANGE}"
DESIGN = f"{CHANGE_DIR}/design.md"
NAMED = "src/widget.py"          # task 1.1's line names it
REWRITE = "tests/test_gadget.py"  # task 1.2 declares it under `rewrites:`
SIBLING_TEST = "tests/test_widget.py"  # shares NAMED's stem: the brief's helper search looks beside it
HELPER = "tests/_widget_fixture.py"
OTHER_TEST = "tests/test_other.py"
PLACED_TEST = "tests/test_placed.py"
UNNAMED = "src/other.py"
SOURCE_X = "src/x.py"
HELD_TEST = f".gatedloop/authored/{CHANGE}/1.1/tests/test_widget.py.authored"

EXTRA_FILES = {
    ".gitignore": "__pycache__/\n*.pyc\n",
    NAMED: "".join(f"LINE_{n} = {n}\n" for n in range(1, 61)),
    SOURCE_X: "X = 2\n",
    SIBLING_TEST: "def test_widget():\n    assert True\n",
    OTHER_TEST: "def test_other():\n    assert True\n",
    PLACED_TEST: "def test_placed():\n    assert True\n",
    HELPER: "WIDGET = 1\n",
}


def manifest(mode: str | None = "record") -> str:
    """The preflight fixture's manifest, with `loop.author-reads: <mode>`
    (no `loop` block at all when `mode` is None)."""
    return MANIFEST + (f"loop:\n  author-reads: {mode}\n" if mode else "")


@functools.lru_cache(maxsize=None)
def shim():
    """`bin/gates` loaded as a module (it has no `.py` suffix), once."""
    loader = importlib.machinery.SourceFileLoader("gates_shim_author_reads", str(GATES_SHIM))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def pre_tool(cwd, tool: str, tool_input: dict, agent_id: str, agent_type: str = AUTHOR) -> dict:
    """A `PreToolUse` payload fired inside a subagent, as the host sends it."""
    return {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": str(cwd),
            "agent_type": agent_type, "agent_id": agent_id,
            "tool_name": tool, "tool_input": tool_input}


def stop(cwd, agent_id: str, transcript=None, agent_type: str = AUTHOR) -> dict:
    """A `SubagentStop` payload; `transcript` None leaves the key out."""
    p = {"hook_event_name": "SubagentStop", "session_id": "s1", "cwd": str(cwd),
         "agent_type": agent_type, "agent_id": agent_id, "stop_hook_active": False}
    if transcript is not None:
        p["agent_transcript_path"] = str(transcript)
    return p


def entry(path: str, cls: str, tool: str = "Read", lines=None, count: int = 1) -> dict:
    """One classified read, as an `author-reads` row's `reads` holds it."""
    return {"tool": tool, "path": path, "class": cls, "lines": lines, "count": count}


def full_row(change: str = CHANGE, **fields) -> dict:
    """A full-width ledger row, as the shim's writer would append it."""
    row = {k: None for k in LEDGER_FIELDS}
    row.update({"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "change": change, "v": 1, "session": "s1"})
    row.update(fields)
    return row


def author_row(reads: list, preflight: bool = False, agent_id: str = "agent-1",
               change: str = CHANGE, task=None, transcript=None) -> dict:
    """A hand-written `author-reads` row."""
    return full_row(change, gate="author-reads", exit=0, reads=reads, preflight=preflight,
                    agent_id=agent_id, task=task, transcript=transcript)


def append_rows(ledger: Path, *rows: dict) -> None:
    ledger = Path(ledger)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


class ReadsRepo:
    """The preflight fixture's repository, on `plan/add-widget`, with
    `loop.author-reads: <mode>` and the extra files above committed."""

    def __init__(self, tmp, mode: str | None = "record"):
        self.tmp = Path(tmp).resolve()
        self.pre = PreflightRepo(self.tmp / "repo", manifest=manifest(mode))
        self.root = self.pre.root
        self.change = CHANGE
        for rel, text in EXTRA_FILES.items():
            write(self.root, rel, text)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-m", "the files the reads point at")

    # ---- running ------------------------------------------------------------

    def gates(self, *args, stdin: str | None = None, cwd=None) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(GATES_SHIM), *args], cwd=cwd or self.root,
                              input=stdin, capture_output=True, text=True, env=env(),
                              timeout=120)

    def send(self, payload: dict) -> subprocess.CompletedProcess:
        """`gates tests reads` with `payload` on stdin, as the hook pipes it."""
        return self.gates("tests", "reads", stdin=json.dumps(payload))

    def call(self, agent_id: str, tool: str, tool_input: dict, cwd=None,
             agent_type: str = AUTHOR) -> subprocess.CompletedProcess:
        return self.send(pre_tool(cwd or self.root, tool, tool_input, agent_id, agent_type))

    def read(self, agent_id: str, rel_or_abs, cwd=None, agent_type: str = AUTHOR,
             **extra) -> subprocess.CompletedProcess:
        """A `Read` of `rel_or_abs`, by absolute path as the host's tool takes it."""
        p = Path(rel_or_abs)
        path = p if p.is_absolute() else self.root / p
        return self.call(agent_id, "Read", {"file_path": str(path), **extra}, cwd, agent_type)

    def bash(self, agent_id: str, command: str, cwd=None,
             agent_type: str = AUTHOR) -> subprocess.CompletedProcess:
        return self.call(agent_id, "Bash", {"command": command, "description": "run"}, cwd,
                         agent_type)

    def brief(self, agent_id: str, preflight: bool = False) -> subprocess.CompletedProcess:
        return self.bash(agent_id, f"gates tests brief {self.change}"
                         + (" --preflight" if preflight else ""))

    def handoff(self, agent_id: str, *extra: str) -> subprocess.CompletedProcess:
        return self.bash(agent_id, " ".join(("gates", "tests", "handoff", self.change, *extra)))

    def stop(self, agent_id: str, transcript=None,
             agent_type: str = AUTHOR) -> subprocess.CompletedProcess:
        return self.send(stop(self.root, agent_id, transcript, agent_type))

    def transcript(self, name: str = "agent.jsonl") -> Path:
        p = self.tmp / name
        p.write_text('{"type":"assistant"}\n')
        return p

    # ---- reading ------------------------------------------------------------

    @property
    def ledger(self) -> Path:
        return self.root / ".gatedloop" / "runs" / f"{self.change}.jsonl"

    def rows(self) -> list[dict]:
        return read_jsonl(self.ledger)

    def author_rows(self, agent_id: str | None = None) -> list[dict]:
        """The change's `author-reads` rows, of one agent when named."""
        return [r for r in self.rows() if r.get("gate") == "author-reads"
                and (agent_id is None or r.get("agent_id") == agent_id)]

    def author_rows_by_file(self) -> dict[str, list[dict]]:
        """Every ledger file under `.gatedloop/runs/` that holds an
        `author-reads` row, by file name."""
        out = {}
        runs = self.root / ".gatedloop" / "runs"
        if runs.is_dir():
            for f in sorted(runs.glob("*.jsonl")):
                found = [r for r in read_jsonl(f) if r.get("gate") == "author-reads"]
                if found:
                    out[f.name] = found
        return out

    def log(self, agent_id: str) -> Path:
        return self.root / STATE_REL / f"{agent_id}.jsonl"

    def meta(self, agent_id: str) -> Path:
        return self.root / STATE_REL / f"{agent_id}.meta.json"

    def append(self, *rows: dict) -> None:
        append_rows(self.ledger, *rows)
