"""The preserve route end to end, as an adopter walks it (openspec change
`preserve-oracle`): a characterization task pins today's behaviour, then a
refactor tagged `[oracle: unit preserve]` runs under the installed commit
hook. Editing the guard test during the refactor is refused at commit; the
refactor alone, its gate green, commits, and the history checks clean from
commits alone.

The gate is a real one (this interpreter's `unittest`), the hook the one
`gates hook install` writes, and every commit a plain `git commit`.
Stdlib only, per `zero-dep-shim`.

Run with:  python3 -m unittest discover -s tests
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _merge_fixture import CHANGE, REPO, combined, git  # noqa: E402
from _preserve_fixture import PreserveRepo  # noqa: E402

CALC = "def double(x):\n    return x * 2\n"
CALC_REFACTORED = "def double(x):\n    return x + x\n"
GUARD = (
    "import sys\nimport unittest\nfrom pathlib import Path\n\n"
    "sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))\n"
    "from calc import double  # noqa: E402\n\n\n"
    "class TestDouble(unittest.TestCase):\n"
    "    def test_double(self):\n"
    "        self.assertEqual(double(3), 6)\n"
)
GUARD_LOOSENED = GUARD.replace("double(3), 6", "double(0), 0")

TASKS = """\
## 1. Calc

- [ ] 1.1 Pin `double` in `src/calc.py` before the refactor [oracle: unit characterization]
- [ ] 1.2 Refactor `double` in `src/calc.py` [oracle: unit preserve]
"""


def _manifest() -> str:
    return ("gatesVersion: 1\n"
            "gates:\n"
            '  ci: "true"\n'
            f"  unit: \"'{sys.executable}' -m unittest discover -s tests\"\n"
            "loop:\n"
            "  task-oracle: optional\n")


class TestThePreserveRoute(unittest.TestCase):
    """Regression guarded: the pieces each working alone while the route an
    adopter walks -- brief, handoff, hook, commit, `--ref` -- lets a guard
    test be edited inside a refactor, or refuses the refactor done right."""

    def _commit(self, repo: PreserveRepo, subject: str, task=None):
        git(repo.lane, "add", "-A")
        repo.must("run", "ci", *(["--task", task] if task else []))
        git(repo.lane, "add", "-A")
        return subprocess.run(["git", "commit", "-q", "-m", subject], cwd=repo.lane,
                              capture_output=True, text=True,
                              env=repo.env(CLAUDE_PLUGIN_ROOT=str(REPO)))

    def _green(self, repo: PreserveRepo, task: str) -> None:
        git(repo.lane, "add", "-A")
        repo.must("run", "unit", "--task", task)
        git(repo.lane, "add", "-A")

    def test_a_guarded_refactor_from_brief_to_clean_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            # The gate's bytecode is ignored, as in any adopter's Python project:
            # otherwise `git add -A` commits `__pycache__/*.pyc` beside the tests.
            repo = PreserveRepo(Path(tmp), tasks=TASKS,
                                files={"src/calc.py": CALC, ".gitignore": "__pycache__/\n*.pyc\n"},
                                lane=False, manifest_text=_manifest())
            repo.must("hook", "install")

            brief = repo.must("tests", "brief", CHANGE)
            self.assertIn("1.2: preserve on `unit`", brief.stdout)

            repo.hold({"1.1": {"tests/test_calc.py": GUARD,
                               "CHARACTERIZATION": "pins what `double` returns today\n"},
                       "1.2": "a refactor: the guard test stays as it is"})
            repo.must("tests", "handoff", CHANGE)
            r = self._commit(repo, f"author tests: {CHANGE}")
            self.assertEqual(r.returncode, 0, combined(r))

            repo.start("1.1")
            repo.tick("1.1")
            self._green(repo, "1.1")
            r = self._commit(repo, "task 1.1", "1.1")
            self.assertEqual(r.returncode, 0, combined(r))

            repo.start("1.2")
            repo.write("src/calc.py", CALC_REFACTORED)
            repo.write("tests/test_calc.py", GUARD_LOOSENED)
            repo.tick("1.2")
            self._green(repo, "1.2")
            r = self._commit(repo, "task 1.2", "1.2")
            self.assertNotEqual(r.returncode, 0, "the hook let a guard test change in a refactor")
            self.assertIn("tests/test_calc.py", combined(r))

            repo.write("tests/test_calc.py", GUARD)
            self._green(repo, "1.2")
            r = self._commit(repo, "task 1.2", "1.2")
            self.assertEqual(r.returncode, 0, combined(r))

            r = repo.check_ref("HEAD")
            self.assertEqual(r.returncode, 0, combined(r))


if __name__ == "__main__":
    unittest.main()
