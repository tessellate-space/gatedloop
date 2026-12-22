"""A full `gates tests handoff`, and its `--dry-run`, refuse an open `none` or
`preserve` task that holds no NO-TESTS reason (openspec change
`handoff-none-reason`, design D1 to D3). The commit check's message for an
unplaced in-flight task must stay byte-identical.

Stdlib only, per `zero-dep-shim`. A throwaway git repository per case; the
shim is driven as a subprocess, as the test author drives it.

Run with:  python3 -m unittest discover -s tests
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATES_SHIM = REPO / "bin" / "gates"
CHANGE = "reason-change"

MANIFEST = (
    'gatesVersion: 1\n'
    'gates:\n'
    '  ci: "true"\n'
    '  unit: "true"\n'
)

TASKS = """\
## 1. Work

- [ ] 1.1 Add the parser [oracle: unit]
- [ ] 2.1 Edit the prompt [oracle: none]
- [ ] 3.1 Extract the helper [oracle: unit preserve]
"""

TASKS_2_CHECKED = TASKS.replace("- [ ] 2.1", "- [x] 2.1")

MIXED_TASKS = """\
## 1. Work

- [ ] 1.1 A [oracle: unit]
- [ ] 1.2 B
"""

RED = "def test_x():\n    assert False\n"
REASON = "no behaviour a test can see\n"


def _env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.pop("CLAUDE_PROJECT_DIR", None)
    env["CLAUDECODE"] = "1"
    return env


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
                   env=_env())


def _write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _gates(root, *args):
    return subprocess.run([sys.executable, str(GATES_SHIM), *args], cwd=root,
                          capture_output=True, text=True, env=_env(), timeout=60)


def _project(tmp, tasks=TASKS, manifest=MANIFEST):
    root = Path(tmp)
    _git(root, "init", "-b", "main")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "T")
    _write(root, ".gates.yaml", manifest)
    change = f"openspec/changes/{CHANGE}"
    _write(root, f"{change}/.openspec.yaml", "schema: spec-driven\n")
    _write(root, f"{change}/tasks.md", tasks)
    _git(root, "add", "-A")
    _git(root, "commit", "-m", "init")
    _git(root, "checkout", "-b", CHANGE)
    return root


def _held(root):
    return root / ".gatedloop" / "authored" / CHANGE


def _store(root):
    return root / ".gatedloop" / "out" / "preflight" / CHANGE / "authored"


def _hold(area, t11=True, r21=True, r31=True):
    if t11:
        _write(area, "1.1/tests/test_parse.py.authored", RED)
    if r21:
        _write(area, "2.1/NO-TESTS", REASON)
    if r31:
        _write(area, "3.1/NO-TESTS", REASON)


def _sentence(task, label):
    return (f"task {task}: the handoff has neither tests nor a NO-TESTS reason for it "
            f"— it is tagged [oracle: {label}]; write its one-line reason to "
            f".gatedloop/authored/{CHANGE}/{task}/NO-TESTS")


def _ledger(root):
    return root / ".gatedloop" / "runs" / f"{CHANGE}.jsonl"


class TestFullHandoffRefusesAReasonlessTask(unittest.TestCase):
    """Regression guarded: a none or preserve task with no reason slipping
    through authoring and halting the implementer at that task's commit."""

    def test_a_complete_holding_area_is_handed_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _project(tmp)
            _hold(_held(root))
            result = _gates(root, "tests", "handoff", CHANGE)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_none_task_without_its_reason_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _project(tmp)
            _hold(_held(root), r21=False)
            result = _gates(root, "tests", "handoff", CHANGE)
            self.assertEqual(result.returncode, 1, result.stdout)
            self.assertIn(_sentence("2.1", "none"), result.stderr)
            self.assertFalse(_ledger(root).exists(), "a refused handoff writes nothing")

    def test_a_preserve_task_without_its_reason_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _project(tmp)
            _hold(_held(root), r31=False)
            result = _gates(root, "tests", "handoff", CHANGE)
            self.assertEqual(result.returncode, 1, result.stdout)
            self.assertIn(
                "task 3.1: the handoff has neither tests nor a NO-TESTS reason for it "
                "— it is tagged [oracle: unit preserve]", result.stderr)

    def test_one_refusal_names_every_such_task_in_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _project(tmp)
            _hold(_held(root), r21=False, r31=False)
            result = _gates(root, "tests", "handoff", CHANGE)
            self.assertEqual(result.returncode, 1, result.stdout)
            a = result.stderr.find("task 2.1: the handoff has neither")
            b = result.stderr.find("task 3.1: the handoff has neither")
            self.assertGreaterEqual(a, 0, result.stderr)
            self.assertGreater(b, a, result.stderr)

    def test_a_checked_task_is_not_asked_for_a_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _project(tmp, tasks=TASKS_2_CHECKED)
            _hold(_held(root), r21=False)
            result = _gates(root, "tests", "handoff", CHANGE)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_task_handoff_is_held_only_to_its_own_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _project(tmp)
            _hold(_held(root), r21=False, r31=False)
            result = _gates(root, "tests", "handoff", CHANGE, "--task", "1.1")
            self.assertEqual(result.returncode, 0, result.stderr)


class TestDryRunRefusesTheSame(unittest.TestCase):
    """Regression guarded: a preflight dry run passing a plan whose real
    handoff would be refused."""

    def test_dry_run_matches_the_real_refusal_and_writes_no_digests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _project(tmp)
            _hold(_held(root), r21=False, r31=False)
            real = _gates(root, "tests", "handoff", CHANGE)
            self.assertEqual(real.returncode, 1, real.stdout)

            _hold(_store(root), r21=False, r31=False)
            dry = _gates(root, "tests", "handoff", CHANGE, "--dry-run")
            self.assertEqual(dry.returncode, 1, dry.stdout)
            store_path = f".gatedloop/out/preflight/{CHANGE}/authored"
            self.assertIn(store_path, dry.stderr)
            self.assertEqual(dry.stderr.replace(store_path, f".gatedloop/authored/{CHANGE}"),
                             real.stderr)
            digests = root / ".gatedloop" / "out" / "preflight" / CHANGE / "digests.json"
            self.assertFalse(digests.exists())


class TestCommitCheckMessageIsUnchanged(unittest.TestCase):
    """Regression guarded: the shared helper altering the commit check's text."""

    def test_unplaced_in_flight_task_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _project(tmp, tasks=MIXED_TASKS)
            _write(_held(root), "1.1/tests/test_parse.py.authored", RED)
            handoff = _gates(root, "tests", "handoff", CHANGE)
            self.assertEqual(handoff.returncode, 0, handoff.stderr)
            start = _gates(root, "task", "start", "1.2")
            self.assertEqual(start.returncode, 0, start.stderr)
            _write(root, "src/x.py", "x = 1\n")
            _git(root, "add", "-A")
            check = _gates(root, "tests", "check")
            self.assertEqual(check.returncode, 1, check.stdout)
            self.assertIn(
                "task 1.2: the handoff has neither tests nor a NO-TESTS reason for it, "
                "and only the author may cover a task — re-dispatch the author, then "
                f"`gates tests handoff {CHANGE} --task 1.2`", check.stderr)


if __name__ == "__main__":
    unittest.main()
