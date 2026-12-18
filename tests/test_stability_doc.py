"""`docs/stability.md` and the code state the same supported environment
(stability-contract D7, D8).

The page declares the supported environment, and the shim's range constants
are what `gates doctor` compares against. The regressions:
- the shim's OpenSpec range moves and the page still states the old one, so
  adopters read a range nobody tests (the spec's "The page and the code
  drift" scenario);
- README.md or SETUP.md state a different minimum Python or OpenSpec range
  from the page;
- the declared Python floor (python-floor D1, D7, D11) drifts between the
  shim, the page, the workflows and the gates that run the suite;

The page states the range on one line of this form, which the test reads:

    - **OpenSpec CLI:** `<min>` (minimum) to `<max>` (highest tested)

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"
PAGE = REPO / "docs" / "stability.md"

_loader = importlib.machinery.SourceFileLoader("gates_shim_stability_doc", str(GATES_SHIM))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
gates = importlib.util.module_from_spec(_spec)
_loader.exec_module(gates)

RANGE_LINE = re.compile(
    r"^- \*\*OpenSpec CLI:\*\* `(\d+\.\d+\.\d+)` \(minimum\) to `(\d+\.\d+\.\d+)` \(highest tested\)",
    re.MULTILINE,
)
PYTHON_LINE = re.compile(r"^- \*\*Python:\*\* (\d+\.\d+) or later", re.MULTILINE)
WORKFLOW = REPO / ".github" / "workflows" / "gatedloop.yml"
LATEST_WORKFLOW = REPO / ".github" / "workflows" / "openspec-latest.yml"
GATES_YAML = REPO / ".gates.yaml"


def _page() -> str:
    if not PAGE.is_file():
        raise AssertionError(f"{PAGE.relative_to(REPO)} does not exist")
    return PAGE.read_text()


class SupportedEnvironmentTest(unittest.TestCase):
    def test_the_pages_openspec_range_is_the_shims(self):
        found = RANGE_LINE.findall(_page())
        self.assertEqual(len(found), 1, "the page must state the OpenSpec range on exactly one line")
        (low, high), = found
        self.assertEqual((low, high), (gates.OPENSPEC_MIN, gates.OPENSPEC_MAX_TESTED),
                         f"docs/stability.md states {low}..{high}; the shim declares "
                         f"{gates.OPENSPEC_MIN}..{gates.OPENSPEC_MAX_TESTED}")

    def test_readme_and_setup_state_the_same_minimum_python_and_range(self):
        page = _page()
        python = PYTHON_LINE.findall(page)
        self.assertEqual(len(python), 1, "the page must state the minimum Python on exactly one line")
        (minimum,) = python
        for rel in ("README.md", "SETUP.md"):
            text = (REPO / rel).read_text()
            self.assertIn(f"Python {minimum}+", text, rel)
            self.assertIn(gates.OPENSPEC_MIN, text, rel)
            self.assertIn(gates.OPENSPEC_MAX_TESTED, text, rel)
            self.assertIn("docs/stability.md", text, f"{rel} does not point at the stability page")



def _floor() -> str:
    return "%d.%d" % gates.PYTHON_FLOOR


def _block(text: str, key: str) -> str:
    """The first `key:` entry of a YAML text, with its more-indented lines."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(rf"^(\s*){re.escape(key)}:", line)
        if not m:
            continue
        indent = len(m.group(1))
        out = [line]
        for nxt in lines[i + 1:]:
            if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= indent:
                break
            out.append(nxt)
        return "\n".join(out)
    raise AssertionError(f"no `{key}:` entry")


