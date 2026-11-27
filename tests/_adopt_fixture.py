"""An approved plan that binds a saved preflight snapshot, for the tests of
change `approved-tests` (`gates tests adopt`, the handoff's adoption record,
the key `gates plan save` writes).

`AdoptRepo` is `_preflight_fixture.PreflightRepo` carried the rest of the way
to the point an implementation lane starts from. The planner's side runs on
`plan/<change>`: a preflight round (brief, held files for every task, a clean
dry run), `gates plan save`, the plan committed with `x-gatedloop-preflight-
tree` and an approval whose sha the shim computes, then merged to `main`,
which a bare `origin` tracks. The implementer's side is a lane worktree on
branch `<change>` cut from that `main`: where `gates tests adopt` runs.

The key is written here, by `set_key`, and not left to `plan save`: a test of
adoption must not depend on the save's own edit, and the approval sha is read
from the shim after the key is in place, so it covers the key wherever the
shim hashes it.

Stdlib only, per `zero-dep-shim`. Not a test module (no `test` prefix).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from _approved_plan import APPROVED_AT, APPROVER
from _preflight_fixture import CHANGE, MANIFEST, TASKS, PreflightRepo, git, write

BRANCH = f"gatedloop/preflight/{CHANGE}"
REF = f"refs/heads/{BRANCH}"
TRACKING = f"refs/remotes/origin/{BRANCH}"
KEY = "x-gatedloop-preflight-tree"
YAML_REL = f"openspec/changes/{CHANGE}/.openspec.yaml"
HOLDING_REL = f".gatedloop/authored/{CHANGE}"

WIDGET = "def test_widget():\n    assert False\n"
GADGET = "def test_gadget():\n    assert 2\n"
HELPER = "def widget():\n    return 1\n"

# Three tasks with disjoint paths: 1.1 a new test file, 1.2 a rewrite of the
# existing `tests/test_gadget.py`, 2.1 behaviour-free.
HELD = {
    "1.1": {"tests/test_widget.py.authored": WIDGET},
    "1.2": {"tests/test_gadget.py.authored": GADGET},
    "2.1": {"NO-TESTS": "docs only\n"},
}

# Task 1.1 holds two files, so a deleted or an added one can be told apart
# from a whole task going missing.
HELD_TWO_FILES = {
    "1.1": {"tests/test_widget.py.authored": WIDGET, "tests/_widget_helper.py.authored": HELPER},
    "1.2": HELD["1.2"],
    "2.1": HELD["2.1"],
}

# Task 1.2 also holds task 1.1's file (a later task's copy holds the full
# file), so 1.1 and 1.2 share a path.
HELD_SHARED = {
    "1.1": {"tests/test_widget.py.authored": WIDGET},
    "1.2": {"tests/test_gadget.py.authored": GADGET, "tests/test_widget.py.authored": WIDGET},
    "2.1": HELD["2.1"],
}

UNIT_RED_MANIFEST = MANIFEST.replace('unit: "true"', 'unit: "false"')

MOVED_GADGET_TEST = "def test_gadget():\n    assert 3\n"


def set_key(yaml_path: Path, value: str | None) -> None:
    """Make `.openspec.yaml` carry the key once with `value` (in place when a
    line exists, else appended), or not at all when `value` is None."""
    lines = yaml_path.read_text().splitlines()
    kept, seen = [], False
    for line in lines:
        if line.startswith(f"{KEY}:"):
            if value is not None and not seen:
                kept.append(f"{KEY}: {value}")
            seen = True
        else:
            kept.append(line)
    if value is not None and not seen:
        kept.append(f"{KEY}: {value}")
    yaml_path.write_text("\n".join(kept) + "\n")


def key_lines(text: str) -> list[str]:
    return [x for x in text.splitlines() if x.startswith(f"{KEY}:")]


def author_round(pre: PreflightRepo, held: dict | None = None) -> None:
    """One preflight round on `pre`: the brief, a held file for each entry of
    `held` (default `HELD`), and a clean dry run that writes `digests.json`."""
    proc = pre.gates("tests", "brief", CHANGE, "--preflight")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    for task, files in (held if held is not None else HELD).items():
        for rel, text in files.items():
            pre.hold(task, rel, text)
    proc = pre.gates("tests", "handoff", CHANGE, "--dry-run")
    assert proc.returncode == 0, proc.stdout + proc.stderr


def report(proc) -> dict:
    """`gates tests adopt`'s three lines as lists of task ids (`none` is an
    empty list)."""
    out = {}
    for line in proc.stdout.splitlines():
        for name in ("adopted", "stale", "present"):
            if line.startswith(f"{name}:"):
                ids = line.split(":", 1)[1].strip()
                out[name] = [] if ids == "none" else [x.strip() for x in ids.split(",")]
    return out


class AdoptRepo:
    """The planner's repository (`self.root`, with `main`, `origin` and the
    snapshot branch) and the implementer's lane (`self.lane`, on branch
    `<change>`)."""

    def __init__(self, tmp, held: dict | None = None, tasks: str = TASKS,
                 manifest: str = MANIFEST, bind: bool = True, edit_store=None,
                 open_lane: bool = True):
        self.tmp = Path(tmp)
        self.held = held if held is not None else HELD
        self.pre = PreflightRepo(self.tmp / "primary", tasks=tasks, manifest=manifest)
        self.root = self.pre.root
        self.bare = self.tmp / "origin.git"
        self.lane = self.tmp / "lane"
        self.bound = bind
        self._preflight_round(edit_store)
        self.tree = self._approve(bind)
        self._publish_main()
        if open_lane:
            self.open_lane()

    # ---- building ---------------------------------------------------------

    def _must(self, proc, what: str):
        if proc.returncode != 0:
            raise AssertionError(f"fixture `{what}` failed: {proc.stdout}{proc.stderr}")
        return proc

    def _preflight_round(self, edit_store) -> None:
        author_round(self.pre, self.held)
        if edit_store is not None:
            edit_store(self.pre.store)
        self._must(self.pre.gates("plan", "save", CHANGE), "plan save")

    def snapshot_tree(self) -> str:
        return git(self.root, "rev-parse", f"{REF}^{{tree}}").stdout.strip()

    def _approve(self, bind: bool) -> str:
        pre, yaml_path = self.pre, self.root / YAML_REL
        tree = self.snapshot_tree()
        set_key(yaml_path, tree if bind else None)
        sha = self._must(pre.gates("approval", "sha", CHANGE), "approval sha").stdout.strip()
        with yaml_path.open("a") as f:
            f.write(f"x-gatedloop-approved-by: {APPROVER}\n"
                    f"x-gatedloop-approved-at: '{APPROVED_AT}'\n"
                    f"x-gatedloop-approved-sha: {sha}\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-m", f"approved plan: {CHANGE}")
        return tree

    def _publish_main(self) -> None:
        git(self.root, "checkout", "main")
        git(self.root, "merge", "--ff-only", f"plan/{CHANGE}")
        git(self.tmp, "init", "--bare", "-b", "main", str(self.bare))
        git(self.root, "remote", "add", "origin", str(self.bare))
        git(self.root, "push", "-q", "origin", "main")
        git(self.root, "remote", "set-head", "origin", "main")

    def open_lane(self) -> Path:
        git(self.root, "worktree", "add", "-q", "-b", CHANGE, str(self.lane), "main")
        return self.lane

    def move_gadget_test(self) -> None:
        """The merge target changes `tests/test_gadget.py`, the file task 1.2
        rewrites, after the approval; the lane then has it too. The plan is
        untouched, so the approval still holds."""
        write(self.root, "tests/test_gadget.py", MOVED_GADGET_TEST)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-m", "the gadget test moved")
        git(self.root, "push", "-q", "origin", "main")
        git(self.lane, "merge", "-q", "--ff-only", "main")

    # ---- the snapshot branch ------------------------------------------------

    def push_snapshot(self) -> None:
        git(self.root, "push", "-q", "origin", f"{REF}:{REF}")

    def drop_local_snapshot(self) -> None:
        """No local branch and no remote-tracking ref: only `origin` (if it
        was pushed) still has the snapshot."""
        git(self.root, "branch", "-D", BRANCH)
        git(self.root, "update-ref", "-d", TRACKING, check=False)

    @staticmethod
    def advance_branch(repo: Path, ref: str = REF) -> str:
        """A later commit on `ref` whose tree differs from its tip's (one
        extra file), so the tip no longer carries the tree it had. Plumbing
        only, so no working tree is touched. Returns the new tip."""
        tip = git(repo, "rev-parse", ref).stdout.strip()
        entries = git(repo, "ls-tree", tip).stdout
        blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=repo, input="later\n",
                              capture_output=True, text=True, check=True).stdout.strip()
        tree = subprocess.run(["git", "mktree"], cwd=repo, input=entries + f"100644 blob {blob}\tlater.txt\n",
                              capture_output=True, text=True, check=True).stdout.strip()
        new = git(repo, "commit-tree", tree, "-p", tip, "-m", "a later save").stdout.strip()
        git(repo, "update-ref", ref, new)
        return new

    # ---- the lane -----------------------------------------------------------

    @property
    def holding(self) -> Path:
        return self.lane / HOLDING_REL

    @property
    def adopted_json(self) -> Path:
        return self.holding / "ADOPTED.json"

    @property
    def lane_ledger(self) -> Path:
        return self.lane / ".gatedloop" / "runs" / f"{CHANGE}.jsonl"

    def gates(self, *args, cwd=None, **env):
        return self.pre.gates(*args, cwd=cwd or self.lane, **env)

    def adopt(self, **env):
        return self.gates("tests", "adopt", CHANGE, **env)

    def must_adopt(self):
        return self._must(self.adopt(), "tests adopt")

    def handoff(self, *args):
        return self.gates("tests", "handoff", CHANGE, *args)

    def rows(self) -> list[dict]:
        if not self.lane_ledger.exists():
            return []
        return [json.loads(x) for x in self.lane_ledger.read_text().splitlines() if x.strip()]

    def handoff_rows(self) -> list[dict]:
        return [r for r in self.rows() if r.get("gate") == "tests-handoff"]

    def hold_in_lane(self, task: str, rel: str, text: str) -> Path:
        return write(self.holding, f"{task}/{rel}", text)

    def files_of(self, task: str) -> list[str]:
        d = self.holding / task
        return sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file()) if d.is_dir() else []

    def holding_tasks(self) -> list[str]:
        if not self.holding.is_dir():
            return []
        return sorted(p.name for p in self.holding.iterdir() if p.is_dir())

    def snapshot_bytes(self, task: str, rel: str) -> str:
        """A held file as the saved snapshot has it."""
        return git(self.root, "show", f"{self.tree}:authored/{task}/{rel}").stdout
