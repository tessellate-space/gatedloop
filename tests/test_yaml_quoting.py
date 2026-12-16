"""Repeated keys, quoting help and retyped values in the manifest (openspec
change `bundle-pyyaml`, design D11 and D12).

The regressions:
- a repeated key silently dropping the first block (a second `gates:` or
  `surfaces:` winning without a word), where it must refuse naming the key and
  the position;
- a merge key `<<` refused as a repeat, when YAML defines it and the explicit
  key beside it overrides;
- a parse error on an unquoted glob or command giving no hint that the fix is
  to quote it, or an unrelated error being given that hint;
- a value YAML retyped (`1:30` becoming 90, `on:` becoming `True`) passing
  validation, or crashing a command with a traceback where it should name
  the field.

Real repositories and the real shim. Stdlib only, per `zero-dep-shim`.
Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"

_loader = importlib.machinery.SourceFileLoader("gates_shim_yaml_quoting", str(GATES_SHIM))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
gates = importlib.util.module_from_spec(_spec)
_loader.exec_module(gates)

BASE = 'gatesVersion: 1\ngates:\n  ci: "true"\n'


def clean_env() -> dict:
    return {k: v for k, v in os.environ.items()
            if not k.startswith("GIT_") and k not in ("CLAUDECODE", "PYTHONPATH", "GATEDLOOP_PYTHON")}


def run_gates(manifest: str, *args: str) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True,
                       capture_output=True, env=clean_env())
        (root / ".gates.yaml").write_text(manifest)
        return subprocess.run([sys.executable, str(GATES_SHIM), *args], cwd=root,
                              capture_output=True, text=True, env=clean_env(), timeout=120)


def surface(match_line: str) -> str:
    return BASE + f"surfaces:\n  - name: a\n    {match_line}\n"


def gate(ci_line: str) -> str:
    return f"gatesVersion: 1\ngates:\n  {ci_line}\n"


class TestARepeatedKeyIsRefused(unittest.TestCase):
    """D11: refused for every YAML read, naming the key and the position of
    the second occurrence."""

    def assert_refused(self, r, line, col, key):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        lines = r.stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, r.stderr)
        self.assertIn(".gates.yaml", lines[0])
        self.assertIn(f"at line {line}, column {col}", lines[0])
        self.assertIn(f"found duplicate key {key!r}", lines[0])

    def test_gates_twice_at_the_top_level(self):
        text = BASE + 'gates:\n  ci: "false"\n'
        self.assert_refused(run_gates(text, "validate"), 4, 1, "gates")

    def test_ci_twice_inside_gates(self):
        text = BASE + '  ci: "false"\n'
        self.assert_refused(run_gates(text, "validate"), 4, 3, "ci")

    def test_the_same_key_in_two_different_mappings_is_accepted(self):
        got = gates._parse_yaml_text("a:\n  k: 1\nb:\n  k: 2\n")
        self.assertEqual(got, {"a": {"k": 1}, "b": {"k": 2}})

    def test_a_repeated_key_is_refused_by_the_parser_entry_point_too(self):
        with self.assertRaises(Exception) as cm:
            gates._parse_yaml_text("a: 1\nb: 2\na: 3\n")
        self.assertIn("found duplicate key 'a'", str(cm.exception))


class TestMergeKeysAreAccepted(unittest.TestCase):
    """D11: `<<` is read as YAML defines it, and an explicit key beside it
    overrides the merged one without counting as a repeat."""

    def test_an_explicit_key_overrides_a_merged_one(self):
        text = "base: &b {ci: make, unit: u}\ngates:\n  <<: *b\n  ci: other\n"
        self.assertEqual(gates._parse_yaml_text(text)["gates"], {"ci": "other", "unit": "u"})

    def test_a_merge_of_two_anchors_keeps_the_key_beside_it(self):
        text = "a: &a {x: 1}\nb: &b {y: 2}\nc:\n  <<: [*a, *b]\n  z: 3\n"
        self.assertEqual(gates._parse_yaml_text(text)["c"], {"x": 1, "y": 2, "z": 3})
