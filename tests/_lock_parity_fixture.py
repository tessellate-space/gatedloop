"""Shared fixtures for change `lock-parity`: one lane state, read by the lock
in the lane and in a clone shaped like a CI checkout.

The behaviour under test is which merge target git lets the shim resolve and
which commits it can walk -- `origin/HEAD`, local branches, remote-tracking
refs, a shallow history. Only a real repository has those, so every fixture
here builds one on `_lock_fixture.LockRepo` (a bare `origin`, a lane
worktree, the loop's own steps) and reads it through the shim.

- `plan`, `tick`, `done`: an unticked plan on `main`, and a task done the
  loop's way, ticked in `tasks.md` so the completion walk can see it.
- `target_commit`: another integrator lands a commit on `origin`'s main,
  and the lane fetches it.
- `completed_lane`: task 1.1 done and committed, optionally with a `halt`
  row naming it afterwards (#257's shape).
- `forge_clone`: a clone of `origin` detached at a head, with no
  `origin/HEAD` and no local `main` -- what a pull request's checkout
  leaves -- optionally shallow, or with no remote-tracking target either.
- `drop_lane_target`: the lane's repository with no merge target at all.

Stdlib only, per `zero-dep-shim`. Not a test module (no `test` prefix).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from _lock_fixture import TEST_V1, LockRepo
from _merge_fixture import CHANGE, LEDGER_REL, MergeRepo, git

TASKS_REL = f"openspec/changes/{CHANGE}/tasks.md"
HOLDING = f".gatedloop/authored/{CHANGE}"
PREFLIGHT = f".gatedloop/out/preflight/{CHANGE}/authored"

THREE_TASKS = (
    "## 1. Do it\n\n"
    "- [ ] 1.1 Add the thing\n"
    "- [ ] 1.2 Extend the thing\n"
    "- [ ] 1.3 Document it\n"
)

# What the completion walk's refusal names (lock-parity D2): the remedy, and
# one of two distinct causes.
REMEDY = "git remote set-head origin --auto"
NO_TARGET = "no merge target"
NO_MERGE_BASE = "no merge-base"

# A re-handoff of task 1.1 that changes its placed test.
REVISED = TEST_V1 + "\n\ndef test_thing_again():\n    assert thing() == 1\n"


def plan(repo: LockRepo, tasks: str = THREE_TASKS, files: dict | None = None) -> None:
    """Land the plan (and any pre-existing project file) on `main` and push
    it, before the change branch is cut."""
    p = repo.primary
    for rel, content in {TASKS_REL: tasks, **(files or {})}.items():
        f = p / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content)
    repo.approve_plan()
    git(p, "add", "-A")
    git(p, "commit", "-q", "-m", "plan: amended")
    git(p, "push", "-q", "origin", "HEAD:main")


def tick(repo: LockRepo, task: str) -> None:
    f = repo.lane / TASKS_REL
    f.write_text(f.read_text().replace(f"- [ ] {task} ", f"- [x] {task} "))


def target_commit(repo: MergeRepo, files: dict, subject: str = "upstream change") -> None:
    """Another integrator lands a commit on origin's main; a `None` content
    deletes the file. The lane then fetches it."""
    other = repo.other
    git(other, "pull", "-q", "--ff-only", "origin", "main")
    for rel, content in files.items():
        f = other / rel
        if content is None:
            f.unlink()
        else:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(content)
    git(other, "add", "-A")
    git(other, "commit", "-q", "-m", subject)
    git(other, "push", "-q", "origin", "HEAD:main")
    git(repo.lane, "fetch", "-q", "origin")


def done(repo: LockRepo, task: str, extra: dict | None = None) -> str:
    """One task the loop's way: place, red, implement (plus any `extra`
    files), tick, gated commit."""
    repo.place(task)
    repo.red(task)
    repo.write(f"src/task_{task.replace('.', '_')}.txt", f"task {task}\n")
    for rel, content in (extra or {}).items():
        repo.write(rel, content)
    tick(repo, task)
    return repo.gated_commit(f"task {task}", task)


def completed_lane(tmp: Path, halt: bool = False) -> LockRepo:
    """Tasks 1.1-1.3 authored (`_lock_fixture.AUTHORED`), 1.1 done and
    committed; with `halt`, a committed `halt` row names 1.1 afterwards."""
    repo = LockRepo(Path(tmp))
    plan(repo)
    repo.start_change(lane=True)
    repo.author()
    done(repo, "1.1")
    if halt:
        repo.must("halt", "record", "stalled", "--task", "1.1")
        repo.gated_commit("halt at 1.1")
    return repo


def defect_at(repo: LockRepo, task: str, kind: str = "setup") -> str:
    """Record a test defect against `task` and commit the ledger row."""
    repo.must("tests", "defect", task, "--kind", kind, "--detail", "the fixture's defect",
              "--cite", ".gates.yaml:1")  # every fixture repo commits its manifest
    return repo.gated_commit(f"test defect: {task}")


def hold(repo: LockRepo, task: str, rel: str, content: str, root: str = HOLDING) -> Path:
    """Write `<root>/<task>/<rel>.authored` (or a bare `NO-TESTS` when `rel`
    is that name) in the lane."""
    name = rel if rel == "NO-TESTS" else f"{rel}.authored"
    p = repo.lane / root / task / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    return p


def clear_holding(repo: LockRepo, task: str) -> None:
    """Remove a task's holding files, whether or not the handoff already did."""
    shutil.rmtree(repo.lane / HOLDING / task, ignore_errors=True)


