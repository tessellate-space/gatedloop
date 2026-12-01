"""A change handed off, with a real repository, for the tests of change
`checkable-disputes` (the exchange between the implementer's defects and the
author's defence).

`DisputeRepo` is a throwaway repository on the change branch with the change's
plan on disk (a delta spec with two scenarios), two tasks whose authored tests
are handed off and committed (1.1 holds `ORDERS_REL`, fourteen lines; 1.2 holds
`OTHER_REL`, three), and a `unit` gate whose exit status is read from an
untracked file, so one repository records both the red run of a placement and
the green run a `green` defect needs. Its helpers walk the loop's own steps and
read the ledger back.

Stdlib only, per `zero-dep-shim`. Not a test module (no `test` prefix).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"

CHANGE = "demo-change"
HOLDING = f".gatedloop/authored/{CHANGE}"
LEDGER = f".gatedloop/runs/{CHANGE}.jsonl"
MANIFEST = 'gatesVersion: 1\ngates:\n  ci: "true"\n  unit: "sh -c \'exit $(cat .unit-rc)\'"\n'

ORDERS_REL = "tests/test_orders.py"
ORDERS = "".join(f"def test_orders_{n}():\n    assert orders({n}) == {n}\n" for n in range(1, 8))
OTHER_REL = "tests/test_other.py"
OTHER = "def test_other():\n    assert other() == 1\n\n"

# Scenarios a citation can name (change delta specs).
SCENARIO_CARDS = "spec:checkout#Expired card is declined"
SCENARIO_ORDERS = "spec:orders#Duplicate order is rejected"
SPECS = {
    "checkout": "### Requirement: Cards\n\nThe system SHALL check cards.\n\n"
                "#### Scenario: Expired card is declined\n\n- **WHEN** it expired\n"
                "- **THEN** it is declined\n",
    "orders": "### Requirement: Orders\n\nThe system SHALL reject duplicates.\n\n"
              "#### Scenario: Duplicate order is rejected\n\n- **WHEN** it repeats\n"
              "- **THEN** it is rejected\n",
}


def env() -> dict:
    e = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    e.pop("CLAUDE_PROJECT_DIR", None)
    e["CLAUDECODE"] = "1"
    return e


def git(cwd, *args) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, env=env())
    if r.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {r.stderr}")
    return r.stdout.strip()


def out(proc: subprocess.CompletedProcess) -> str:
    return (proc.stdout or "") + (proc.stderr or "")


class DisputeRepo:
    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.email", "t@example.com")
        git(self.root, "config", "user.name", "T")
        exclude = self.root / ".git" / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        exclude.write_text(".unit-rc\n")
        self.write(".gates.yaml", MANIFEST)
        self.write("src/orders.py", "def orders(n):\n    raise NotImplementedError\n")
        change = f"openspec/changes/{CHANGE}"
        self.write(f"{change}/.openspec.yaml", "schema: spec-driven\n")
        for capability, text in SPECS.items():
            self.write(f"{change}/specs/{capability}/spec.md", text)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "init")
        git(self.root, "checkout", "-q", "-b", CHANGE)
        self.unit_rc(1)
        self.hold("1.1", ORDERS_REL, ORDERS)
        self.hold("1.2", OTHER_REL, OTHER)
        self.must("tests", "handoff", CHANGE)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "author tests")

    def cleanup(self) -> None:
        self._tmp.cleanup()

    # ---- running the shim ------------------------------------------------

    def gates(self, *args) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(GATES_SHIM), *args], cwd=self.root,
                              capture_output=True, text=True, env=env())

    def must(self, *args) -> subprocess.CompletedProcess:
        r = self.gates(*args)
        if r.returncode != 0:
            raise AssertionError(f"fixture `gates {' '.join(args)}` failed: {out(r)}")
        return r

    # ---- the loop's steps ------------------------------------------------

    def write(self, rel: str, content: str) -> None:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)

    def hold(self, task: str, rel: str, content: str) -> None:
        self.write(f"{HOLDING}/{task}/{rel}.authored", content)

    def unit_rc(self, rc: int) -> None:
        (self.root / ".unit-rc").write_text(f"{rc}\n")

    def place(self, task: str) -> None:
        self.must("task", "start", task)
        self.must("tests", "place", task)

    def run_unit(self, task: str, passing: bool, attempt: int = 1) -> None:
        """One recorded run of the task's oracle gate, red or green."""
        self.unit_rc(0 if passing else 1)
        r = self.gates("run", "unit", "--task", task, "--attempt", str(attempt))
        self.unit_rc(1)
        if (r.returncode == 0) != passing:
            raise AssertionError(f"fixture unit run for {task} came out the wrong way: {out(r)}")

    def restore_held(self, task: str, rel: str) -> None:
        """What the author does to defend a placed task: the held copy again,
        byte-identical to the placed file (design D1)."""
        self.hold(task, rel, (self.root / rel).read_text())

    def defect(self, task: str, kind: str, detail: str, *cites: str) -> subprocess.CompletedProcess:
        args = ["tests", "defect", task, "--kind", kind, "--detail", detail]
        for c in cites:
            args += ["--cite", c]
        return self.gates(*args)

    def handoff(self, *extra: str) -> subprocess.CompletedProcess:
        return self.gates("tests", "handoff", CHANGE, *extra)

    def defend(self, task: str, why: str, *cites: str) -> subprocess.CompletedProcess:
        args = ["--task", task, "--defend", why]
        for c in cites:
            args += ["--cite", c]
        return self.handoff(*args)

    def age_handoffs(self) -> None:
        """Make every handoff row as an earlier shim wrote it: without the
        dispute stamp. Tasks governed by one keep the old rules."""
        self.rewrite_rows(lambda r: (r.pop("disputes", None), r)[1]
                          if r.get("gate") == "tests-handoff" else r)

    def rewrite_rows(self, fn) -> None:
        p = self.root / LEDGER
        rows = [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
        p.write_text("".join(json.dumps(fn(r)) + "\n" for r in rows))

    # ---- reading the ledger ------------------------------------------------

    def rows(self) -> list:
        p = self.root / LEDGER
        if not p.exists():
            return []
        return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]

    def of(self, gate: str, task: str | None = None) -> list:
        return [r for r in self.rows()
                if r.get("gate") == gate and (task is None or r.get("task") == task)]

    def defects(self, task: str | None = None) -> list:
        return self.of("test-defect", task)

    def defences(self, task: str | None = None) -> list:
        return self.of("test-defence", task)
