"""A defence is recorded and cannot change the tests (change
`checkable-disputes`, design D1, D3, D6; the test-discipline delta's "A
defence is recorded and cannot change the tests").

The author's answer to a defect used to exist only in its report to the
dispatcher: the ledger held one side of the dispute. `gates tests handoff
<change> --task N.M --defend <why> --cite <evidence>` makes the re-handoff of
unchanged tests carry its reason. The regressions: a defence that is not
recorded, or recorded apart from its handoff; a defence that quietly changes
the held tests (a revision is a different act, handed off without `--defend`);
a defence with no defect to answer, or answering the same defect twice; a
defence with no task, no evidence, or on a dry run (which records nothing); a
`--cite` with nothing to defend; evidence that does not resolve, or a held copy
that cannot be cited; a placed task that cannot be defended from its restored
held copy; any refusal that writes anything; and the refusals reported in an
order other than the one the design fixes.

Real git in a throwaway repository driving the shim as the loop does, and the
ledger read back (`_dispute_fixture.DisputeRepo`).

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

import importlib.machinery
import importlib.util
import unittest

from _dispute_fixture import (
    CHANGE, GATES_SHIM, HOLDING, ORDERS, ORDERS_REL, OTHER_REL, SCENARIO_ORDERS, DisputeRepo, out,
)

_loader = importlib.machinery.SourceFileLoader("gates_shim_defence", str(GATES_SHIM))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
gates = importlib.util.module_from_spec(_spec)
_loader.exec_module(gates)

PLACED = f"{ORDERS_REL}:12"
WHY = "the spec requires 409"
HELD_COPY = f"{HOLDING}/1.1/{ORDERS_REL}.authored"


class DefenceCase(unittest.TestCase):
    def setUp(self):
        self.repo = DisputeRepo()
        self.addCleanup(self.repo.cleanup)

    def disputed(self, kind="assertion"):
        """Task 1.1 placed, run red, and sent back with a cited defect; its
        held copy restored byte-identical to the placed file, as the author
        does before defending (design D1)."""
        self.repo.place("1.1")
        self.repo.run_unit("1.1", passing=False)
        self.assertEqual(self.repo.defect("1.1", kind, "asserts the wrong status", PLACED).returncode, 0)
        self.repo.restore_held("1.1", ORDERS_REL)

    def assert_refused_writing_nothing(self, result, rows_before):
        self.assertEqual(result.returncode, 1, out(result))
        self.assertEqual(len(self.repo.rows()), rows_before, "a refused defence wrote a row")
        self.assertEqual(self.repo.defences(), [])


class DefenceRecordedTest(DefenceCase):
    def test_a_defence_is_recorded_with_its_reason_and_citations(self):
        self.disputed()

        r = self.repo.defend("1.1", WHY, SCENARIO_ORDERS, PLACED)

        self.assertEqual(r.returncode, 0, out(r))
        (row,) = self.repo.defences("1.1")
        self.assertEqual((row["gate"], row["task"], row["detail"], row["cites"]),
                         ("test-defence", "1.1", WHY, [SCENARIO_ORDERS, PLACED]))

    def test_the_defence_row_follows_the_handoff_row_of_the_same_call(self):
        self.disputed()

        self.assertEqual(self.repo.defend("1.1", WHY, PLACED).returncode, 0)

        *_, handoff, defence = self.repo.rows()
        self.assertEqual((handoff["gate"], handoff["task"]), ("tests-handoff", "1.1"))
        self.assertEqual(defence["gate"], "test-defence")

    def test_the_handoff_of_a_defence_leaves_the_held_tests_as_they_were(self):
        self.disputed()
        before = self.repo.of("tests-handoff")[-1]["tests"]["1.1"]

        self.assertEqual(self.repo.defend("1.1", WHY, PLACED).returncode, 0)

        self.assertEqual(self.repo.of("tests-handoff")[-1]["tests"]["1.1"], before)

    def test_a_placed_task_is_defended_from_its_restored_held_copy(self):
        self.disputed()
        placed = (self.repo.root / ORDERS_REL).read_text()
        self.assertEqual((self.repo.root / HELD_COPY).read_text(), placed)

        r = self.repo.defend("1.1", WHY, SCENARIO_ORDERS)

        self.assertEqual(r.returncode, 0, out(r))
        self.assertEqual(len(self.repo.defences("1.1")), 1)

    def test_a_defence_may_cite_the_held_copy(self):
        self.disputed()

        r = self.repo.defend("1.1", WHY, f"{HELD_COPY}:12")

        self.assertEqual(r.returncode, 0, out(r))
        (row,) = self.repo.defences("1.1")
        self.assertEqual(row["cites"], [f"{HELD_COPY}:12"])

    def test_a_defence_answers_each_new_defect_in_turn(self):
        self.disputed()
        self.assertEqual(self.repo.defend("1.1", WHY, PLACED).returncode, 0)
        self.assertEqual(self.repo.defect("1.1", "assertion", "still wrong", PLACED).returncode, 0)

        r = self.repo.defend("1.1", "the scenario stands", SCENARIO_ORDERS)

        self.assertEqual(r.returncode, 0, out(r))
        self.assertEqual([d["detail"] for d in self.repo.defences("1.1")],
                         [WHY, "the scenario stands"])

    def test_a_defence_is_not_a_gate_run(self):
        self.assertIn("test-defence", gates.NON_GATE_EVENTS)


class DefenceRefusedTest(DefenceCase):
    def test_a_defence_that_edits_the_tests_is_refused_as_a_revision(self):
        self.disputed()
        self.repo.hold("1.1", ORDERS_REL, ORDERS + "\ndef test_orders_extra():\n    assert orders(9) == 9\n")
        before = len(self.repo.rows())

        r = self.repo.defend("1.1", WHY, PLACED)

        self.assert_refused_writing_nothing(r, before)
        self.assertIn("revision", r.stderr)

    def test_a_defence_with_nothing_to_answer_is_refused(self):
        before = len(self.repo.rows())

        r = self.repo.defend("1.2", WHY, "src/orders.py")

        self.assert_refused_writing_nothing(r, before)

    def test_a_defect_already_answered_cannot_be_answered_again(self):
        self.disputed()
        self.assertEqual(self.repo.defend("1.1", WHY, PLACED).returncode, 0)
        before = len(self.repo.rows())

        r = self.repo.defend("1.1", "once more", PLACED)

        self.assertEqual(r.returncode, 1, out(r))
        self.assertEqual(len(self.repo.rows()), before)
        self.assertEqual(len(self.repo.defences("1.1")), 1)

    def test_a_defect_on_another_task_is_not_this_tasks_to_answer(self):
        self.disputed()
        before = len(self.repo.rows())

        r = self.repo.defend("1.2", WHY, PLACED)

        self.assert_refused_writing_nothing(r, before)

    def test_a_citation_that_does_not_resolve_is_refused_naming_it(self):
        self.disputed()
        before = len(self.repo.rows())

        r = self.repo.defend("1.1", WHY, PLACED, "src/missing.py", "spec:orders#No such scenario")

        self.assert_refused_writing_nothing(r, before)
        self.assertIn("src/missing.py", r.stderr)
        self.assertIn("spec:orders#No such scenario", r.stderr)

    def test_a_defence_under_an_earlier_handoff_is_checked_the_same_way(self):
        self.repo.age_handoffs()
        self.repo.place("1.1")
        self.repo.run_unit("1.1", passing=False)
        self.assertEqual(self.repo.defect("1.1", "assertion", "wrong").returncode, 0)
        self.repo.hold("1.1", ORDERS_REL, ORDERS + "\ndef test_orders_extra():\n    assert orders(9) == 9\n")
        before = len(self.repo.rows())

        r = self.repo.defend("1.1", WHY, "src/orders.py")

        self.assert_refused_writing_nothing(r, before)
        self.assertIn("revision", r.stderr)


class FlagRefusalsTest(DefenceCase):
    def test_a_defence_without_a_task_is_refused(self):
        self.disputed()
        before = len(self.repo.rows())

        r = self.repo.handoff("--defend", WHY, "--cite", PLACED)

        self.assert_refused_writing_nothing(r, before)
        self.assertIn("--task", r.stderr)

    def test_a_defence_without_a_citation_is_refused(self):
        self.disputed()
        before = len(self.repo.rows())

        r = self.repo.defend("1.1", WHY)

        self.assert_refused_writing_nothing(r, before)
        self.assertIn("--cite", r.stderr)

    def test_a_dry_run_cannot_defend(self):
        self.disputed()
        before = len(self.repo.rows())

        r = self.repo.handoff("--task", "1.1", "--defend", WHY, "--cite", PLACED, "--dry-run")

        self.assert_refused_writing_nothing(r, before)
        self.assertIn("dry run", r.stderr.lower())

    def test_a_citation_without_a_defence_is_refused(self):
        self.disputed()
        before = len(self.repo.rows())

        for extra in (("--task", "1.1", "--cite", PLACED), ("--cite", PLACED)):
            with self.subTest(args=extra):
                r = self.repo.handoff(*extra)

                self.assert_refused_writing_nothing(r, before)
                self.assertIn("--defend", r.stderr)

    def test_the_flag_refusals_come_before_anything_is_read_or_resolved(self):
        self.disputed()
        self.repo.hold("1.1", ORDERS_REL, ORDERS + "\n# edited\n")
        before = len(self.repo.rows())

        r = self.repo.handoff("--defend", WHY, "--cite", "src/missing.py")

        self.assert_refused_writing_nothing(r, before)
        self.assertIn("--task", r.stderr)
        self.assertNotIn("src/missing.py", r.stderr)
        self.assertNotIn("revision", r.stderr)


class CheckOrderTest(DefenceCase):
    """Design D6: blobs, then an unanswered defect, then the citations."""

    def test_changed_tests_are_reported_before_a_missing_defect(self):
        self.repo.hold("1.2", OTHER_REL, "def test_other():\n    assert other() == 2\n")

        r = self.repo.defend("1.2", WHY, "src/orders.py")

        self.assertEqual(r.returncode, 1, out(r))
        self.assertIn("revision", r.stderr)

    def test_a_missing_defect_is_reported_before_an_unresolved_citation(self):
        r = self.repo.defend("1.2", WHY, "src/missing.py")

        self.assertEqual(r.returncode, 1, out(r))
        self.assertNotIn("src/missing.py", r.stderr)
        self.assertNotIn("revision", r.stderr)


if __name__ == "__main__":
    unittest.main()
