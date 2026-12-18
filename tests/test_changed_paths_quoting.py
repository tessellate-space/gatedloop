"""Changed-file readers see plain paths for non-ASCII names (git `-z`)."""

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SHIM = REPO / "bin" / "gates"

MANIFEST = """\
gatesVersion: 1
taskSource: openspec
gates:
  ci: "echo FULL-CI"
surfaces:
  - name: src
    match: "src/**"
    live-check: "echo LIVE-SRC; exit 3"
    gates:
      ci: "echo SCOPED-CI"
"""


def _env(**extra):
    e = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    e["CLAUDECODE"] = ""
    e.update(extra)
    return e


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True, env=_env())


def make_repo(tmp) -> Path:
    root = Path(tmp)
    git(root, "init", "-b", "main")
    git(root, "config", "core.quotePath", "true")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "T")
    git(root, "config", "commit.gpgsign", "false")
    (root / ".gitignore").write_text(".gatedloop/\n")
    (root / ".gates.yaml").write_text(MANIFEST)
    git(root, "add", "-A")
    git(root, "commit", "-m", "init")
    return root


def write_src(root: Path, name="é.py") -> str:
    p = root / "src" / name
    p.parent.mkdir(exist_ok=True)
    p.write_text("x = 1\n")
    return f"src/{name}"


def gates(root, *args):
    return subprocess.run([sys.executable, str(SHIM), *args], cwd=root, env=_env(),
                          capture_output=True, text=True)


class ChangedPathsQuoting(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = make_repo(self._tmp.name)

    def test_untracked_path_selects_surface(self):
        write_src(self.root)
        r = gates(self.root, "surfaces")
        self.assertTrue(any(l.startswith("src:") for l in r.stdout.splitlines()), r.stdout)

    def test_staged_path_selects_surface_and_scopes_ci(self):
        rel = write_src(self.root)
        git(self.root, "add", rel)
        r = gates(self.root, "surfaces")
        self.assertTrue(any(l.startswith("src:") for l in r.stdout.splitlines()), r.stdout)
        ci = gates(self.root, "run", "ci")
        self.assertIn("ci[src]", ci.stdout + ci.stderr)
        self.assertNotIn("ci[full]", ci.stdout + ci.stderr)

    def test_branch_diff_runs_surface_live_check(self):
        git(self.root, "checkout", "-b", "feat")
        rel = write_src(self.root)
        git(self.root, "add", rel)
        git(self.root, "commit", "-m", "add")
        r = gates(self.root, "run", "live-check")
        self.assertIn("LIVE-SRC", r.stdout + r.stderr)
        self.assertEqual(r.returncode, 3)

    def test_merged_diff_for_confirm(self):
        tip = git(self.root, "rev-parse", "HEAD").stdout.strip()
        rel = write_src(self.root)
        ledger = self.root / ".gatedloop" / "runs" / "x.jsonl"
        ledger.parent.mkdir(parents=True, exist_ok=True)
        ledger.write_text("{}\n")
        git(self.root, "add", rel)
        git(self.root, "add", "-f", ".gatedloop/runs/x.jsonl")
        git(self.root, "commit", "-m", "merge")
        loader = importlib.machinery.SourceFileLoader("gates_shim_quoting", str(SHIM))
        mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(mod)
        self.assertEqual(mod._merged_diff_for_confirm(self.root, "x", tip), (["src/é.py"], None))


if __name__ == "__main__":
    unittest.main()
