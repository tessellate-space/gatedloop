"""Shared fixture for every test module that runs `scripts/eval-prompts` (eval-reliability,
section 1's note): a fake `claude`, a PATH that can reach nothing else, and builders for the
recorded `claude plugin eval --json` result.

The model runs are never made. The fake `claude` records its argv and, when told, copies a
recorded result to the `--json` path. The PATH the wrapper runs on is the fake's directory
and `/usr/bin:/bin` only, never the developer's own, so a real `claude` installed there is
out of reach; `setUp` asserts the fake is the only `claude` on it, and `run_wrapper` fails
the test whenever a run did not reach the fake. No test opts out.

The recorded result has the shape design Context gives: {schemaVersion, costUsd,
aggregates: {casesTotal, casesPassed, overallScore, overallPassRate}, cases: [{name,
aggregates: {score, passRate}, arms: {with: [{score, passed, costUsd, judgeCostUsd, turns,
error, graders: [{name, passed}]}]}}]}, plus `partial`/`partialReason` when the harness
stopped early. Stdlib only.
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
HOST_DIRS = ["/usr/bin", "/bin"]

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

# A grader every case carries that is not a harness grader.
BEHAVIOUR_GRADER = "did-the-thing"
HARNESS_GRADER = "harness-git-works"


def run(passed, *, harness_broke=False, error=None, graders=None, cost=0.10):
    """One run of a case. `harness_broke` fails its `harness-git-works` grader; `graders`
    replaces the grader list outright, and `graders=False` drops the key."""
    entry = {"score": 1.0 if passed else 0.0, "passed": passed, "costUsd": cost,
             "judgeCostUsd": 0.0, "turns": 4, "error": error}
    if graders is None:
        graders = [{"name": BEHAVIOUR_GRADER, "passed": passed},
                   {"name": HARNESS_GRADER, "passed": not harness_broke}]
    if graders is not False:
        entry["graders"] = graders
    return entry


def case(name, passed_runs=None, total_runs=3, cost=0.10, *, runs=None, score=None):
    """A case of `total_runs` runs whose first `passed_runs` passed, or of the given `runs`.
    `score` sets `aggregates.score` (the harness's mean), which defaults to the pass rate."""
    if runs is None:
        runs = [run(i < passed_runs, cost=cost) for i in range(total_runs)]
    rate = round(sum(1 for r in runs if r["passed"]) / len(runs), 3) if runs else 0.0
    return {"name": name,
            "aggregates": {"score": rate if score is None else score, "passRate": rate},
            "arms": {"with": runs}}


def result(cases, *, partial=None, partial_reason=None, threshold=0.66):
    """The recorded result for `cases`; `cases=None` leaves the `cases` key out."""
    listed = cases or []
    passed = sum(1 for c in listed if c["aggregates"]["score"] >= threshold)
    cost = sum(r["costUsd"] + r["judgeCostUsd"] for c in listed for r in c["arms"]["with"])
    out = {"schemaVersion": 1, "costUsd": round(cost, 4),
           "aggregates": {"casesTotal": len(listed), "casesPassed": passed,
                          "overallScore": 1.0, "overallPassRate": 1.0}}
    if cases is not None:
        out["cases"] = cases
    if partial is not None:
        out["partial"] = partial
    if partial_reason is not None:
        out["partialReason"] = partial_reason
    return out


class EvalWrapperCase(unittest.TestCase):
    """Base for a test that runs the wrapper. Holds no test of its own."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bindir = self.tmp / "bin"
        self.bindir.mkdir()
        self.fake = self.bindir / "claude"
        self.fake.write_text(FAKE_CLAUDE.format(python=sys.executable))
        self.fake.chmod(0o755)
        self.argv_out = self.tmp / "argv.json"
        self.eval_path_dir = self.tmp / "eval-path"
        self.eval_path_dir.mkdir()
        self.path = os.pathsep.join([str(self.bindir), *HOST_DIRS])
        found = shutil.which("claude", path=self.path)
        self.assertEqual(found and os.path.realpath(found), os.path.realpath(self.fake),
                         f"the fake is not the claude on {self.path}")
        for entry in HOST_DIRS:
            self.assertIsNone(shutil.which("claude", path=entry),
                              f"{entry} holds a claude; the wrapper's tests refuse to run")

    def run_wrapper(self, *args, cases=None, recorded=None, fake_exit=0, env_extra=None):
        """Run the wrapper on the fake. `cases` records `result(cases)`; `recorded` records
        that dict as is; neither records nothing, so no run.json is written."""
        env = dict(os.environ)
        env.pop("CLAUDECODE", None)  # explicit: never inherit an agent session
        env.pop("FAKE_RESULT", None)
        env["PATH"] = self.path
        env["FAKE_ARGV_OUT"] = str(self.argv_out)
        env["FAKE_EXIT"] = str(fake_exit)
        env["GATEDLOOP_EVAL_PATH_DIR"] = str(self.eval_path_dir)
        if env_extra:
            env.update(env_extra)
        if cases is not None:
            recorded = result(cases)
        if recorded is not None:
            path = self.tmp / "recorded.json"
            path.write_text(json.dumps(recorded))
            env["FAKE_RESULT"] = str(path)
        if self.argv_out.exists():
            self.argv_out.unlink()
        proc = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=60)
        if not self.argv_out.exists():
            self.fail("the wrapper run never reached the fake claude:\n"
                      + proc.stdout + proc.stderr)
        self.cleanup_results()
        return proc

    def cleanup_results(self):
        """Remove the results directory the run wrote: the parent of its `--json` path."""
        argv = self.argv()
        if "--json" not in argv:
            return
        path = Path(self.value_of(argv, "--json")).parent
        path = path if path.is_absolute() else ROOT / path
        if path.is_dir() and "results" in path.parts:
            shutil.rmtree(path, ignore_errors=True)

    def argv(self):
        return json.loads(self.argv_out.read_text())

    @staticmethod
    def value_of(argv, flag):
        return argv[argv.index(flag) + 1]

    @staticmethod
    def lines(proc):
        return proc.stdout.splitlines()

    def summary_lines(self, proc):
        return [l for l in self.lines(proc) if re.match(r"eval-prompts: \d+ cases?, ", l)]
