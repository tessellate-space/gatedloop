"""The hooks and the Python floor (python-floor D4).

The helpers must keep working on any `python3` down to 3.9, so a machine
with no interpreter at the floor still has its guarded commands matched and
then denied with the launcher's message; the session brief says so up front.
The regressions:
- a helper using syntax above 3.9, `matched=0` in `eval` and a `git commit`
  going through ungated (the silent skip `fail-loud-gates` forbids);
- a guarded command allowed, or an unguarded one denied, when no interpreter
  meets the floor;
- the session brief silent about a missing interpreter, or reporting one
  that is there.

Stdlib only. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import ast
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _hook_fixture import env_without_gates, init_repo  # noqa: E402
from _python_floor_fixture import NO_OLD_INTERPRETER, old_interpreter  # noqa: E402

HELPERS = [REPO / "hooks" / "_gate_match.py", REPO / "hooks" / "_session_brief.py"]
COMMIT_HOOK = REPO / "hooks" / "gate-commit.sh"
BRIEF_HOOK = REPO / "hooks" / "session-brief.sh"
BAD = "/nonexistent/python"

_loader = importlib.machinery.SourceFileLoader("gates_shim_hooks_floor", str(REPO / "bin" / "gates"))
gates = importlib.util.module_from_spec(importlib.util.spec_from_loader(_loader.name, _loader))
_loader.exec_module(gates)


class BaselineSyntaxTest(unittest.TestCase):
    def test_helpers_parse_as_python_3_9(self):
        for path in HELPERS:
            try:
                ast.parse(path.read_text(), feature_version=(3, 9))
            except SyntaxError as exc:
                self.fail(f"{path.relative_to(REPO)} must parse on Python 3.9: {exc}")


class OldInterpreterTest(unittest.TestCase):
    def setUp(self):
        found = old_interpreter(gates.PYTHON_FLOOR)
        if found is None:
            self.skipTest(NO_OLD_INTERPRETER)
        self.old = found.path

    def test_helpers_compile_on_it(self):
        with tempfile.TemporaryDirectory() as cache:
            for path in HELPERS:
                r = subprocess.run([self.old, "-m", "py_compile", str(path)],
                                   env={**os.environ, "PYTHONPYCACHEPREFIX": cache},
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, f"{path.name}: {r.stderr}")

    def test_the_matcher_still_matches_a_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = json.dumps({"tool_input": {"command": "git commit -m x"}, "cwd": tmp})
            r = subprocess.run([self.old, str(HELPERS[0]), "git-commit"], input=payload,
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("matched=1", r.stdout)

    def test_the_brief_helper_runs(self):
        r = subprocess.run([self.old, str(HELPERS[1])], input=json.dumps({"changes": []}),
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


class CommitHookTest(unittest.TestCase):
    def _run(self, command):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(root)
            payload = json.dumps({"tool_input": {"command": command}, "cwd": str(root)})
            return subprocess.run(["bash", str(COMMIT_HOOK)], input=payload, cwd=root,
                                  env=env_without_gates(GATEDLOOP_PYTHON=BAD),
                                  capture_output=True, text=True, timeout=120)

    def test_a_guarded_commit_is_denied_with_the_floor_message(self):
        r = self._run("git commit -m x")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("Python 3.13", r.stderr)
        self.assertIn(BAD, r.stderr)

    def test_an_unguarded_command_passes(self):
        r = self._run("ls")
        self.assertEqual(r.returncode, 0, r.stderr)


class SessionBriefTest(unittest.TestCase):
    def _context(self, python):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(root)
            r = subprocess.run(["bash", str(BRIEF_HOOK)], cwd=root,
                               env=env_without_gates(GATEDLOOP_PYTHON=python),
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_a_missing_interpreter_is_reported_with_the_remedy(self):
        context = self._context(BAD)
        self.assertIn("Python 3.13", context)
        self.assertIn("/gatedloop:gates-init", context)

    def test_a_present_interpreter_adds_no_floor_line(self):
        self.assertNotIn("gates needs Python", self._context(sys.executable))


if __name__ == "__main__":
    unittest.main()
