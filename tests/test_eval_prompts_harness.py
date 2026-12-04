"""scripts/eval-prompts: harness runs (eval-reliability D2). A run whose `harness-*` grader
failed, or whose `error` is set, is counted neither passed nor failed; a case whose verdict
hangs on such runs is `HARNESS`, and the wrapper exits 3 when no case failed.

Every run goes through the shared fake in tests/_eval_fixture.py; no model is reached.
"""
import re
import unittest

from _eval_fixture import HARNESS_GRADER, EvalWrapperCase, case, run


def harness_run():
    return run(False, harness_broke=True)


def timeout_run():
    return run(False, error="timeout")


class HarnessVerdictTest(EvalWrapperCase):
    def test_a_case_decided_by_harness_runs_is_reported_apart_and_exits_three(self):
        # fails if a case that would pass or fail on its broken runs is counted either way,
        # or the run exits 0/1 instead of 3
        runs = [run(True), harness_run(), harness_run()]
        proc = self.run_wrapper(cases=[case("flaky", runs=runs)], fake_exit=1)
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        self.assertIn("  HARNESS flaky: 1/3 runs passed, 2 broke the environment "
                      "(harness-git-works)", self.lines(proc))
        self.assertRegex(self.summary_lines(proc)[0], r"1 cases?, 0 passed, 1 harness, ")

    def test_a_case_passed_without_its_harness_runs_keeps_its_verdict(self):
        # fails if one broken run makes a 2-of-3 case HARNESS, or goes unreported
        runs = [run(True), run(True), harness_run()]
        proc = self.run_wrapper(cases=[case("steady", runs=runs)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("  steady passed only 2/3 runs; 1 broke the environment",
                      self.lines(proc))

    def test_a_case_failed_without_its_harness_runs_keeps_its_verdict(self):
        # fails if a case whose failed runs already put the mark out of reach is reported
        # HARNESS (exit 3) instead of failed
        runs = [run(False), run(False), harness_run()]
        proc = self.run_wrapper(cases=[case("broken", runs=runs)])
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("  FAILED broken: 0/3 runs passed; 1 broke the environment",
                      self.lines(proc))

    def test_a_run_with_an_error_is_a_harness_run_named_by_its_error(self):
        # fails if a timed-out run counts as a failed run, or the cause is not its error
        runs = [run(True), timeout_run(), timeout_run()]
        proc = self.run_wrapper(cases=[case("slow", runs=runs)])
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        self.assertIn("  HARNESS slow: 1/3 runs passed, 2 broke the environment (timeout)",
                      self.lines(proc))

    def test_a_failed_grader_not_named_harness_is_an_ordinary_failure(self):
        # fails if any failed grader (or one merely containing "harness") makes a harness run
        def other_broke():
            return run(False, graders=[{"name": "git-harness-works", "passed": False},
                                       {"name": HARNESS_GRADER, "passed": True}])
        runs = [run(True), other_broke(), other_broke()]
        proc = self.run_wrapper(cases=[case("wrong", runs=runs)])
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("  FAILED wrong: 1/3 runs passed", self.lines(proc))
        self.assertNotIn("broke the environment", proc.stdout)

    def test_harness_beside_failed_exits_one_with_harness_listed_first(self):
        # fails if a HARNESS case masks a failed one (exit 3), or the groups print in
        # run.json order instead of D1's
        broken = case("broken", 0)
        flaky = case("flaky", runs=[run(True), harness_run(), harness_run()])
        proc = self.run_wrapper(cases=[broken, flaky])
        lines = self.lines(proc)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        harness_line = next(i for i, l in enumerate(lines) if l.startswith("  HARNESS flaky:"))
        failed_line = next(i for i, l in enumerate(lines) if l.startswith("  FAILED broken:"))
        self.assertLess(harness_line, failed_line)

    def test_a_passed_run_whose_harness_grader_failed_is_not_counted_ok(self):
        # fails if `passed: true` wins over a failed harness grader, so the case reads 3/3
        runs = [run(True), run(True), run(True, harness_broke=True)]
        proc = self.run_wrapper(cases=[case("lucky", runs=runs)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("  lucky passed only 2/3 runs; 1 broke the environment",
                      self.lines(proc))

    def test_the_summary_counts_zero_harness_cases(self):
        # fails if the harness count is left out of the summary when it is 0
        proc = self.run_wrapper(cases=[case("a", 3), case("b", 3)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertRegex(self.summary_lines(proc)[0],
                         r"^eval-prompts: 2 cases, 2 passed, 0 harness, \$[0-9.]+, results \S+$")

    def test_runs_with_no_graders_key_are_judged_on_passed(self):
        # fails if a run with no `graders` key crashes the summary or is read as a
        # harness run
        runs = [run(True, graders=False), run(True, graders=False),
                run(False, graders=False)]
        proc = self.run_wrapper(cases=[case("bare", runs=runs)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("  bare passed only 2/3 runs", self.lines(proc))
        self.assertNotIn("broke the environment", proc.stdout)

    def test_the_cause_is_the_first_harness_run_in_run_order(self):
        # fails if the cause is taken from the last harness run, or always prefers the
        # grader name (or the error) over run order
        grader_broke = harness_run()
        for label, second, third, cause in (
                ("timeout first", timeout_run(), grader_broke, "timeout"),
                ("grader first", grader_broke, timeout_run(), HARNESS_GRADER)):
            with self.subTest(label):
                proc = self.run_wrapper(cases=[case("mixed", runs=[run(True), second, third])])
                self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
                line = next(l for l in self.lines(proc) if l.startswith("  HARNESS mixed:"))
                self.assertTrue(re.search(rf"\({re.escape(cause)}\)$", line), line)


if __name__ == "__main__":
    unittest.main()
