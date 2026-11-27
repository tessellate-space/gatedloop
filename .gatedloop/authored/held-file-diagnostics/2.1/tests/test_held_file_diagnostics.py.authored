"""The lock names an unstaged or missing held file, and a per-task re-handoff
restores a recorded behaviour-free reason (change `held-file-diagnostics`).

Every case runs the real shim against a real repository built on
`_lock_fixture.LockRepo`: the lock's verdict is git's index, working tree and
`HEAD` read together, so no cheaper layer can observe it.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from _lock_fixture import TEST_REL, TEST_V1, LockRepo
from _merge_fixture import CHANGE, LEDGER_REL, combined, git

HOLD = f".gatedloop/authored/{CHANGE}"


def held(task: str, name: str) -> str:
    return f"{HOLD}/{task}/{name}"


def held_test(task: str, rel: str = TEST_REL) -> str:
    return held(task, rel + ".authored")


def write(repo: LockRepo, rel: str, content: str) -> None:
    p = repo.lane / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)


def lines_for(output: str, rel: str) -> list[str]:
    """Every line of a refusal that names `rel` as the file it is about."""
    return [ln for ln in output.splitlines() if f"{rel}:" in ln]


def check(repo: LockRepo):
    return repo.gates("tests", "check", cwd=repo.lane)


def ledger_rows(repo: LockRepo) -> int:
    f = repo.lane / LEDGER_REL
    return len(f.read_text().splitlines()) if f.exists() else 0


def objects(repo: LockRepo) -> set[str]:
    out = git(repo.lane, "cat-file", "--batch-all-objects", "--batch-check")
    return set(out.splitlines())


def new_repo(tmp: str) -> LockRepo:
    repo = LockRepo(Path(tmp))
    repo.start_change(lane=True)
    return repo


def hand_off_no_tests(repo: LockRepo, tasks: dict[str, str]) -> None:
    """Hold a `NO-TESTS` reason per task and hand them off, committing nothing."""
    for task, reason in tasks.items():
        write(repo, held(task, "NO-TESTS"), reason + "\n")
    repo.must("tests", "handoff", CHANGE)


def hand_off_tests(repo: LockRepo, task: str, characterization: str | None = None) -> None:
    write(repo, held_test(task), TEST_V1)
    if characterization is not None:
        write(repo, held(task, "CHARACTERIZATION"), characterization + "\n")
    repo.must("tests", "handoff", CHANGE)


class _Tmp(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.tmp = self._dir.name


class LockNamesTheCauseTests(_Tmp):
    """Condition 2 of the staged check names not staged, missing or differs."""

    def test_untracked_no_tests_files_are_not_staged_then_staged_passes(self):
        # fails if an unstaged NO-TESTS file is reported as a reason that
        # "differs from the handoff", sending the reader to the author.
        repo = new_repo(self.tmp)
        hand_off_no_tests(repo, {"1.1": "docs only", "1.2": "rename only"})
        r = check(repo)
        out = combined(r)
        self.assertEqual(r.returncode, 1, out)
        for task in ("1.1", "1.2"):
            lines = lines_for(out, held(task, "NO-TESTS"))
            self.assertEqual(len(lines), 1, out)
            self.assertIn("not staged", lines[0])
            self.assertIn("git add .gatedloop", lines[0])
        self.assertNotIn("behaviour-free reason differs", out)
        git(repo.lane, "add", ".gatedloop")
        again = check(repo)
        self.assertEqual(again.returncode, 0, combined(again))

    def test_an_unstaged_held_test_is_not_staged(self):
        # fails if a held test that matches the handoff on disk but not in
        # the index is reported as differing.
        repo = new_repo(self.tmp)
        repo.author()
        rel = held_test("1.1")
        git(repo.lane, "rm", "--cached", "-q", rel)
        out = combined(check(repo))
        lines = lines_for(out, rel)
        self.assertEqual(len(lines), 1, out)
        self.assertIn("not staged", lines[0])
        self.assertIn("git add .gatedloop", lines[0])
        self.assertNotIn("differs", lines[0])

    def test_an_unstaged_characterization_declaration_is_not_staged(self):
        # fails if an unstaged CHARACTERIZATION declaration that matches the
        # handoff is reported as differing.
        repo = new_repo(self.tmp)
        hand_off_tests(repo, "1.1", characterization="pins today's output")
        git(repo.lane, "add", held_test("1.1"))
        rel = held("1.1", "CHARACTERIZATION")
        out = combined(check(repo))
        lines = lines_for(out, rel)
        self.assertEqual(len(lines), 1, out)
        self.assertIn("not staged", lines[0])
        self.assertIn("git add .gatedloop", lines[0])
        self.assertNotIn("differs", lines[0])

    def test_a_held_test_edited_and_staged_still_differs_as_before(self):
        # pins today's wording for a staged, edited held test, byte for byte.
        repo = new_repo(self.tmp)
        repo.author()
        rel = held_test("1.1")
        write(repo, rel, TEST_V1 + "# edited by hand\n")
        git(repo.lane, "add", "-A")
        out = combined(check(repo))
        self.assertIn(
            f"{rel}: the held test for task 1.1 differs from the handoff — "
            f"a held test changes only through `gates tests handoff {CHANGE} "
            "--task 1.1`", out)
        self.assertNotIn("not staged", out)

    def test_no_tests_file_gone_after_a_voided_placement_is_missing(self):
        # fails if a NO-TESTS file absent from disk and index is called
        # "differs", or names no command that restores it.
        repo = new_repo(self.tmp)
        repo.author()
        repo.place("1.3")
        repo.must("halt", "record", "stalled", "--task", "1.3")
        git(repo.lane, "add", "-A")
        out = combined(check(repo))
        lines = lines_for(out, held("1.3", "NO-TESTS"))
        self.assertEqual(len(lines), 1, out)
        self.assertIn("missing from the holding area", lines[0])
        self.assertIn(f"gates tests handoff {CHANGE} --task 1.3", lines[0])
        self.assertNotIn("differs", lines[0])

    def test_a_missing_held_test_that_head_holds_names_git_checkout(self):
        # fails if a committed held test deleted from disk and index does not
        # name `git checkout HEAD -- <path>`.
        repo = new_repo(self.tmp)
        repo.author()
        rel = held_test("1.1")
        (repo.lane / rel).unlink()
        git(repo.lane, "add", "-A")
        out = combined(check(repo))
        lines = lines_for(out, rel)
        self.assertEqual(len(lines), 1, out)
        self.assertIn("missing from the holding area", lines[0])
        self.assertIn(f"git checkout HEAD -- {rel}", lines[0])

    def test_a_missing_held_test_that_head_lacks_names_the_authors_rehandoff(self):
        # fails if a held test no commit ever held is pointed at `git checkout`
        # (which cannot restore it) instead of its author.
        repo = new_repo(self.tmp)
        hand_off_tests(repo, "1.1")
        rel = held_test("1.1")
        (repo.lane / rel).unlink()
        out = combined(check(repo))
        lines = lines_for(out, rel)
        self.assertEqual(len(lines), 1, out)
        self.assertIn("missing from the holding area", lines[0])
        self.assertIn("HEAD has no copy", lines[0])
        self.assertIn("re-dispatch the author for task 1.1", lines[0])
        self.assertIn(f"gates tests handoff {CHANGE} --task 1.1", lines[0])
        self.assertNotIn("git checkout", lines[0])

    def test_a_missing_characterization_file_that_head_holds_names_git_checkout(self):
        # fails if the same restore line is not given for a CHARACTERIZATION file.
        repo = new_repo(self.tmp)
        hand_off_tests(repo, "1.1", characterization="pins today's output")
        repo.gated_commit(f"author tests: {CHANGE}")
        rel = held("1.1", "CHARACTERIZATION")
        (repo.lane / rel).unlink()
        git(repo.lane, "add", "-A")
        out = combined(check(repo))
        lines = lines_for(out, rel)
        self.assertEqual(len(lines), 1, out)
        self.assertIn("missing from the holding area", lines[0])
        self.assertIn(f"git checkout HEAD -- {rel}", lines[0])

    def test_a_missing_characterization_file_that_head_lacks_names_the_author(self):
        # fails if the same author line is not given for a CHARACTERIZATION file.
        repo = new_repo(self.tmp)
        hand_off_tests(repo, "1.1", characterization="pins today's output")
        git(repo.lane, "add", held_test("1.1"))
        rel = held("1.1", "CHARACTERIZATION")
        (repo.lane / rel).unlink()
        out = combined(check(repo))
        lines = lines_for(out, rel)
        self.assertEqual(len(lines), 1, out)
        self.assertIn("missing from the holding area", lines[0])
        self.assertIn("HEAD has no copy", lines[0])
        self.assertIn(f"gates tests handoff {CHANGE} --task 1.1", lines[0])

    def test_ref_mode_keeps_its_wording_whatever_the_working_tree_holds(self):
        # fails if --ref classifies against the working tree: a commit holding
        # an edited test, checked while the file on disk again matches the
        # handoff, must still say "differs", never "not staged".
        repo = new_repo(self.tmp)
        repo.author()
        rel = held_test("1.1")
        sha = repo.edit_past_the_hooks(rel, TEST_V1 + "# edited\n")
        write(repo, rel, TEST_V1)
        out = combined(repo.check_ref(sha, "--change", CHANGE))
        self.assertIn(
            f"{rel}: the held test for task 1.1 differs from the handoff — "
            f"a held test changes only through `gates tests handoff {CHANGE} "
            "--task 1.1`", out)
        self.assertNotIn("not staged", out)

    def test_classifying_a_mismatch_writes_no_object(self):
        # fails if the working-tree hash is taken with `hash-object -w`: a
        # check must leave the object store as it found it. The disk copy has
        # trailing blank lines so its blob is in no store yet.
        repo = new_repo(self.tmp)
        hand_off_no_tests(repo, {"1.1": "reason-7f3a9c unique"})
        write(repo, held("1.1", "NO-TESTS"), "reason-7f3a9c unique\n\n\n")
        before = objects(repo)
        r = check(repo)
        self.assertIn("not staged", combined(r))
        self.assertEqual(objects(repo), before)


def voided_no_tests_task(tmp: str) -> LockRepo:
    """1.1 and 1.2 hold tests, 1.3 was behaviour-free, placed (its file gone)
    and then voided by a halt at the uncompleted task."""
    repo = new_repo(tmp)
    repo.author()
    repo.place("1.3")
    repo.must("halt", "record", "stalled", "--task", "1.3")
    return repo


NO_TESTS_1_3 = held("1.3", "NO-TESTS")


class RestoreTests(_Tmp):
    """A real per-task re-handoff writes back a recorded NO-TESTS reason."""

    def test_restores_the_reason_with_no_row_while_other_tasks_hold_files(self):
        # fails if the per-task handoff refuses "holds nothing", records a
        # row, or leaves the lock still reporting the task.
        repo = voided_no_tests_task(self.tmp)
        before = ledger_rows(repo)
        r = repo.gates("tests", "handoff", CHANGE, "--task", "1.3", cwd=repo.lane)
        self.assertEqual(r.returncode, 0, combined(r))
        self.assertEqual((repo.lane / NO_TESTS_1_3).read_text(), "docs only\n")
        self.assertIn("restored", combined(r))
        self.assertIn("git add .gatedloop", combined(r))
        self.assertEqual(ledger_rows(repo), before)
        git(repo.lane, "add", ".gatedloop")
        out = combined(check(repo))
        self.assertNotIn(NO_TESTS_1_3, out)
        self.assertNotIn("task 1.3", out)

    def test_restores_when_the_whole_holding_area_holds_no_file(self):
        # fails if an area emptied by placement is refused as empty before the
        # restore is considered.
        repo = new_repo(self.tmp)
        hand_off_no_tests(repo, {"1.1": "docs one", "1.2": "docs two", "1.3": "docs three"})
        repo.gated_commit(f"author tests: {CHANGE}")
        for task in ("1.1", "1.2", "1.3"):
            repo.place(task)
            repo.gated_commit(f"task {task}", task)
        repo.must("halt", "record", "stalled", "--task", "1.1")
        holding = repo.lane / HOLD
        self.assertFalse(any(p.is_file() for p in holding.rglob("*")))
        r = repo.gates("tests", "handoff", CHANGE, "--task", "1.1", cwd=repo.lane)
        out = combined(r)
        self.assertEqual(r.returncode, 0, out)
        self.assertNotIn("empty", out)
        self.assertNotIn("holds nothing", out)
        self.assertEqual((repo.lane / held("1.1", "NO-TESTS")).read_text(), "docs one\n")

    def test_restores_when_the_task_directory_is_left_empty_on_disk(self):
        # fails if an empty task directory is refused as "holds nothing".
        repo = voided_no_tests_task(self.tmp)
        (repo.lane / HOLD / "1.3" / "nested").mkdir(parents=True)
        r = repo.gates("tests", "handoff", CHANGE, "--task", "1.3", cwd=repo.lane)
        out = combined(r)
        self.assertEqual(r.returncode, 0, out)
        self.assertNotIn("holds nothing", out)
        self.assertEqual((repo.lane / NO_TESTS_1_3).read_text(), "docs only\n")

    def test_a_placement_in_force_is_refused_and_nothing_is_written(self):
        # fails if the restore brings back a file whose placement is in force.
        repo = new_repo(self.tmp)
        repo.author()
        repo.place("1.3")
        before = ledger_rows(repo)
        r = repo.gates("tests", "handoff", CHANGE, "--task", "1.3", cwd=repo.lane)
        self.assertNotEqual(r.returncode, 0, combined(r))
        self.assertFalse((repo.lane / HOLD / "1.3").exists())
        self.assertEqual(ledger_rows(repo), before)

    def test_a_task_with_tests_and_no_directory_is_refused_and_nothing_is_written(self):
        # fails if the restore answers for a task the handoff recorded tests for.
        repo = new_repo(self.tmp)
        repo.author()
        shutil.rmtree(repo.lane / HOLD / "1.1")
        before = ledger_rows(repo)
        r = repo.gates("tests", "handoff", CHANGE, "--task", "1.1", cwd=repo.lane)
        self.assertNotEqual(r.returncode, 0, combined(r))
        self.assertFalse((repo.lane / HOLD / "1.1").exists())
        self.assertEqual(ledger_rows(repo), before)

    def test_a_reason_the_plan_now_contradicts_is_refused_with_the_contradiction(self):
        # fails if a restore brings back a declaration the approved plan has
        # since tagged with a gate, or refuses without naming the tags.
        repo = voided_no_tests_task(self.tmp)
        tasks = repo.lane / "openspec" / "changes" / CHANGE / "tasks.md"
        tasks.write_text(tasks.read_text() + "- [ ] 1.3 Docs [oracle: unit]\n")
        repo.approve_plan(cwd=repo.lane)
        before = ledger_rows(repo)
        r = repo.gates("tests", "handoff", CHANGE, "--task", "1.3", cwd=repo.lane)
        out = combined(r)
        self.assertNotEqual(r.returncode, 0, out)
        self.assertIn("contradicts the plan's oracle tags", out)
        self.assertFalse((repo.lane / HOLD / "1.3").exists())
        self.assertEqual(ledger_rows(repo), before)

    def test_dry_run_never_restores(self):
        # fails if --dry-run writes the file back.
        repo = voided_no_tests_task(self.tmp)
        before = ledger_rows(repo)
        r = repo.gates("tests", "handoff", CHANGE, "--task", "1.3", "--dry-run", cwd=repo.lane)
        self.assertNotIn("restored", combined(r))
        self.assertFalse((repo.lane / NO_TESTS_1_3).exists())
        self.assertEqual(ledger_rows(repo), before)


if __name__ == "__main__":
    unittest.main()