def ledger_bytes(repo: LockRepo) -> bytes:
    p = repo.lane / LEDGER_REL
    return p.read_bytes() if p.exists() else b""


def drop_lane_target(repo: LockRepo) -> None:
    """Leave the lane's repository no merge target: no `origin/HEAD`, no
    local `main` or `master`, no remote-tracking `origin/main`."""
    git(repo.lane, "remote", "set-head", "origin", "-d")
    git(repo.primary, "branch", "-m", "main", "trunk")
    git(repo.lane, "update-ref", "-d", "refs/remotes/origin/main")


def push_head(repo: MergeRepo) -> str:
    """Push the lane's branch to `origin`, as a pull request's head is."""
    git(repo.lane, "push", "-q", "-f", "origin", f"HEAD:refs/heads/{CHANGE}")
    return git(repo.lane, "rev-parse", "HEAD")


def forge_clone(repo: MergeRepo, sha: str, name: str = "forge", shallow: bool = False,
                drop_target: bool = False) -> Path:
    """A clone of `origin` detached at `sha` with no `origin/HEAD` and no
    local `main`. `shallow` makes it `--depth 1 --no-single-branch` (a
    `file://` URL, so the depth takes effect; every branch, so
    `origin/main` stays and the missing piece is the merge-base).
    `drop_target` also deletes `refs/remotes/origin/main`."""
    dest = repo.tmp / name
    args = ["clone", "-q"]
    if shallow:
        args += ["--depth", "1", "--no-single-branch"]
    git(repo.tmp, *args, f"file://{repo.bare}", str(dest))
    git(dest, "checkout", "-q", "--detach", sha)
    git(dest, "symbolic-ref", "--delete", "refs/remotes/origin/HEAD", check=False)
    git(dest, "branch", "-q", "-D", "main", check=False)
    if drop_target:
        git(dest, "update-ref", "-d", "refs/remotes/origin/main")
    return dest


def first_problem(proc) -> str:
    """The subject of the first problem `gates tests check` lists: the text
    of its first `  - ` bullet before the first `: ` (a path or a task).
    The header above the bullets and each problem's wording differ by reader
    by design; the subject does not."""
    for line in (proc.stderr or "").splitlines():
        if line.startswith("  - "):
            return line[4:].split(": ", 1)[0].strip()
    return ""
