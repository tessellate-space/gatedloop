"""The tested OpenSpec range runs from 1.14.3 to 2.4.1 (openspec-2-compat D1):
the shim's constants, the doctor's `openspec-version` row and the ci matrix's
second end.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"
WORKFLOW = REPO / ".github" / "workflows" / "gatedloop.yml"


def load_shim():
    loader = importlib.machinery.SourceFileLoader("gates_shim_range_2x", str(GATES_SHIM))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


class RangeConstants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shim = load_shim()

    def test_the_range_is_1_14_3_to_2_4_1(self):
        self.assertEqual(self.shim.OPENSPEC_MIN, "1.14.3")
        self.assertEqual(self.shim.OPENSPEC_MAX_TESTED, "2.4.1")

    def version_row(self, installed: str):
        rows = [r for r in self.shim.doctor_checks(installed, 1, "/p") if r[1] == "openspec-version"]
        self.assertEqual(len(rows), 1, rows)
        return rows[0]

    def test_the_top_of_the_range_is_ok(self):
        self.assertEqual(self.version_row("2.4.1")[0], "ok")

    def test_the_minimum_is_ok(self):
        self.assertEqual(self.version_row("1.14.3")[0], "ok")

    def test_a_2x_version_inside_the_range_is_ok(self):
        self.assertEqual(self.version_row("2.1.0")[0], "ok")

    def test_one_minor_above_the_range_warns(self):
        self.assertEqual(self.version_row("2.5.0")[0], "warn")


class CiMatrix(unittest.TestCase):
    def test_an_include_leg_pins_2_4_1(self):
        text = WORKFLOW.read_text()
        self.assertIn("include:", text)
        after = text[text.index("include:"):]
        self.assertRegex(after, r"openspec:\s*'2\.4\.1'")

    def test_1_16_0_is_gone(self):
        self.assertNotIn("1.16.0", WORKFLOW.read_text())

    def test_the_primary_legs_stay_on_the_minimum(self):
        text = WORKFLOW.read_text()
        self.assertRegex(text, r"openspec:\s*\[\s*'1\.14\.3'\s*\]")
        self.assertIsNotNone(re.search(r"1\.14\.3", text))


if __name__ == "__main__":
    unittest.main()
