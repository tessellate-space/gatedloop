"""A real git repository on a change branch, for the tests of change
`stale-marker-guard` (`gates ledger ack-stale`, the commit check's stale-evidence
report). Stdlib only, per `zero-dep-shim`. Not a test module.

The repository has `main` with one commit holding the manifest, a source file
and `openspec/changes/<CHANGE>/tasks.md`, and the branch `<CHANGE>` cut from it.
Gates are bound to `"true"`, so a gate run is green and writes its evidence for
the tree it ran on.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _usage_fixture import GATES_SHIM, HOOKS, REPO, env  # noqa: E402,F401

CHANGE = "stale-demo"
MANIFEST = ('gatesVersion: 1\ngates:\n  ci: "true"\n  verify: "true"\n  unit: "true"\n')
TASKS = "# Tasks\n\n- [ ] 1.1 first\n"
TASKS_EDITED = "# Tasks\n\n- [x] 1.1 first\n\nNotes: walkthrough recorded.\n"
LEDGER_REL = f".gatedloop/runs/{CHANGE}.jsonl"
TASKS_REL = f"openspec/changes/{CHANGE}/tasks.md"


def git(repo, *args, check=True, **kw):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True,
                          env=env(agent=False), check=check, **kw)


def gates(repo, *args, agent=True, **extra):
    return subprocess.run([sys.executable, str(GATES_SHIM), *args], cwd=repo,
                          capture_output=True, text=True, timeout=120,
                          env=env(agent=agent, **extra))


def make_repo(tmp, manifest=MANIFEST):
    repo = Path(tmp)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.com")
    (repo / ".gates.yaml").write_text(manifest)
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("x = 1\n")
    (repo / "openspec" / "changes" / CHANGE).mkdir(parents=True)
    (repo / TASKS_REL).write_text(TASKS)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    git(repo, "checkout", "-q", "-b", CHANGE)
    return repo


def run_final_gates(repo):
    """The head's completion evidence: a green verify row and a live-check
    marker (a skip marker, since no probe is bound)."""
    for gate in ("verify", "live-check"):
        r = gates(repo, "run", gate)
        assert r.returncode == 0, (gate, r.stdout, r.stderr)


def stage_tasks_edit(repo):
    (repo / TASKS_REL).write_text(TASKS_EDITED)
    git(repo, "add", "--", TASKS_REL)


def stage_source_with_ci(repo, text="x = 2\n"):
    (repo / "src" / "app.py").write_text(text)
    git(repo, "add", "--", "src/app.py")
    r = gates(repo, "run", "ci")
    assert r.returncode == 0, (r.stdout, r.stderr)


def check_commit(repo, *extra):
    tree = git(repo, "write-tree").stdout.strip()
    return gates(repo, "discipline", "check-commit", tree, *extra)


def head(repo):
    return git(repo, "rev-parse", "HEAD").stdout.strip()


def normalized_staged_tree(repo):
    """The staged tree with `.gatedloop/runs/**` stripped, computed with
    plumbing on a scratch index."""
    with tempfile.TemporaryDirectory() as scratch:
        idx = os.path.join(scratch, "index")
        e = env(agent=False, GIT_INDEX_FILE=idx)
        tree = git(repo, "write-tree").stdout.strip()
        subprocess.run(["git", "read-tree", tree], cwd=repo, env=e, check=True,
                       capture_output=True)
        subprocess.run(["git", "rm", "-r", "--cached", "--ignore-unmatch", "-q", "--",
                        ".gatedloop/runs"], cwd=repo, env=e, check=True, capture_output=True)
        return subprocess.run(["git", "write-tree"], cwd=repo, env=e, check=True,
                              capture_output=True, text=True).stdout.strip()


def ledger_bytes(repo):
    p = repo / LEDGER_REL
    return p.read_bytes() if p.exists() else None


def ledger_rows(repo, gate=None):
    p = repo / LEDGER_REL
    if not p.exists():
        return []
    rows = [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
    return [r for r in rows if gate is None or r.get("gate") == gate]


def staged_names(repo):
    return git(repo, "diff", "--cached", "--name-only").stdout.split()
