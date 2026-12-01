"""A `green` defect is backed by a recorded passing run (change
`checkable-disputes`, design D2, D5, D6; the test-discipline delta's "A green
defect is backed by a recorded passing run").

A `green` defect says the task's placed tests passed before anything was
implemented. It was the one defect an agent could record on its say-so, though
the run it claims is in the ledger. The regressions: a `green` defect recorded
when the only run of the task's oracle gate since placement failed; recorded
before the task was placed; satisfied by a passing run from before the latest
placement; satisfied by a passing run of some other gate or some other task;
the refusal not naming the gate; and the check applied under a handoff that
predates it, which would break a change already in flight.

Real git in a throwaway repository driving the shim as the loop does, and the
ledger read back (`_dispute_fixture.DisputeRepo`).

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

import unittest

from _dispute_fixture import CHANGE, ORDERS, ORDERS_REL, DisputeRepo, git, out

GREEN = "its placed tests passed before any implementation"


class GreenEvidenceCase(unittest.TestCase):
    def setUp(self):
        self.repo = DisputeRepo()
        self.addCleanup(self.repo.cleanup)

    def assert_refused_naming_the_gate(self, result, rows_before):
        self.assertEqual(result.returncode, 1, out(result))
        self.assertIn("unit", result.stderr)
        self.assertEqual(len(self.repo.defects()), 0)
        self.assertEqual(len(self.repo.rows()), rows_before, "a refused defect wrote a row")

    def green(self, task="1.1"):
        return self.repo.defect(task, "green", GREEN)


class PassingRunRequiredTest(GreenEvidenceCase):
    def test_green_with_only_a_failing_run_since_placement_is_refused(self):
        self.repo.place("1.1")
        self.repo.run_unit("1.1", passing=False)
        before = len(self.repo.rows())

        r = self.green()

        self.assert_refused_naming_the_gate(r, before)
        self.assertIn("pass", r.stderr.lower())

    def test_green_with_a_passing_run_after_placement_is_recorded(self):
        self.repo.place("1.1")
        self.repo.run_unit("1.1", passing=True)

        r = self.green()

        self.assertEqual(r.returncode, 0, out(r))
        (row,) = self.repo.defects("1.1")
        self.assertEqual((row["task"], row["kind"], row["detail"]), ("1.1", "green", GREEN))

    def test_a_passing_run_followed_by_a_failing_one_still_counts(self):
        self.repo.place("1.1")
        self.repo.run_unit("1.1", passing=True)
        self.repo.run_unit("1.1", passing=False, attempt=2)

        r = self.green()

        self.assertEqual(r.returncode, 0, out(r))

    def test_green_before_placement_is_refused(self):
        before = len(self.repo.rows())

        r = self.green()

        self.assert_refused_naming_the_gate(r, before)

    def test_a_passing_run_before_the_latest_placement_does_not_count(self):
        self.repo.place("1.1")
        self.repo.run_unit("1.1", passing=True)
        # The task is sent back, handed off again with a revised test, placed again.
        self.assertEqual(self.repo.defect("1.1", "assertion", "revise", f"{ORDERS_REL}:1").returncode, 0)
        git(self.repo.root, "add", "-A")
        git(self.repo.root, "commit", "-q", "-m", "first placement and its defect")
        self.repo.hold("1.1", ORDERS_REL, ORDERS + "\ndef test_orders_extra():\n    assert orders(9) == 9\n")
        self.repo.must("tests", "handoff", CHANGE, "--task", "1.1")
        git(self.repo.root, "add", "-A")
        git(self.repo.root, "commit", "-q", "-m", "re-hand off 1.1")
        self.repo.place("1.1")
        before = len(self.repo.rows())

        refused = self.green()
        self.assertEqual(refused.returncode, 1, out(refused))
        self.assertIn("unit", refused.stderr)
        self.assertEqual(len(self.repo.rows()), before, "a refused defect wrote a row")
        self.repo.run_unit("1.1", passing=True, attempt=2)
        recorded = self.green()

        self.assertEqual(recorded.returncode, 0, out(recorded))

    def test_a_passing_run_of_another_task_does_not_count(self):
        self.repo.place("1.1")
        self.repo.place("1.2")
        self.repo.run_unit("1.2", passing=True)
        before = len(self.repo.rows())

        r = self.green("1.1")

        self.assert_refused_naming_the_gate(r, before)

    def test_a_passing_run_of_another_gate_does_not_count(self):
        self.repo.place("1.1")
        self.repo.gates("run", "ci", "--task", "1.1")
        before = len(self.repo.rows())

        r = self.green()

        self.assert_refused_naming_the_gate(r, before)


class InFlightGreenTest(GreenEvidenceCase):
    """The handoff that governs the task predates the check, so a `green`
    defect is recorded as before."""

    def setUp(self):
        super().setUp()
        self.repo.age_handoffs()

    def test_green_with_no_placement_is_recorded_as_before(self):
        r = self.green("1.2")

        self.assertEqual(r.returncode, 0, out(r))
        (row,) = self.repo.defects("1.2")
        self.assertEqual(row["kind"], "green")

    def test_green_with_only_a_failing_run_is_recorded_as_before(self):
        self.repo.place("1.1")
        self.repo.run_unit("1.1", passing=False)

        r = self.green()

        self.assertEqual(r.returncode, 0, out(r))

    def test_a_task_handed_off_again_after_the_upgrade_needs_the_run(self):
        self.repo.must("tests", "handoff", CHANGE, "--task", "1.2")
        before = len(self.repo.rows())

        r = self.green("1.2")

        self.assertEqual(r.returncode, 1, out(r))
        self.assertEqual(len(self.repo.rows()), before)


if __name__ == "__main__":
    unittest.main()
