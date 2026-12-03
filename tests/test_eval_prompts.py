"""scripts/eval-prompts: the flags it builds, the --max-cost-usd override, --case with a
scaled ceiling, and the summary line parsed from a recorded `--json` result.

The model runs are never made: a fake `claude` first on PATH records its argv and writes a
recorded result where `--json` points. The recorded result has the shape `claude plugin eval
--json` really emits (Claude Code 2.1.328, captured in evals/README.md): {schemaVersion, costUsd,
aggregates: {casesTotal, casesPassed, overallScore, overallPassRate}, cases: [{name,
aggregates: {score, passRate}, arms: {with: [{score, passed, costUsd, judgeCostUsd, turns,
error}]}}]}.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "eval-prompts"

FAKE_CLAUDE = """#!{python}
import json, os, sys
with open(os.environ["FAKE_ARGV_OUT"], "w") as fh:
    json.dump(sys.argv[1:], fh)
argv = sys.argv[1:]
if "--json" in argv and os.environ.get("FAKE_RESULT"):
    with open(argv[argv.index("--json") + 1], "w") as out, open(os.environ["FAKE_RESULT"]) as src:
        out.write(src.read())
sys.exit(int(os.environ.get("FAKE_EXIT", "0")))
"""


def case(name, passed_runs, total_runs=3, cost=0.10):
    runs = [{"score": 1.0 if i < passed_runs else 0.0, "passed": i < passed_runs,
             "costUsd": cost, "judgeCostUsd": 0.0, "turns": 4, "error": None}
            for i in range(total_runs)]
    rate = round(passed_runs / total_runs, 3)
    return {"name": name, "aggregates": {"score": rate, "passRate": rate},
            "arms": {"with": runs}}


def result(cases, threshold=0.66):
    passed = sum(1 for c in cases if c["aggregates"]["score"] >= threshold)
    cost = sum(r["costUsd"] + r["judgeCostUsd"] for c in cases for r in c["arms"]["with"])
    return {"schemaVersion": 1, "costUsd": round(cost, 4),
            "aggregates": {"casesTotal": len(cases), "casesPassed": passed,
                           "overallScore": 1.0, "overallPassRate": 1.0},
            "cases": cases}


class EvalPromptsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        bindir = self.tmp / "bin"
        bindir.mkdir()
        fake = bindir / "claude"
        fake.write_text(FAKE_CLAUDE.format(python=sys.executable))
        fake.chmod(0o755)
        self.argv_out = self.tmp / "argv.json"
        self.bindir = bindir

    def run_wrapper(self, *args, cases=None, fake_exit=0):
        env = dict(os.environ)
        env.pop("CLAUDECODE", None)  # explicit: never inherit an agent session
        env["PATH"] = f"{self.bindir}{os.pathsep}{env['PATH']}"
        env["FAKE_ARGV_OUT"] = str(self.argv_out)
        env["FAKE_EXIT"] = str(fake_exit)
        env.pop("FAKE_RESULT", None)
        if cases is not None:
            recorded = self.tmp / "recorded.json"
            recorded.write_text(json.dumps(result(cases)))
            env["FAKE_RESULT"] = str(recorded)
        proc = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=60)
        self.cleanup_results(proc.stdout)
        return proc

    def cleanup_results(self, stdout):
        match = re.search(r"results (\S+)", stdout)
        if match:
            path = Path(match.group(1))
            path = path if path.is_absolute() else ROOT / path
            if path.is_dir() and "results" in path.parts:
                shutil.rmtree(path, ignore_errors=True)

    def argv(self):
        return json.loads(self.argv_out.read_text())

    @staticmethod
    def value_of(argv, flag):
        return argv[argv.index(flag) + 1]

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
