"""An unparseable manifest fails loud in one line (loop-hardening D6,
#109).

The regression: a `.gates.yaml` left with merge-conflict markers crashed
every subcommand with a parser traceback, and the commit hook reported the
crash as "this branch is shared with another worktree". Now the shim exits 1
with one line -- the file, the position, the reason -- and says when the file
holds conflict markers. No traceback reaches the user.

Real repositories and the real shim, one parser, always run (openspec change
`bundle-pyyaml`: the fallback path and the skip-unless-installed split are
gone).

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"

CONFLICTED = """\
gatesVersion: 1
gates:
<<<<<<< HEAD
  ci: "true"
=======
  ci: "false"
>>>>>>> other-branch
"""

CONFLICT_LINE = ".gates.yaml could not be parsed at line 3, column 1"


def _gates(root: Path, *args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run([sys.executable, str(GATES_SHIM), *args], cwd=root,
                          capture_output=True, text=True, env=env, timeout=60)


def _repo(tmp: str, manifest: str) -> Path:
    root = Path(tmp)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
    (root / ".gates.yaml").write_text(manifest)
    return root


class AConflictedManifest(unittest.TestCase):
    def test_it_is_refused_in_one_line_naming_the_markers(self):
        for cmd in (("validate",), ("discipline", "check-worktree")):
            with self.subTest(cmd), tempfile.TemporaryDirectory() as tmp:
                r = _gates(_repo(tmp, CONFLICTED), *cmd)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertNotIn("Traceback", r.stderr)
                self.assertIn(CONFLICT_LINE, r.stderr)
                self.assertIn("`<<<<<<<`", r.stderr)
                self.assertIn("merge-conflict markers", r.stderr)
                self.assertIn("resolve the conflict first", r.stderr)
                self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)


class AnyOtherParseError(unittest.TestCase):
    def test_the_parser_names_the_position_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _repo(tmp, 'gatesVersion: 1\ngates:\n  ci: [unclosed\n')
            r = _gates(root, "validate")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertNotIn("Traceback", r.stderr)
            self.assertRegex(r.stderr, r"^gatedloop: \.gates\.yaml could not be parsed at line \d+, column \d+: ")
            self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)


if __name__ == "__main__":
    unittest.main()
