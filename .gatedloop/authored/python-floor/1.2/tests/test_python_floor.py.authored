"""The shim's Python floor backstop: `_python_floor_problem` and
`_python_floor_message` (python-floor D2, D3)."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
INSTALL_LINE = "  install one:   uv python install 3.15"
FIRST_LINE = "gatedloop: gates needs Python 3.15 or later and found none."


def _shim():
    loader = importlib.machinery.SourceFileLoader("gates_shim_floor", str(REPO / "bin" / "gates"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


gates = _shim()


class PythonFloorProblemTest(unittest.TestCase):
    def test_the_floor_and_above_are_fine(self):
        self.assertIsNone(gates._python_floor_problem((3, 15, 0), "/p"))
        self.assertIsNone(gates._python_floor_problem((3, 16, 2), "/p"))

    def test_below_the_floor_returns_the_message_naming_the_interpreter(self):
        msg = gates._python_floor_problem((3, 14, 9), "/old/python3")
        self.assertIsInstance(msg, str)
        for needle in ("3.15", "3.14.9", "/old/python3", "python.org", "GATEDLOOP_PYTHON"):
            self.assertIn(needle, msg)
        lines = msg.splitlines()
        self.assertEqual(lines[0], FIRST_LINE)
        self.assertIn(INSTALL_LINE, lines)
        self.assertIn("  looked for: this interpreter (3.14.9 at /old/python3)", lines)

    def test_an_empty_list_renders_nothing(self):
        self.assertIn("  looked for: (nothing)", gates._python_floor_message([]).splitlines())

    def test_places_are_joined_by_comma_space(self):
        msg = gates._python_floor_message([("a", "x"), ("b", "y")])
        self.assertIn("  looked for: a (x), b (y)", msg.splitlines())


if __name__ == "__main__":
    unittest.main()
