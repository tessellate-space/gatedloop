"""`_approval_meta` keeps an approval timestamp's ISO form when YAML retypes
it (openspec change `bundle-pyyaml`, design D5, "Dates in approval metadata").

The shim writes `x-gatedloop-approved-at` quoted, but a hand edit can leave it
bare, and YAML then reads it as a `datetime`. The regression: `str(datetime)`
turning `2026-10-20T07:19:25+00:00` into `2026-10-20 07:19:25+00:00`, a value
every approval reader would then compare or print differently.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"

_loader = importlib.machinery.SourceFileLoader("gates_shim_approval_meta_dates", str(GATES_SHIM))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
gates = importlib.util.module_from_spec(_spec)
_loader.exec_module(gates)


def approved_at(value_text: str):
    data = gates._parse_yaml_text(f"x-gatedloop-approved-at: {value_text}\n")
    return gates._approval_meta(data)[1]


class TestApprovedAtKeepsItsIsoForm(unittest.TestCase):
    def test_an_unquoted_timestamp_with_an_offset_reads_back_exactly(self):
        self.assertEqual(approved_at("2026-10-20T07:19:25.747201+00:00"),
                         "2026-10-20T07:19:25.747201+00:00")

    def test_a_quoted_timestamp_is_unchanged(self):
        self.assertEqual(approved_at("'2026-10-20T07:19:25.747201+00:00'"),
                         "2026-10-20T07:19:25.747201+00:00")

    def test_a_z_suffix_reads_back_as_the_same_instant_with_a_numeric_offset(self):
        self.assertEqual(approved_at("2026-10-20T07:19:25Z"), "2026-10-20T07:19:25+00:00")

    def test_a_bare_date_reads_back_as_its_iso_date(self):
        self.assertEqual(approved_at("2026-10-20"), "2026-10-20")

    def test_the_t_separator_is_kept_never_a_space(self):
        self.assertNotIn(" ", approved_at("2026-10-20T07:19:25Z"))


class TestOtherNonStringsKeepStr(unittest.TestCase):
    def test_an_unquoted_number_is_its_str(self):
        data = gates._parse_yaml_text("x-gatedloop-approved-sha: 1234567\n")
        self.assertEqual(gates._approval_meta(data)[2], "1234567")

    def test_a_missing_value_stays_none(self):
        self.assertEqual(gates._approval_meta({}), (None, None, None))
