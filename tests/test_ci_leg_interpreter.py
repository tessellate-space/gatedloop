"""Every ci leg runs the suite under its own Python (python-floor-313 D7).

The regressions:
- the setup-python step installs only the leg's Python, so `python3.<floor>`
  in the gate bodies is missing, or the floor is last and becomes `python3`;
- a leg off the floor runs `gates run ci`, whose body names the floor's
  interpreter, so a 3.15 leg proves nothing about 3.15;
- the off-floor step drifts from `.gates.yaml`'s `ci` body;
- the marker publish steps lose their PRIMARY guard.

Stdlib only, per `zero-dep-shim`. Reads the workflow and manifest as text.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
WORKFLOW = REPO / ".github" / "workflows" / "gatedloop.yml"
GATES_YAML = REPO / ".gates.yaml"

_loader = importlib.machinery.SourceFileLoader("gates_shim_ci_leg", str(REPO / "bin" / "gates"))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
gates = importlib.util.module_from_spec(_spec)
_loader.exec_module(gates)

FLOOR = "%d.%d" % gates.PYTHON_FLOOR
MINOR = f"python3.{gates.PYTHON_FLOOR[1]}"
MATRIX = "${{ matrix.python }}"


def _ci_job() -> list[str]:
    lines = WORKFLOW.read_text().splitlines()
    start = lines.index("  ci:")
    end = lines.index("  record:")
    return lines[start:end]


def _steps(job: list[str]) -> list[list[str]]:
    """The job's steps, each a list of lines starting at its `- ` line."""
    steps: list[list[str]] = []
    in_steps = False
    for line in job:
        if line == "    steps:":
            in_steps = True
            continue
        if not in_steps:
            continue
        if line.startswith("      - "):
            steps.append([line])
        elif steps:
            steps[-1].append(line)
    return steps


def _run_of(step: list[str]):
    for line in step:
        m = re.match(r"^\s*(?:- )?run:\s*(.+?)\s*$", line)
        if m:
            return m.group(1)
    return None


def _if_of(step: list[str]):
    for line in step:
        m = re.match(r"^\s*(?:- )?if:\s*(.+?)\s*$", line)
        if m:
            return m.group(1)
    return None


def _gates_ci_body() -> str:
    text = GATES_YAML.read_text()
    m = re.search(r'^  ci:\s*"(.*)"\s*$', text, re.MULTILINE)
    assert m, ".gates.yaml has no quoted top-level `ci` body"
    return m.group(1)


class CiLegInterpreterTest(unittest.TestCase):
    def test_setup_python_installs_the_floor_then_the_leg_python(self):
        job = _ci_job()
        idx = [i for i, l in enumerate(job) if "actions/setup-python" in l]
        self.assertEqual(len(idx), 1, "the ci job must have one setup-python step")
        after = job[idx[0] + 1:]
        pv = next((i for i, l in enumerate(after) if re.match(r"^\s*python-version:", l)), None)
        self.assertIsNotNone(pv, "setup-python sets no python-version")
        line = after[pv]
        self.assertEqual(line.split(":", 1)[1].strip(), "|", "python-version must be a `|` block")
        indent = len(line) - len(line.lstrip())
        block = []
        for nxt in after[pv + 1:]:
            if not nxt.strip():
                continue
            if len(nxt) - len(nxt.lstrip()) <= indent:
                break
            block.append(nxt.strip())
        block = [b for b in block if not b.startswith("#")]
        self.assertEqual(block, [FLOOR, MATRIX])

    def test_only_the_floor_leg_runs_gates_run_ci(self):
        steps = _steps(_ci_job())
        runners = [s for s in steps if _run_of(s) == "./bin/gates run ci"]
        self.assertEqual(len(runners), 1, "exactly one step may run `./bin/gates run ci`")
        self.assertEqual(_if_of(runners[0]), f"matrix.python == '{FLOOR}'")
        # the `if:` is the line before the `run:` line
        flat = _ci_job()
        i = next(i for i, l in enumerate(flat) if l.strip().endswith("run: ./bin/gates run ci"))
        self.assertEqual(flat[i - 1].strip().lstrip("- ").strip(), f"if: matrix.python == '{FLOOR}'")

    def test_exactly_one_off_floor_step_runs_the_ci_body_under_the_leg_python(self):
        steps = _steps(_ci_job())
        off = [s for s in steps if _if_of(s) == f"matrix.python != '{FLOOR}'"]
        self.assertEqual(len(off), 1, "exactly one step may be guarded `matrix.python != floor`")
        run = _run_of(off[0])
        self.assertIsNotNone(run)
        expected = _gates_ci_body().replace(MINOR, f"python{MATRIX}")
        self.assertEqual(run, expected)
        self.assertIn(f"python{MATRIX}", run)
        self.assertNotIn(MINOR, run)

    def test_marker_publish_steps_stay_primary_only(self):
        steps = _steps(_ci_job())
        pub = [s for s in steps if "marker publish" in (_run_of(s) or "")]
        self.assertEqual(len(pub), 2)
        for s in pub:
            self.assertEqual(_if_of(s), "env.PRIMARY == 'true'", _run_of(s))


if __name__ == "__main__":
    unittest.main()
