"""A deprecated subcommand warns on every use (change `surface-trim`, D3).

`bin/gates` keeps one table, `DEPRECATED_SUBCOMMANDS`, and `main()` prints
one stderr line for a listed subcommand before anything else the command
writes: before the earlier-state-directory refusal, before the manifest is
loaded and before dispatch. The command's stdout, exit code and effects are
unchanged, and no other subcommand prints the line.

The earlier state directory's name is read from the shim's
`EARLIER_STATE_DIR_NAME`, never spelled here: `tests/test_name_allow_list.py`
fails on the earlier name anywhere outside its allow-list.

Why a real process in a throwaway repository: the promise is about the order
of what a run of the shim writes to its streams, a refusal included, and
about the command's effect on the project still happening. Only a run of
`main()` against a real checkout observes both; the parser check
(`test_every_deprecated_path_is_a_parser_path`) is the one that needs no
process.

Stdlib only, per `zero-dep-shim`. Run with: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _merge_fixture import BASE_MANIFEST, CHANGE, GATES_SHIM, MergeRepo, clean_env, combined, git  # noqa: E402
from _plan_fixture import PLAN, PlanRepo  # noqa: E402

import test_contract  # noqa: E402

RELEASE = "1.0.0"
LEDGER_ROW = '{"gate": "ci", "exit": 0}\n'


def earlier_state_dir() -> str:
    """The earlier state directory's name, as the shim spells it."""
    return test_contract._shim().EARLIER_STATE_DIR_NAME


def plain_project(tmp: Path, manifest: bool = True) -> Path:
    """A git repository on `main` with one commit: a `.gates.yaml` (unless
    `manifest` is false) and nothing else, so no state directory exists."""
    root = Path(tmp) / "project"
    root.mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "T")
    if manifest:
        (root / ".gates.yaml").write_text(BASE_MANIFEST)
    (root / "README").write_text("project\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    return root


def run_gates(root: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GATES_SHIM), *args], cwd=root,
                          capture_output=True, text=True, env=clean_env())


def hold_earlier_state(root: Path) -> Path:
    """A project still holding the earlier state directory, with one ledger
    file in it."""
    runs = root / earlier_state_dir() / "runs"
    runs.mkdir(parents=True)
    (runs / "old.jsonl").write_text(LEDGER_ROW)
    return runs / "old.jsonl"


class DeprecationWarningTest(unittest.TestCase):
    def assertWarnsFirst(self, proc: subprocess.CompletedProcess, path: str) -> None:
        lines = proc.stderr.splitlines()
        self.assertTrue(lines, f"no stderr at all from `gates {path}`; stdout: {proc.stdout}")
        first = lines[0]
        for part in (f"`gates {path}`", RELEASE, "nothing replaces it"):
            self.assertIn(part, first, f"stderr's first line: {first!r}")
        self.assertNotIn("is deprecated", proc.stdout, "the warning belongs on stderr only")

    def rest(self, proc: subprocess.CompletedProcess) -> str:
        """Everything the run wrote except stderr's first line."""
        return proc.stdout + "\n".join(proc.stderr.splitlines()[1:])

    def assertNoDeprecationLine(self, proc: subprocess.CompletedProcess, what: str) -> None:
        self.assertNotIn("is deprecated", combined(proc), f"`gates {what}` printed a deprecation line")

    # ---- migrate-name --------------------------------------------------------

    def test_migrate_name_with_nothing_to_migrate_warns_and_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = plain_project(Path(tmp))
            before = git(root, "status", "--porcelain", "--untracked-files=all")
            proc = run_gates(root, "migrate-name")
            self.assertEqual(proc.returncode, 0, combined(proc))
            self.assertWarnsFirst(proc, "migrate-name")
            self.assertTrue(proc.stdout.strip(), "stdout no longer reports the (empty) migration")
            self.assertEqual(git(root, "status", "--porcelain", "--untracked-files=all"), before)

    def test_migrate_name_still_moves_the_earlier_state_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = plain_project(Path(tmp))
            hold_earlier_state(root)
            proc = run_gates(root, "migrate-name")
            self.assertEqual(proc.returncode, 0, combined(proc))
            self.assertWarnsFirst(proc, "migrate-name")
            moved = root / ".gatedloop" / "runs" / "old.jsonl"
            self.assertTrue(moved.is_file(),
                            f"the earlier state directory was not moved to `.gatedloop/`: {combined(proc)}")
            self.assertEqual(moved.read_text(), LEDGER_ROW)

    # ---- approval migrate ----------------------------------------------------

    def test_approval_migrate_warns_and_still_migrates_the_earlier_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = PlanRepo(Path(tmp))
            plan.write_plan(approval={"approved_by": "alice",
                                      "approved_at": "'2026-10-20T09:30:00Z'"})
            proc = plan.gates("approval", "migrate", PLAN)
            self.assertEqual(proc.returncode, 0, combined(proc))
            self.assertWarnsFirst(proc, "approval migrate")
            self.assertEqual(plan.approval().get("by"), "alice", plan.yaml_text())
            self.assertFalse(any(x.startswith("approved_by:") for x in plan.yaml_text().splitlines()),
                             plan.yaml_text())

    def test_approval_migrate_refusing_an_unknown_change_warns_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = MergeRepo(Path(tmp))
            proc = repo.gates("approval", "migrate", "no-such-change")
            self.assertEqual(proc.returncode, 1, combined(proc))
            self.assertWarnsFirst(proc, "approval migrate")
            self.assertIn("no-such-change", self.rest(proc))

    def test_approval_migrate_warns_before_the_earlier_state_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = plain_project(Path(tmp))
            hold_earlier_state(root)
            proc = run_gates(root, "approval", "migrate")
            self.assertEqual(proc.returncode, 1, combined(proc))
            self.assertWarnsFirst(proc, "approval migrate")
            self.assertIn(earlier_state_dir(), self.rest(proc))

    def test_approval_migrate_warns_before_a_missing_manifest_is_noticed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = plain_project(Path(tmp), manifest=False)
            proc = run_gates(root, "approval", "migrate")
            self.assertWarnsFirst(proc, "approval migrate")

    # ---- everything else -----------------------------------------------------

    def test_an_unlisted_subcommand_prints_no_deprecation_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = MergeRepo(Path(tmp))
            for args in (("validate",), ("approval", "check", CHANGE)):
                with self.subTest(args=args):
                    self.assertNoDeprecationLine(repo.gates(*args), " ".join(args))

    def test_every_deprecated_path_is_a_parser_path(self):
        shim = test_contract._shim()
        paths = set(test_contract._subcommands(shim._build_parser()))
        table = shim.DEPRECATED_SUBCOMMANDS
        self.assertTrue(table, "DEPRECATED_SUBCOMMANDS is empty")
        self.assertEqual(sorted(set(table) - paths), [],
                         "a deprecated path the parser does not have can never warn")


if __name__ == "__main__":
    unittest.main()
