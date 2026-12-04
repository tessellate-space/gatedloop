"""scripts/eval-prompts: the flags it builds, the --max-cost-usd override, --case with a
scaled ceiling, and the summary line parsed from a recorded `--json` result.

The model runs are never made: every run goes through the shared fixture in
tests/_eval_fixture.py, whose fake `claude` is the only `claude` on the PATH the wrapper
runs on, records its argv and writes a recorded result where `--json` points. A run that
does not reach the fake fails its test. The recorded result has the shape `claude plugin
eval --json` really emits (Claude Code 2.1.328, captured in evals/README.md).
"""
import unittest

from _eval_fixture import EvalWrapperCase, case


class EvalPromptsTest(EvalWrapperCase):
    def ceiling(self, *args):
        proc = self.run_wrapper(*args, cases=[case("a", 3)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return float(self.value_of(self.argv(), "--max-cost-usd"))

    def test_pins_the_documented_flags(self):
        # fails if the wrapper drops a flag: no scaffold (fixtures never build), no
        # --ablation none (doubles cost), no --trust-plugin (prompts for input), etc.
        proc = self.run_wrapper(cases=[case("a", 3)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        argv = self.argv()
        self.assertEqual(argv[:3], ["plugin", "eval", "."])
        for flag in ("--scaffold", "--trust-plugin", "--no-publish"):
            self.assertIn(flag, argv)
        self.assertEqual(self.value_of(argv, "--ablation"), "none")
        self.assertEqual(float(self.value_of(argv, "--threshold")), 0.66)
        self.assertGreater(float(self.value_of(argv, "--max-cost-usd")), 0)
        self.assertTrue(self.value_of(argv, "--json").endswith("run.json"))
        self.assertNotIn("--case", argv)

    def test_max_cost_flag_overrides_the_default_ceiling(self):
        # fails if the command-line ceiling is ignored
        proc = self.run_wrapper("--max-cost-usd", "7.5", cases=[case("a", 3)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(float(self.value_of(self.argv(), "--max-cost-usd")), 7.5)

    def test_case_is_passed_through_and_scales_the_ceiling(self):
        # fails if --case is swallowed, or a one-prompt subset may spend the whole budget
        full = self.ceiling()
        implementer = self.ceiling("--case", "implementer-*")
        self.assertEqual(self.value_of(self.argv(), "--case"), "implementer-*")
        review = self.ceiling("--case", "review-*")
        self.assertEqual(self.value_of(self.argv(), "--case"), "review-*")
        self.assertLess(review, implementer)
        self.assertLess(implementer, full)

    def test_explicit_ceiling_is_not_scaled_by_case(self):
        # fails if --case rescales a ceiling the caller set
        proc = self.run_wrapper("--case", "review-*", "--max-cost-usd", "9",
                                cases=[case("review-clean-diff", 3)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(float(self.value_of(self.argv(), "--max-cost-usd")), 9.0)

    def test_summary_line_when_every_case_passes(self):
        # fails if the line miscounts the cases that ran, the passes, or the summed cost
        proc = self.run_wrapper(cases=[case("a", 3), case("b", 3), case("c", 3)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        line = [l for l in proc.stdout.splitlines() if l.startswith("eval-prompts:")]
        self.assertEqual(len(line), 1, proc.stdout)
        self.assertIn("3 cases", line[0])
        self.assertIn("3 passed", line[0])
        self.assertIn("$0.90", line[0])

    def test_a_two_of_three_case_passes_and_is_listed(self):
        # fails if 2/3 fails the suite, or a drift towards failure goes unreported
        proc = self.run_wrapper(cases=[case("steady", 3), case("drifting", 2)])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("2 passed", proc.stdout)
        self.assertRegex(proc.stdout, r"drifting.*2/3|2/3.*drifting")
        self.assertNotRegex(proc.stdout, r"steady.*\d/3")

    def test_a_failing_case_fails_the_run_and_is_named(self):
        # fails if a case below the threshold exits zero, or is not named
        proc = self.run_wrapper(cases=[case("steady", 3), case("broken", 1)], fake_exit=1)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("1 passed", proc.stdout)
        self.assertIn("broken", proc.stdout + proc.stderr)

    def test_a_failing_case_fails_the_run_even_when_claude_exits_zero(self):
        # fails if the wrapper's exit only mirrors claude's, so a case below the pass mark
        # in the recorded result exits zero when the runner itself reported success
        proc = self.run_wrapper(cases=[case("steady", 3), case("broken", 1)], fake_exit=0)
        self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("1 passed", proc.stdout)
        self.assertIn("broken", proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
