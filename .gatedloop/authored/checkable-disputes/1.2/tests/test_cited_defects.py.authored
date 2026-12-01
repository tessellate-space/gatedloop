"""A defect cites evidence the shim can resolve (change `checkable-disputes`,
design D1, D2, D5, D6; the test-discipline delta's "A behaviour or setup
defect cites evidence the shim can resolve", "A change handed off earlier
keeps its rules" and "Citations given under an earlier handoff are still
checked").

`gates tests defect --kind setup|assertion` was a claim with nothing behind it:
the implementer could send a task's tests back with a sentence and no pointer
to the failing assertion or the spec scenario it contradicts. The regressions:
a defect accepted with no `--cite`; a citation that points at nothing accepted
and stored; the citations not stored on the row; a `green` defect given a
citation (its evidence is the recorded run); the dispute stamp missing from a
handoff row, or present on rows that are not handoffs; the new checks reaching
a task whose governing handoff predates them, or not reaching one handed off
again after; citations under an older handoff skipped instead of resolved; and
the refusals reported in an order other than the one the design fixes.

Real git in a throwaway repository driving the shim as the loop does, and the
ledger read back (`_dispute_fixture.DisputeRepo`).

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

import importlib.machinery
import importlib.util
import unittest

from _dispute_fixture import (
    CHANGE, GATES_SHIM, ORDERS_REL, OTHER_REL, SCENARIO_CARDS, DisputeRepo, out,
)

_loader = importlib.machinery.SourceFileLoader("gates_shim_cited_defects", str(GATES_SHIM))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
gates = importlib.util.module_from_spec(_spec)
_loader.exec_module(gates)

PLACED = f"{ORDERS_REL}:12"
GREEN = "its placed tests passed before any implementation"


class DisputeCase(unittest.TestCase):
    def setUp(self):
        self.repo = DisputeRepo()
        self.addCleanup(self.repo.cleanup)

    def assert_refused_writing_nothing(self, result, rows_before):
        self.assertEqual(result.returncode, 1, out(result))
        self.assertEqual(len(self.repo.rows()), rows_before, "a refused defect wrote a row")


class LedgerFieldsTest(DisputeCase):
    def test_disputes_and_cites_are_appended_after_v_in_that_order(self):
        self.assertEqual(list(gates.LEDGER_ROW_FIELDS)[-3:], ["v", "disputes", "cites"])

    def test_a_handoff_row_is_stamped_and_no_other_row_is(self):
        self.repo.place("1.1")
        self.repo.run_unit("1.1", passing=False)
        self.assertEqual(self.repo.defect("1.1", "assertion", "wrong", PLACED).returncode, 0)

        (handoff,) = self.repo.of("tests-handoff")
        self.assertEqual(handoff["disputes"], "cited")
        for row in self.repo.rows():
            if row["gate"] != "tests-handoff":
                self.assertIsNone(row["disputes"], row["gate"])

    def test_a_task_handoff_row_is_stamped_too(self):
        self.repo.must("tests", "handoff", CHANGE, "--task", "1.2")

        rows = self.repo.of("tests-handoff")
        self.assertEqual([r["disputes"] for r in rows], ["cited", "cited"])


class CitationRequiredTest(DisputeCase):
    def setUp(self):
        super().setUp()
        self.repo.place("1.1")
        self.repo.run_unit("1.1", passing=False)

    def test_no_citation_is_refused_with_the_accepted_forms(self):
        before = len(self.repo.rows())

        for kind in ("assertion", "setup"):
            with self.subTest(kind=kind):
                r = self.repo.defect("1.1", kind, "wrong status code")

                self.assert_refused_writing_nothing(r, before)
                self.assertIn("--cite", r.stderr)
                self.assertIn("spec:", r.stderr)

    def test_an_unresolved_citation_is_refused_naming_it(self):
        before = len(self.repo.rows())

        r = self.repo.defect("1.1", "assertion", "wrong", "src/api.py:900")

        self.assert_refused_writing_nothing(r, before)
        self.assertIn("src/api.py:900", r.stderr)

    def test_every_unresolved_citation_is_named(self):
        before = len(self.repo.rows())
        bad = ["src/missing.py", f"{ORDERS_REL}:15", "spec:orders#No such scenario"]

        r = self.repo.defect("1.1", "setup", "wrong", bad[0], PLACED, bad[1], bad[2])

        self.assert_refused_writing_nothing(r, before)
        for cite in bad:
            self.assertIn(cite, r.stderr)

    def test_a_spec_scenario_resolves_and_is_stored(self):
        r = self.repo.defect("1.1", "assertion", "contradicts the spec", SCENARIO_CARDS)

        self.assertEqual(r.returncode, 0, out(r))
        (row,) = self.repo.defects("1.1")
        self.assertEqual(row["cites"], [SCENARIO_CARDS])

    def test_a_placed_test_is_citable_and_stored(self):
        r = self.repo.defect("1.1", "assertion", "asserts the wrong value", PLACED)

        self.assertEqual(r.returncode, 0, out(r))
        (row,) = self.repo.defects("1.1")
        self.assertEqual((row["kind"], row["detail"], row["cites"]),
                         ("assertion", "asserts the wrong value", [PLACED]))

    def test_every_citation_given_is_stored_in_the_order_given(self):
        cites = [SCENARIO_CARDS, PLACED, "src/orders.py"]

        r = self.repo.defect("1.1", "setup", "fixture path", *cites)

        self.assertEqual(r.returncode, 0, out(r))
        (row,) = self.repo.defects("1.1")
        self.assertEqual(row["cites"], cites)

    def test_a_line_range_resolves_within_the_file(self):
        r = self.repo.defect("1.1", "assertion", "wrong", f"{ORDERS_REL}:10-14")

        self.assertEqual(r.returncode, 0, out(r))

    def test_ranges_outside_the_file_or_backwards_are_refused(self):
        before = len(self.repo.rows())

        for bad in (f"{ORDERS_REL}:10-15", f"{ORDERS_REL}:15-20", f"{ORDERS_REL}:14-10"):
            with self.subTest(cite=bad):
                r = self.repo.defect("1.1", "assertion", "wrong", bad)

                self.assert_refused_writing_nothing(r, before)
                self.assertIn(bad, r.stderr)

    def test_a_defect_row_carries_no_dispute_stamp(self):
        self.repo.defect("1.1", "assertion", "wrong", PLACED)

        (row,) = self.repo.defects("1.1")
        self.assertIsNone(row["disputes"])


class GreenTakesNoCitationTest(DisputeCase):
    def test_a_green_defect_with_a_cite_is_refused_saying_its_evidence_is_the_run(self):
        self.repo.place("1.1")
        self.repo.run_unit("1.1", passing=True)
        before = len(self.repo.rows())

        r = self.repo.defect("1.1", "green", GREEN, PLACED)

        self.assert_refused_writing_nothing(r, before)
        self.assertIn("--cite", r.stderr)
        self.assertIn("run", r.stderr.lower())

    def test_a_green_defect_without_one_is_recorded_with_no_cites(self):
        self.repo.place("1.1")
        self.repo.run_unit("1.1", passing=True)

        r = self.repo.defect("1.1", "green", GREEN)

        self.assertEqual(r.returncode, 0, out(r))
        (row,) = self.repo.defects("1.1")
        self.assertEqual((row["kind"], row["cites"]), ("green", None))


class CheckOrderTest(DisputeCase):
    """Design D6: the first check that fails is the only one reported."""

    def test_a_bad_kind_is_reported_before_a_missing_detail_or_citation(self):
        r = self.repo.gates("tests", "defect", "1.1", "--kind", "flaky", "--detail", "  ")

        self.assertNotEqual(r.returncode, 0, out(r))
        self.assertIn("--kind", r.stderr)
        self.assertNotIn("spec:", r.stderr)  # only the citation refusal lists the forms

    def test_a_missing_detail_is_reported_before_a_missing_citation(self):
        r = self.repo.gates("tests", "defect", "1.1", "--kind", "assertion", "--detail", "  ")

        self.assertEqual(r.returncode, 1, out(r))
        self.assertNotIn("--cite", r.stderr)

    def test_the_cap_is_reported_before_a_missing_or_bad_citation(self):
        self.repo.place("1.1")
        self.repo.run_unit("1.1", passing=False)
        for n in (1, 2):
            self.assertEqual(self.repo.defect("1.1", "assertion", f"position {n}", PLACED).returncode, 0)
        before = len(self.repo.rows())

        for cites in ((), ("src/missing.py",)):
            with self.subTest(cites=cites):
                r = self.repo.defect("1.1", "assertion", "position 3", *cites)

                self.assert_refused_writing_nothing(r, before)
                self.assertIn("oracle-conflict", r.stderr)


class EarlierHandoffTest(DisputeCase):
    """A task governed by a handoff recorded before the checks keeps the old
    rules; its citations, where given, are still resolved."""

    def setUp(self):
        super().setUp()
        self.repo.age_handoffs()

    def test_a_defect_with_no_citation_is_recorded_as_before(self):
        self.repo.place("1.1")
        self.repo.run_unit("1.1", passing=False)

        r = self.repo.defect("1.1", "assertion", "wrong status code")

        self.assertEqual(r.returncode, 0, out(r))
        (row,) = self.repo.defects("1.1")
        self.assertEqual((row["detail"], row["cites"]), ("wrong status code", None))

    def test_citations_are_still_resolved_and_stored(self):
        self.repo.place("1.1")
        before = len(self.repo.rows())

        bad = self.repo.defect("1.1", "assertion", "wrong", "src/missing.py")
        self.assert_refused_writing_nothing(bad, before)
        good = self.repo.defect("1.1", "assertion", "wrong", PLACED)

        self.assertIn("src/missing.py", bad.stderr)
        self.assertEqual(good.returncode, 0, out(good))
        (row,) = self.repo.defects("1.1")
        self.assertEqual(row["cites"], [PLACED])

    def test_a_green_defect_with_a_cite_is_refused_under_an_earlier_handoff_too(self):
        before = len(self.repo.rows())

        r = self.repo.defect("1.2", "green", GREEN, f"{OTHER_REL}:1")

        self.assert_refused_writing_nothing(r, before)
        self.assertIn("--cite", r.stderr)

    def test_a_task_handed_off_again_after_the_upgrade_takes_the_new_rules(self):
        self.repo.must("tests", "handoff", CHANGE, "--task", "1.2")
        before = len(self.repo.rows())

        refused = self.repo.defect("1.2", "assertion", "wrong")

        self.assert_refused_writing_nothing(refused, before)
        self.assertIn("--cite", refused.stderr)

    def test_a_task_handoff_leaves_the_other_tasks_under_the_old_rules(self):
        self.repo.must("tests", "handoff", CHANGE, "--task", "1.2")

        older = self.repo.defect("1.1", "assertion", "wrong")

        self.assertEqual(older.returncode, 0, out(older))

    def test_a_full_handoff_after_the_upgrade_governs_every_task(self):
        self.repo.must("tests", "handoff", CHANGE)
        before = len(self.repo.rows())

        r = self.repo.defect("1.2", "assertion", "wrong")

        self.assert_refused_writing_nothing(r, before)


if __name__ == "__main__":
    unittest.main()
