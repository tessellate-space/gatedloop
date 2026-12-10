"""`gates doctor`'s `python` row (python-floor D5).

The regressions:
- no row, or not the first, so the adopter cannot see which interpreter ran;
- a uv-found interpreter not warned about (each call pays the lookup) or
  the remedy missing;
- existing `doctor_checks` callers gaining a row they did not ask for;
- a launcher-less run claiming a source it does not have.

Stdlib only. Run with: python3 -m unittest discover -s tests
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

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _python_floor_fixture import floor_interpreter_dir  # noqa: E402

REPO = TESTS.parent
GATES = REPO / "bin" / "gates"
_loader = importlib.machinery.SourceFileLoader("gates_shim_doctor_python", str(GATES))
gates = importlib.util.module_from_spec(importlib.util.spec_from_loader(_loader.name, _loader))
_loader.exec_module(gates)

VERSION, EXE = "3.15.2", "/x/python3.15"


def _rows(source):
    return gates.doctor_checks(gates.OPENSPEC_MAX_TESTED, 1, "/p", python=(VERSION, EXE, source))


def _python_rows(checks):
    return [c for c in checks if c[1] == "python"]


class PythonRowTest(unittest.TestCase):
    def test_one_ok_row_comes_first(self):
        checks = _rows("python3.15")
        self.assertEqual(len(_python_rows(checks)), 1)
        self.assertEqual(checks[0][1], "python")
        level, _title, detail = checks[0]
        self.assertEqual(level, "ok")
        for needle in (VERSION, EXE, "python3.15"):
            self.assertIn(needle, detail)

    def test_env_source_reads_gatedloop_python(self):
        self.assertIn("GATEDLOOP_PYTHON", _rows("env")[0][2])

    def test_uv_source_warns_with_the_remedy(self):
        level, _title, detail = _rows("uv")[0]
        self.assertEqual(level, "warn")
        self.assertIn("export GATEDLOOP_PYTHON=/x/python3.15", detail)
        self.assertIn("found through uv", detail)

    def test_no_source_or_an_unknown_one_says_run_directly(self):
        expected = "3.15.2 at /x/python3.15 (run directly, not through the launcher)"
        for source in (None, "bogus"):
            level, _title, detail = _rows(source)[0]
            self.assertEqual(level, "ok")
            self.assertEqual(detail, expected)

    def test_omitting_python_adds_no_row(self):
        checks = gates.doctor_checks(gates.OPENSPEC_MAX_TESTED, 1, "/p")
        self.assertEqual(_python_rows(checks), [])


class DoctorCommandTest(unittest.TestCase):
    def _doctor(self, argv, env):
        r = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=120)
        return r.stdout + r.stderr

    def test_running_through_an_interpreter_says_run_directly(self):
        env = {k: v for k, v in os.environ.items() if k != "GATEDLOOP_PYTHON_SOURCE"}
        out = self._doctor([sys.executable, str(GATES), "doctor"], env)
        python_lines = [line for line in out.splitlines() if "python" in line.lower() and "directly" in line]
        self.assertTrue(python_lines, out)

    @unittest.skipIf(sys.version_info < tuple(gates.PYTHON_FLOOR), "needs an interpreter at the floor")
    def test_running_the_shim_by_path_names_the_versioned_python(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            floor_dir = floor_interpreter_dir(tmp, gates.PYTHON_FLOOR)
            git_dir = os.path.dirname(shutil.which("git") or "/usr/bin")
            env = {k: v for k, v in os.environ.items() if k != "GATEDLOOP_PYTHON"}
            env["PATH"] = os.pathsep.join([floor_dir, git_dir, "/usr/bin", "/bin"])
            out = self._doctor([str(GATES), "doctor"], env)
            self.assertTrue(any("python3.15" in line for line in out.splitlines()), out)


if __name__ == "__main__":
    unittest.main()
