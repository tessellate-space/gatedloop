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


QUOTE_HINT = ('if this value is a glob, a command or text, put it in single quotes '
              '(SETUP.md, "Quoting values in YAML")')
SPACES_HINT = ('indent with spaces; YAML does not allow tabs here '
               '(SETUP.md, "Quoting values in YAML")')
DUPLICATE_HINT = "remove one of them"


class TestTheHintOnAParseError(unittest.TestCase):
    """D12: the hint follows ` — ` on the same one line, for exactly the
    exception shapes in its table."""

    QUOTE_ROWS = {
        "an alias glob": surface("match: **/*.py"),
        "an alias in a flow list": surface("match: [*.md, docs/**]"),
        "a tag glob": surface("match: !vendor/**"),
        "a colon-space in a command": gate('ci: npm test && echo "status: ok"'),
        "an anchor after a flow list": gate("ci: [ -f Makefile ] && make test"),
        "a quoted word, then more": gate('ci: "make" test'),
        "a value starting with @": gate("ci: @foo"),
        "a value starting with %": gate("ci: %foo"),
        "a value starting with a backtick": gate("ci: `foo`"),
        "a value starting with &&": gate("ci: &&true"),
        "an unknown double-quote escape": gate("ci: \"grep '\\d+'\""),
    }

    def test_each_quoting_row_ends_in_the_quote_hint(self):
        for label, text in self.QUOTE_ROWS.items():
            with self.subTest(row=label):
                r = run_gates(text, "validate")
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertNotIn("Traceback", r.stdout + r.stderr)
                lines = r.stderr.strip().splitlines()
                self.assertEqual(len(lines), 1, r.stderr)
                self.assertTrue(lines[0].endswith(" — " + QUOTE_HINT), lines[0])
                self.assertIn("could not be parsed at line", lines[0])

    def test_a_tab_ends_in_the_spaces_hint(self):
        r = run_gates("gatesVersion: 1\ngates:\n\tci: x\n", "validate")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        lines = r.stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, r.stderr)
        self.assertTrue(lines[0].endswith(" — " + SPACES_HINT), lines[0])

    def test_a_repeated_key_ends_in_remove_one_of_them(self):
        r = run_gates(BASE + '  ci: "false"\n', "validate")
        lines = r.stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, r.stderr)
        self.assertTrue(lines[0].endswith(" — " + DUPLICATE_HINT), lines[0])

    def test_an_unrelated_error_carries_no_hint(self):
        r = run_gates("a: [1, 2\n", "validate")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        lines = r.stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, r.stderr)
        self.assertIn("could not be parsed at line", lines[0])
        self.assertNotIn("Quoting values in YAML", lines[0])
        self.assertNotIn(" — ", lines[0])


class TestRetypedValuesAreNamed(unittest.TestCase):
    """D12: a value YAML retyped where gatedloop expects text fails
    validation, and every command that loads the manifest, naming where."""

    def out(self, r):
        return r.stdout + r.stderr

    def test_an_unquoted_match_of_digits_and_a_colon_names_the_field_and_the_value(self):
        text = surface("match: 1:30")
        r = run_gates(text, "validate")
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertNotIn("Traceback", self.out(r))
        line = next(ln for ln in self.out(r).splitlines() if "surfaces[0].match" in ln)
        self.assertIn("90", line)
        self.assertIn("a number", line)
        self.assertIn('(SETUP.md, "Quoting values in YAML")', line)

    def test_a_command_that_loads_the_manifest_refuses_with_the_same_line(self):
        text = surface("match: 1:30")
        validate_line = next(ln for ln in self.out(run_gates(text, "validate")).splitlines()
                             if "surfaces[0].match" in ln)
        r = run_gates(text, "surfaces", "--changed", "x")
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertNotIn("Traceback", self.out(r))
        self.assertIn(validate_line, self.out(r))

    def test_a_number_in_rules_names_the_rules_field(self):
        text = BASE + "surfaces:\n  - name: a\n    match: '*'\n    rules: [1.5]\n"
        r = run_gates(text, "validate")
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertNotIn("Traceback", self.out(r))
        line = next(ln for ln in self.out(r).splitlines() if "surfaces[0].rules" in ln)
        self.assertIn("1.5", line)
        self.assertIn("a number", line)

    def test_a_top_level_on_names_the_true_key_and_a_boolean(self):
        r = run_gates(BASE + "on: x\n", "validate")
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertNotIn("Traceback", self.out(r))
        line = next(ln for ln in self.out(r).splitlines() if "top level" in ln)
        self.assertIn("True", line)
        self.assertIn("a boolean", line)

    def test_a_number_like_key_under_gates_names_gates_and_a_number(self):
        r = run_gates(BASE + "  1.1: x\n", "validate")
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertNotIn("Traceback", self.out(r))
        line = next(ln for ln in self.out(r).splitlines() if "1.1" in ln)
        self.assertIn("gates", line)
        self.assertIn("a number", line)

    def test_a_gate_command_read_as_a_number_says_to_quote_it(self):
        r = run_gates(gate("ci: 12:30:00"), "validate")
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("gate 'ci' must be a non-empty command string; "
                      "YAML read the unquoted value as a number, so quote it", self.out(r))

    def test_a_quoted_match_validates_clean(self):
        r = run_gates(surface("match: '1:30'"), "validate")
        self.assertEqual(r.returncode, 0, self.out(r))
