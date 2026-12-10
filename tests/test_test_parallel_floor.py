"""`scripts/test-parallel` refuses to run below the Python floor and exports
the interpreter to the modules it runs (python-floor D2, D11).

The regressions:
- the suite running on an interpreter below the floor and reporting
  failures nobody can explain;
- `GATEDLOOP_PYTHON` left unset (or empty), so the tests' own shim runs
  pick a different interpreter from the one running the suite;
- an adopter's explicit `GATEDLOOP_PYTHON` overwritten;
- the script's floor literal drifting from the shim's.

Stdlib only. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "test-parallel"
SHIM = REPO / "bin" / "gates"


def _load(path, name):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


def _load_script(env_value):
    """Load the script with `GATEDLOOP_PYTHON` set to `env_value` (None: unset)."""
    saved = os.environ.get("GATEDLOOP_PYTHON")
    try:
        if env_value is None:
            os.environ.pop("GATEDLOOP_PYTHON", None)
        else:
            os.environ["GATEDLOOP_PYTHON"] = env_value
        return _load(SCRIPT, "test_parallel_floor_under_test")
    finally:
        if saved is None:
            os.environ.pop("GATEDLOOP_PYTHON", None)
        else:
            os.environ["GATEDLOOP_PYTHON"] = saved


class FloorProblemTest(unittest.TestCase):
    def test_at_or_above_the_floor_is_fine(self):
        mod = _load_script(None)
        self.assertIsNone(mod.floor_problem((3, 15, 0)))
        self.assertIsNone(mod.floor_problem((3, 16, 1)))

    def test_below_the_floor_names_both_versions(self):
        message = _load_script(None).floor_problem((3, 14, 9))
        self.assertIn("3.15", message)
        self.assertIn("3.14.9", message)
        self.assertNotIn("\n", message.strip())

    def test_the_scripts_floor_equals_the_shims(self):
        shim = _load(SHIM, "gates_shim_for_test_parallel_floor")
        self.assertEqual(_load_script(None).PYTHON_FLOOR, shim.PYTHON_FLOOR)


class ExportedInterpreterTest(unittest.TestCase):
    def test_unset_becomes_the_running_interpreter(self):
        self.assertEqual(_load_script(None).ENV["GATEDLOOP_PYTHON"], sys.executable)

    def test_empty_counts_as_unset(self):
        self.assertEqual(_load_script("").ENV["GATEDLOOP_PYTHON"], sys.executable)

    def test_an_explicit_value_is_kept(self):
        self.assertEqual(_load_script("/x/python").ENV["GATEDLOOP_PYTHON"], "/x/python")


if __name__ == "__main__":
    unittest.main()
