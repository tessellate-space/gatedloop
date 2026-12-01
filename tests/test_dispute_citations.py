"""The citation resolver `unresolved_citations(root, change, citations)`
(change `checkable-disputes`, design D1, D6; the test-discipline delta's
"A behaviour or setup defect cites evidence the shim can resolve").

A dispute over a placed test is only as good as the evidence it points at.
The resolver answers one question for each citation -- does what it points at
exist? -- and returns those that do not, in input order. The regressions: a
line or range past the end of a file accepted (the claim cites nothing); a
range written backwards, or one starting after the file ends, accepted; a path
that escapes the worktree, or is absolute, accepted; a directory accepted as a
file; line `0` or a non-numeric suffix read as the bare path; a held copy
resolved by its bare real path (it is citable only by its own path under the
holding area); and a spec scenario matched on exact case or spacing, or found
in another change's deltas.

Pure function over a directory tree: a temporary directory stands in for the
worktree, so no git and no subprocess is needed.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

import importlib.machinery
import importlib.util
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"

_loader = importlib.machinery.SourceFileLoader("gates_shim_dispute_citations", str(GATES_SHIM))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
gates = importlib.util.module_from_spec(_spec)
_loader.exec_module(gates)

CHANGE = "demo-change"
HELD = f".gatedloop/authored/{CHANGE}/2.1/tests/test_held.py.authored"

CHECKOUT_SPEC = (
    "## ADDED Requirements\n\n### Requirement: Cards\n\nThe system SHALL check cards.\n\n"
    "#### Scenario: Expired card is declined\n\n- **WHEN** a card is expired\n"
    "- **THEN** it is declined\n"
)
ORDERS_SPEC = (
    "### Requirement: Orders\n\nThe system SHALL reject duplicates.\n\n"
    "#### Scenario: Duplicate order is rejected\n\n- **WHEN** an order repeats\n"
    "- **THEN** it is rejected\n"
)
OTHER_CHANGE_SPEC = (
    "## ADDED Requirements\n\n### Requirement: Refunds\n\nThe system SHALL refund.\n\n"
    "#### Scenario: Refund after cancellation\n\n- **WHEN** x\n- **THEN** y\n"
)


def _write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _lines(n):
    return "".join(f"line {i}\n" for i in range(1, n + 1))


class ResolverTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.root = base / "work"
        self.root.mkdir()
        self.outside = base / "secret.txt"
        self.outside.write_text("outside the worktree\n")
        _write(self.root, "src/api.py", _lines(3))
        _write(self.root, "tests/test_orders.py", _lines(20))
        (self.root / "src" / "pkg").mkdir()
        _write(self.root, HELD, _lines(15))
        _write(self.root, f"openspec/changes/{CHANGE}/specs/checkout/spec.md", CHECKOUT_SPEC)
        _write(self.root, "openspec/specs/orders/spec.md", ORDERS_SPEC)
        _write(self.root, "openspec/changes/other-change/specs/refunds/spec.md", OTHER_CHANGE_SPEC)

    def tearDown(self):
        self._tmp.cleanup()

    def unresolved(self, *citations):
        return gates.unresolved_citations(self.root, CHANGE, list(citations))

    def test_every_form_resolves(self):
        cites = [
            "src/api.py",
            "src/api.py:1",
            "src/api.py:3",
            "src/api.py:2-3",
            "tests/test_orders.py:10-14",
            "spec:checkout#Expired card is declined",
            "spec:orders#Duplicate order is rejected",
        ]
        self.assertEqual(self.unresolved(*cites), [])

    def test_no_citations_leave_nothing_unresolved(self):
        self.assertEqual(self.unresolved(), [])

    def test_a_line_past_the_end_of_the_file_does_not_resolve(self):
        self.assertEqual(self.unresolved("src/api.py:4", "src/api.py:900"),
                         ["src/api.py:4", "src/api.py:900"])

    def test_a_range_ending_past_the_last_line_does_not_resolve(self):
        self.assertEqual(self.unresolved("src/api.py:2-4"), ["src/api.py:2-4"])

    def test_a_range_starting_after_the_last_line_does_not_resolve(self):
        self.assertEqual(self.unresolved("src/api.py:5-9"), ["src/api.py:5-9"])

    def test_a_range_whose_start_is_after_its_end_does_not_resolve(self):
        # Both ends are inside the 20-line file: only the order is wrong.
        self.assertEqual(self.unresolved("tests/test_orders.py:14-10"),
                         ["tests/test_orders.py:14-10"])

    def test_line_zero_does_not_resolve(self):
        self.assertEqual(self.unresolved("src/api.py:0", "src/api.py:0-2"),
                         ["src/api.py:0", "src/api.py:0-2"])

    def test_a_non_numeric_suffix_does_not_resolve(self):
        self.assertEqual(self.unresolved("src/api.py:abc", "src/api.py:2-x"),
                         ["src/api.py:abc", "src/api.py:2-x"])

    def test_an_absolute_path_does_not_resolve(self):
        absolute = str(self.root / "src" / "api.py")
        self.assertEqual(self.unresolved(absolute, f"{absolute}:1"), [absolute, f"{absolute}:1"])

    def test_a_path_escaping_the_root_does_not_resolve(self):
        self.assertTrue(self.outside.is_file())
        self.assertEqual(self.unresolved("../secret.txt", "src/../../secret.txt"),
                         ["../secret.txt", "src/../../secret.txt"])

    def test_a_directory_does_not_resolve(self):
        self.assertEqual(self.unresolved("src/pkg", "src"), ["src/pkg", "src"])

    def test_a_missing_file_does_not_resolve(self):
        self.assertEqual(self.unresolved("src/missing.py", "src/missing.py:1"),
                         ["src/missing.py", "src/missing.py:1"])

    def test_a_held_copy_resolves_by_its_full_path_only(self):
        self.assertEqual(self.unresolved(HELD, f"{HELD}:12", f"{HELD}:10-15"), [])
        self.assertEqual(self.unresolved(f"{HELD}:16"), [f"{HELD}:16"])
        # The real path of a task that is not placed yet exists nowhere but
        # in the holding area, and the resolver does not search there.
        self.assertEqual(self.unresolved("tests/test_held.py", "tests/test_held.py:1"),
                         ["tests/test_held.py", "tests/test_held.py:1"])

    def test_a_placed_test_resolves_at_its_real_path(self):
        self.assertEqual(self.unresolved("tests/test_orders.py:12"), [])
        self.assertEqual(self.unresolved("tests/test_orders.py:21"), ["tests/test_orders.py:21"])

    def test_a_scenario_matches_case_and_spacing_loosely(self):
        self.assertEqual(self.unresolved(
            "spec:checkout#expired CARD is declined",
            "spec:checkout#  Expired   card  is   declined  ",
            "spec:orders#DUPLICATE ORDER IS REJECTED",
        ), [])

    def test_a_missing_scenario_does_not_resolve(self):
        self.assertEqual(self.unresolved(
            "spec:checkout#Card is refunded",
            "spec:nonesuch#Expired card is declined",
        ), ["spec:checkout#Card is refunded", "spec:nonesuch#Expired card is declined"])

    def test_a_scenario_is_found_under_its_own_capability_only(self):
        self.assertEqual(self.unresolved("spec:orders#Expired card is declined"),
                         ["spec:orders#Expired card is declined"])

    def test_another_changes_delta_specs_are_not_searched(self):
        self.assertEqual(self.unresolved("spec:refunds#Refund after cancellation"),
                         ["spec:refunds#Refund after cancellation"])

    def test_the_unresolved_come_back_in_input_order(self):
        cites = ["src/gone.py", "src/api.py:1", "spec:orders#No such scenario",
                 "src/api.py:99", "tests/test_orders.py:20"]
        self.assertEqual(self.unresolved(*cites),
                         ["src/gone.py", "spec:orders#No such scenario", "src/api.py:99"])


if __name__ == "__main__":
    unittest.main()
