"""Shared harness for the plan-amendment-staleness tests (stdlib only, per
`zero-dep-shim`).

Builds on `_preflight_fixture.PreflightRepo`: a real repository whose `main`
holds a small project and whose `plan/<change>` branch holds the plan. This
module adds what the three test modules of the change share: committing on
another branch without leaving the plan branch, putting the plan on the
merge target (an amendment), and reading the shim's public outputs (the
preflight brief's stale and kept sets, the plan's current digests, the plan
check's findings). Not a test module (no `test` prefix).
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import re
import tempfile
from pathlib import Path

from _preflight_fixture import GATES_SHIM, MANIFEST, PreflightRepo, git, write

RUN_MANIFEST = MANIFEST + "loop:\n  plan-preflight: run\n"

_SHIM = None


def shim():
    """`bin/gates` loaded as a module (it has no `.py` suffix), once."""
    global _SHIM
    if _SHIM is None:
        loader = importlib.machinery.SourceFileLoader("gates_shim_staleness", str(GATES_SHIM))
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(module)
        _SHIM = module
    return _SHIM


def out(proc) -> str:
    return proc.stdout + proc.stderr


def _ids(value: str) -> set:
    value = value.strip()
    if value == "none":
        return set()
    return {x.strip() for x in value.split(",") if x.strip()}


def preflight_sets(repo: PreflightRepo) -> tuple[set, set]:
    """The (stale, kept) task ids of `gates tests brief <change> --preflight`."""
    r = repo.gates("tests", "brief", repo.change, "--preflight")
    assert r.returncode == 0, out(r)
    stale = re.search(r"^Stale — author these: (.*)$", r.stdout, re.M)
    kept = re.search(r"^Kept from an earlier round — [^:]*: (.*)$", r.stdout, re.M)
    assert stale and kept, r.stdout
    return _ids(stale.group(1)), _ids(kept.group(1))


def digests(repo: PreflightRepo) -> dict:
    """The plan's current `{plan_sha, tasks_sha}` from `gates plan status --json`."""
    r = repo.gates("plan", "status", repo.change, "--json")
    assert r.returncode == 0, out(r)
    return json.loads(r.stdout)["digests"]


def tasks_sha(repo: PreflightRepo) -> str:
    return digests(repo)["tasks_sha"]


def approval_sha(repo: PreflightRepo) -> str:
    r = repo.gates("approval", "sha", repo.change)
    assert r.returncode == 0, out(r)
    return r.stdout.strip()


def plan_check(repo: PreflightRepo, *extra) -> tuple[int, list, str]:
    """`gates plan check <change> --json [extra]`: (exit, findings, raw output)."""
    r = repo.gates("plan", "check", repo.change, "--json", *extra)
    try:
        doc = json.loads(r.stdout)
    except ValueError as exc:
        raise AssertionError(f"plan check printed no JSON: {out(r)}") from exc
    return r.returncode, doc["findings"], out(r)


def of_kind(findings: list, kind: str) -> list:
    return [f for f in findings if f["kind"] == kind]


def commit(repo: PreflightRepo, message: str, *paths: str) -> None:
    """Stage `paths` (everything when none) on the current branch and commit."""
    if paths:
        git(repo.root, "add", "--", *paths)
    else:
        git(repo.root, "add", "-A")
    git(repo.root, "commit", "-q", "-m", message)


def commit_on(repo: PreflightRepo, branch: str, files: dict, start: str | None = None) -> None:
    """Commit `files` ({rel: text}) on `branch` from a throwaway worktree, so
    the primary checkout (the plan branch) is never switched. `start` cuts
    the branch first when it does not exist yet."""
    wt = Path(tempfile.mkdtemp(prefix="wt-", dir=repo.root.parent))
    wt.rmdir()
    if start is not None:
        git(repo.root, "worktree", "add", "-q", "-b", branch, str(wt), start)
    else:
        git(repo.root, "worktree", "add", "-q", str(wt), branch)
    try:
        for rel, text in files.items():
            write(wt, rel, text)
        git(wt, "add", "-A")
        git(wt, "commit", "-q", "-m", f"on {branch}")
    finally:
        git(repo.root, "worktree", "remove", "--force", str(wt))


def plan_on_target(repo: PreflightRepo, target: str = "main") -> None:
    """Make `target` hold the plan as the plan branch has it now: the
    approved plan an amendment is compared with."""
    git(repo.root, "branch", "-f", target, "HEAD")


def amend_tasks(repo: PreflightRepo, text: str) -> None:
    """Replace the plan's `tasks.md` on the plan branch and commit it."""
    repo.set_tasks(text)
    commit(repo, "amend the plan", f"{repo.rel_dir}/tasks.md")
