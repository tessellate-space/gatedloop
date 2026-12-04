"""scripts/eval-prompts: a case's verdict comes from its runs, not the harness's mean score
(eval-reliability D1), and the wrapper's exit for empty, partial and complete results.

Every run goes through the shared fake in tests/_eval_fixture.py; no model is reached.
"""
import re
import unittest

from _eval_fixture import EvalWrapperCase, case, result, run

NO_CASE = "eval-prompts: the result holds no case"
PARTIAL_COST = "eval-prompts: the result is partial (cost_ceiling)"


class VerdictFromRunsTest(EvalWrapperCase):
    def test_one_passed_run_fails_the_case_whatever_its_mean_score(self):
        # fails if the verdict still reads aggregates.score (0.86 clears the 0.66 mark)
        proc = self.run_wrapper(cases=[case("flaky", 1, score=0.86)], fake_exit=0)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("  FAILED flaky: 1/3 runs passed", self.lines(proc))

    def test_two_passed_runs_pass_the_case_whatever_its_mean_score(self):
        # fails if a 2-of-3 case is failed because its mean (0.5) sits below the mark
        proc = self.run_wrapper(cases=[case("drifting", 2, score=0.5)], fake_exit=0)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("  drifting passed only 2/3 runs", self.lines(proc))
        self.assertNotIn("FAILED", proc.stdout)

    def test_a_case_with_no_runs_fails_and_says_so(self):
        # fails if a case that never ran is passed, skipped, or reported as 0/0
        proc = self.run_wrapper(cases=[case("steady", 3), case("empty", runs=[])])
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("  FAILED empty: no runs", self.lines(proc))

    def test_passed_only_lines_print_before_failed_lines(self):
        # fails if lines follow run.json's case order across groups instead of D1's
        proc = self.run_wrapper(cases=[case("broken", 1), case("drifting", 2)])
        lines = self.lines(proc)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertLess(lines.index("  drifting passed only 2/3 runs"),
                        lines.index("  FAILED broken: 1/3 runs passed"))
        self.assertEqual(len(self.summary_lines(proc)), 1, proc.stdout)
        self.assertEqual(lines[0], self.summary_lines(proc)[0])

    def test_every_case_passed_exits_zero_when_claude_exits_one(self):
        # fails if the harness's own mean-score exit still decides a complete result
        proc = self.run_wrapper(cases=[case("a", 3), case("b", 2)], fake_exit=1)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_no_run_json_passes_claudes_code_through(self):
        # fails if a run with no recorded result is judged (as "no case") instead of
        # handing back claude's own exit code
        proc = self.run_wrapper(fake_exit=4)
        self.assertEqual(proc.returncode, 4, proc.stdout + proc.stderr)


class EmptyAndPartialResultTest(EvalWrapperCase):
    def test_a_result_with_no_case_fails_alone(self):
        # fails if an empty or case-less result exits 0, prints a summary line, or says
        # nothing about why
        for label, recorded in (("empty list", result([])), ("no cases key", result(None))):
            with self.subTest(label):
                proc = self.run_wrapper(recorded=recorded, fake_exit=0)
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                self.assertEqual(self.lines(proc), [NO_CASE])

    def test_a_partial_result_with_no_case_takes_the_partial_exit(self):
        # fails if the no-case check hides the partial line, or overrides claude's code 2
        proc = self.run_wrapper(
            recorded=result([], partial=True, partial_reason="cost_ceiling"), fake_exit=2)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertEqual(self.lines(proc), [NO_CASE, PARTIAL_COST])

    def test_a_partial_result_fails_and_ends_with_its_reason(self):
        # fails if a result the harness cut short on its ceiling exits 0 because the cases
        # that did finish passed, or if the reason is not printed last
        proc = self.run_wrapper(
            recorded=result([case("a", 3)], partial=True, partial_reason="cost_ceiling"),
            fake_exit=0)
        self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self.lines(proc)[-1], PARTIAL_COST)
        self.assertEqual(len(self.summary_lines(proc)), 1, proc.stdout)

    def test_a_partial_result_with_no_reason_says_unknown(self):
        # fails if a partial result whose harness gave no reason crashes, prints an empty or
        # `None` reason, or drops the partial line
        proc = self.run_wrapper(recorded=result([case("a", 3)], partial=True), fake_exit=0)
        self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self.lines(proc)[-1], "eval-prompts: the result is partial (unknown)")


class ResultsDirectoryTest(EvalWrapperCase):
    def test_each_run_gets_its_own_results_directory(self):
        # fails if two wrapper runs in the same second share a results directory, which
        # the parallel test modules do
        dirs = []
        for _ in range(2):
            proc = self.run_wrapper(cases=[case("a", 3)])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            match = re.search(r"results (\S+)$", self.summary_lines(proc)[0])
            self.assertIsNotNone(match, proc.stdout)
            dirs.append(match.group(1).rstrip("/"))
        for d in dirs:
            self.assertRegex(d.rsplit("/", 1)[-1],
                             r"^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}-\d+$")
        self.assertNotEqual(dirs[0], dirs[1])


if __name__ == "__main__":
    unittest.main()