class PythonFloorDeclaredTest(unittest.TestCase):
    """python-floor D1, D7, D11: one floor, stated the same everywhere."""

    def test_the_page_states_the_shims_floor(self):
        found = PYTHON_LINE.findall(_page())
        self.assertEqual(found, [_floor()],
                         "docs/stability.md's Python line must equal the shim's PYTHON_FLOOR")

    def test_the_lowest_ci_matrix_python_is_the_floor(self):
        text = WORKFLOW.read_text()
        lists = re.findall(r"^\s*python:\s*\[([^\]]*)\]", text, re.MULTILINE)
        self.assertTrue(lists, "gatedloop.yml's ci matrix has no `python:` list")
        versions = [tuple(int(p) for p in v.strip().strip("'\"").split("."))
                    for v in lists[0].split(",") if v.strip()]
        self.assertEqual(min(versions), tuple(gates.PYTHON_FLOOR))

    def test_the_ci_matrix_runs_the_floor_and_the_newest_stable(self):
        lists = re.findall(r"^\s*python:\s*\[([^\]]*)\]", WORKFLOW.read_text(), re.MULTILINE)
        self.assertTrue(lists, "gatedloop.yml's ci matrix has no `python:` list")
        versions = [v.strip().strip("'\"") for v in lists[0].split(",") if v.strip()]
        self.assertEqual(versions, ["3.13", "3.15"])

    def test_every_python_version_is_a_quoted_floor_literal_or_the_matrix(self):
        for path in (WORKFLOW, LATEST_WORKFLOW):
            lines = path.read_text().splitlines()
            found = 0
            for i, line in enumerate(lines):
                m = re.match(r"^(\s*)(?:-\s+)?python-version:\s*(.+?)\s*$", line)
                if not m:
                    continue
                found += 1
                value = m.group(2)
                if value == "|":
                    indent = len(line) - len(line.lstrip())
                    for nxt in lines[i + 1:]:
                        if not nxt.strip():
                            continue
                        if len(nxt) - len(nxt.lstrip()) <= indent:
                            break
                        item = nxt.strip()
                        self.assertTrue(
                            item == _floor() or re.fullmatch(r"\$\{\{\s*matrix\.python\s*\}\}", item),
                            f"{path.name}: python-version block line {item!r} must be the "
                            f"unquoted floor {_floor()} or the matrix")
                    continue
                if re.fullmatch(r"\$\{\{\s*matrix\.python\s*\}\}", value):
                    continue
                self.assertRegex(value, r"""^(['"])\d+\.\d+\1$""",
                                 f"{path.name}: python-version {value} must be a quoted literal")
                self.assertEqual(value.strip("'\""), _floor(), path.name)
            self.assertTrue(found, f"{path.name} sets no python-version")

    def test_the_record_job_sets_up_python_before_the_first_gates_call(self):
        m = re.search(r"^  record:\n(.*?)(?=^  \w[\w-]*:|\Z)", WORKFLOW.read_text(),
                      re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(m, "gatedloop.yml has no `record` job")
        job = m.group(1)
        self.assertIn("setup-python", job)
        self.assertIn("./bin/gates", job)
        self.assertLess(job.index("setup-python"), job.index("./bin/gates"))

    def test_primary_names_an_os_and_python_in_the_matrix(self):
        text = WORKFLOW.read_text()
        os_list = re.search(r"^\s*os:\s*\[([^\]]*)\]", text, re.MULTILINE)
        py_list = re.search(r"^\s*python:\s*\[([^\]]*)\]", text, re.MULTILINE)
        primary = re.search(r"PRIMARY.*$", text, re.MULTILINE)
        self.assertTrue(os_list and py_list and primary)
        quoted = re.findall(r"""['"]([^'"]+)['"]""", primary.group(0))
        oses = [v.strip().strip("'\"") for v in os_list.group(1).split(",")]
        pys = [v.strip().strip("'\"") for v in py_list.group(1).split(",")]
        self.assertTrue(set(quoted) & set(oses), f"PRIMARY names no matrix os: {primary.group(0)}")
        self.assertTrue(set(quoted) & set(pys), f"PRIMARY names no matrix python: {primary.group(0)}")

    def test_top_level_gates_run_the_floor_interpreter(self):
        text = GATES_YAML.read_text()
        minor = f"python3.{gates.PYTHON_FLOOR[1]}"
        for key in ("ci", "unit"):
            self.assertIn(minor, _block(text, key), f".gates.yaml's `{key}` gate")

    def test_no_gate_body_runs_a_bare_python3(self):
        bare = [line for line in GATES_YAML.read_text().splitlines()
                if not line.lstrip().startswith("#") and "python3 " in line]
        self.assertEqual(bare, [], "every gate body that runs python must name the floor interpreter")


if __name__ == "__main__":
    unittest.main()
