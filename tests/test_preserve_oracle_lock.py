"""The authored-test lock for a preserve task (openspec change `preserve-oracle`,
design D3 to D5).

While a task tagged `[oracle: <gate> preserve]` is in flight, the lock refuses
every test path the task changed -- modified, deleted or added -- counted
from the commits after the last commit that ticks another task, plus the
staged tree, leaving out what a sync of the target brings. A test path is
what the name heuristic classes as one, what the change's ledger handed off
or placed, or what `acceptance.match` matches; never a path under
`.gatedloop/` or `openspec/`. It also requires a green run of the task's
gate on the staged tree. A walk that cannot run refuses for a preserve task
only.

These tests sit on the git layer on purpose: what they observe is which
commits, merges and trees git hands the lock, which only real repositories
show (`_preserve_fixture.PreserveRepo`). Stdlib only, per `zero-dep-shim`.

Run with:  python3 -m unittest discover -s tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _merge_fixture import CHANGE, SCENARIO_TITLE, combined, git  # noqa: E402
from _preflight_fixture import git_hook  # noqa: E402
from _preserve_fixture import (  # noqa: E402
    ACCEPTANCE_BRACED, ACCEPTANCE_FEATURES, ACCEPTANCE_MALFORMED, CHECK_SRC_EDITED, FEATURE,
    FEATURE_EDITED, PARSER_SRC_V2, PARSER_SRC_V3, PARSER_TEST, PARSER_TEST_EDITED, PROJECT,
    TASKS, WIDGET_SRC, WIDGET_TEST, PreserveRepo, api_test, manifest,
)

REFACTOR = {"src/parser.py": PARSER_SRC_V2}

FIRST_TASK_PRESERVE = """\
## 1. Parser

- [ ] 1.1 Refactor the parser in `src/parser.py` [oracle: unit preserve]

## 2. Widget

- [ ] 2.1 Add the widget in `src/widget.py` [oracle: unit]
"""


def after_widget(tmp, **kw) -> PreserveRepo:
    """The plan handed off and committed, and task 1.1 done: the last
    commit that ticks another task before 2.1."""
    repo = PreserveRepo(Path(tmp), **kw)
    repo.author()
    repo.widget_task()
    return repo


def commit_merge(repo: PreserveRepo) -> str:
    """Commit the merge in progress as it stands (past the hooks)."""
    git(repo.lane, "commit", "-q", "--no-verify", "--no-edit")
    return repo.head()


class LockCase(unittest.TestCase):
    def assertHolds(self, r):
        self.assertEqual(r.returncode, 0, combined(r))

    def assertRefused(self, r, *names):
        out = combined(r)
        self.assertNotEqual(r.returncode, 0, out)
        for name in names:
            self.assertIn(name, out)


class TestATestPathChanged(LockCase):
    """Regressions guarded: a pre-existing test edited, deleted, added or
    renamed during a refactor (issue #217), a test known only to the ledger
    or to `acceptance.match` left unguarded, and gatedloop's own state or
    the plan's artifacts read as tests."""

    def test_a_modified_test_is_refused_by_the_check_and_the_commit_hook(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.preserve_stage({**REFACTOR, "tests/test_parser.py": PARSER_TEST_EDITED})
            self.assertRefused(repo.check(), "tests/test_parser.py", "2.1", "modified")
            repo.must("run", "ci", "--task", "2.1")
            self.assertRefused(git_hook(repo.lane), "tests/test_parser.py")

    def test_a_deleted_test_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.preserve_stage({**REFACTOR, "tests/test_parser.py": None})
            self.assertRefused(repo.check(), "tests/test_parser.py", "2.1", "deleted")

    def test_an_added_test_is_refused_and_pointed_at_a_characterization_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.preserve_stage({**REFACTOR, "tests/test_new.py": "def test_new():\n    assert True\n"})
            self.assertRefused(repo.check(), "tests/test_new.py", "2.1", "added", "characterization")

    def test_a_rename_is_refused_as_a_deletion_and_an_addition(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.preserve_stage({**REFACTOR, "tests/test_parser.py": None,
                                 "tests/test_words.py": PARSER_TEST})
            self.assertRefused(repo.check(), "tests/test_parser.py", "tests/test_words.py",
                               "deleted", "added")

    def test_a_path_only_the_ledger_names_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.preserve_stage({**REFACTOR, "src/checks/ParserCheck.java": CHECK_SRC_EDITED})
            self.assertRefused(repo.check(), "src/checks/ParserCheck.java", "2.1", "modified")

    def test_a_path_only_acceptance_match_names_counts(self):
        cases = {
            "features/login.feature": ACCEPTANCE_FEATURES,
            "acceptance/login.feature": ACCEPTANCE_BRACED,
        }
        for rel, block in cases.items():
            with self.subTest(rel), tempfile.TemporaryDirectory() as tmp:
                repo = after_widget(tmp, files={**PROJECT, rel: FEATURE}, manifest_extra=block)
                repo.preserve_stage({**REFACTOR, rel: FEATURE_EDITED})
                self.assertRefused(repo.check(), rel, "2.1")

    def test_the_acceptance_brief_reads_each_alternative_of_a_braced_glob(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp), files={**PROJECT, "acceptance/login.feature": FEATURE},
                                manifest_extra=ACCEPTANCE_BRACED)
            r = repo.gates("acceptance", "brief", CHANGE, cwd=repo.lane)
            self.assertHolds(r)
            self.assertIn("Coverage: scenario titles matched against 1 file(s)", r.stdout)
            lines = [x for x in r.stdout.splitlines() if SCENARIO_TITLE in x]
            self.assertTrue(any("covered" in x for x in lines), r.stdout)
            self.assertFalse(any("check by hand" in x for x in lines), r.stdout)

    def test_state_and_plan_paths_never_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.preserve_stage({**REFACTOR,
                                 "openspec/specs/cap/spec.md": "### Requirement: Parse\n",
                                 ".gatedloop/tests/note.txt": "a note\n"})
            self.assertHolds(repo.check())


class TestTheManifestIsReadOnlyWhereJudged(LockCase):
    """Regressions guarded: an unreadable `acceptance` block leaving
    acceptance files unguarded without a word, and the same block failing
    commits that never needed it."""

    def test_a_malformed_acceptance_block_is_refused_for_a_preserve_task_in_flight(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.preserve_stage(REFACTOR)
            repo.write(".gates.yaml", manifest(ACCEPTANCE_MALFORMED))
            v = repo.gates("validate", cwd=repo.lane)
            messages = [x[x.index("acceptance"):].strip() for x in combined(v).splitlines()
                        if "acceptance" in x]
            self.assertNotEqual(v.returncode, 0, combined(v))
            self.assertTrue(messages, combined(v))
            self.assertRefused(repo.check(), "2.1", *messages)

    def test_the_same_block_does_not_affect_a_task_that_is_not_preserve(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp))
            repo.author()
            repo.red_task("1.1", {"src/widget.py": WIDGET_SRC}, commit=False)
            repo.write(".gates.yaml", manifest(ACCEPTANCE_MALFORMED))
            self.assertHolds(repo.check())


class TestTheGreenRun(LockCase):
    """Regressions guarded: a refactor committed without its gate green, on a
    tree other than the one committed, on another gate, or on a run whose
    precondition failed; and a later task's own tests caught by 2.1's rule."""

    def test_a_source_only_refactor_with_its_green_run_holds(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.preserve_stage(REFACTOR)
            self.assertHolds(repo.check())

    def test_no_green_run_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.preserve_stage(REFACTOR, green=False)
            self.assertRefused(repo.check(), "gates run unit --task 2.1")

    def test_a_green_run_on_another_tree_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.preserve_stage(REFACTOR)
            repo.write("src/parser.py", PARSER_SRC_V3)
            git(repo.lane, "add", "-A")
            self.assertRefused(repo.check(), "gates run unit --task 2.1")

    def test_a_green_run_on_another_gate_is_refused(self):
        tasks = TASKS.replace("[oracle: unit preserve]", "[oracle: integration preserve]")
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp, tasks=tasks)
            repo.preserve_stage(REFACTOR, gate="unit")
            self.assertRefused(repo.check(), "gates run integration --task 2.1")

    def test_a_precondition_failure_is_not_a_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.preserve_stage(REFACTOR, green=False)
            (repo.lane / ".no-env").write_text("")
            repo.unit_rc(0)
            r = repo.gates("run", "unit", "--task", "2.1", cwd=repo.lane)
            repo.unit_rc(1)
            (repo.lane / ".no-env").unlink()
            self.assertEqual(r.returncode, 75, combined(r))
            git(repo.lane, "add", "-A")
            self.assertRefused(repo.check(), "gates run unit --task 2.1")

    def test_checking_a_preserve_task_that_never_started(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.write("src/parser.py", PARSER_SRC_V2)
            repo.tick("2.1")
            git(repo.lane, "add", "-A")
            self.assertRefused(repo.check("--task", "2.1"), "gates task start 2.1")

    def test_a_later_task_changing_a_test_is_not_judged_by_the_preserve_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.preserve_stage(REFACTOR)
            repo.gated_commit("task 2.1", "2.1")
            repo.red_task("3.1", {"src/parser.py": PARSER_SRC_V3}, commit=False)
            self.assertHolds(repo.check())


class TestASyncOfTheTarget(LockCase):
    """Regressions guarded: a sync of the target charged to the refactor (or
    denied as it is committed), and a hand resolution or a side branch
    passed off as a sync."""

    def test_a_sync_bringing_a_target_test_edit_is_not_charged(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.start("2.1")
            repo.advance_target("tests/test_api.py", api_test(bottom="    assert put() == 2"))
            m = repo.merge_target()
            self.assertEqual(m.returncode, 0, combined(m))
            # Placing the task removed its holding file; stage that removal (git
            # will not start a merge over it staged, so after the merge starts),
            # as the loop does, so the lock judges only the sync.
            git(repo.lane, "add", "-A", ".gatedloop/authored")
            self.assertHolds(repo.check())
            commit_merge(repo)
            repo.preserve_stage(REFACTOR, start=False)
            self.assertHolds(repo.check())

    def test_a_test_both_sides_changed_and_git_merged_is_not_charged(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp))
            repo.author()
            repo.widget_task({"tests/test_api.py": api_test(top="    assert get() == 2")})
            repo.start("2.1")
            repo.advance_target("tests/test_api.py", api_test(bottom="    assert put() == 2"))
            m = repo.merge_target()
            self.assertEqual(m.returncode, 0, combined(m))
            commit_merge(repo)
            repo.preserve_stage(REFACTOR, start=False)
            self.assertHolds(repo.check())

    def test_a_conflict_resolved_in_a_test_is_charged_naming_the_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp))
            repo.author()
            repo.widget_task({"tests/test_api.py": api_test(top="    assert get() == 2")})
            repo.start("2.1")
            repo.advance_target("tests/test_api.py", api_test(top="    assert get() == 3"))
            m = repo.merge_target()
            self.assertNotEqual(m.returncode, 0, "the fixture merge was meant to conflict")
            repo.write("tests/test_api.py", api_test(top="    assert get() == 4"))
            git(repo.lane, "add", "tests/test_api.py")
            merge = commit_merge(repo)
            repo.preserve_stage(REFACTOR, start=False)
            self.assertRefused(repo.check(), "tests/test_api.py", "2.1", merge[:7])

    def test_a_side_branch_merged_during_the_task_is_charged(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.start("2.1")
            merge = repo.merge_side_branch("tests/test_api.py", api_test(bottom="    assert put() == 2"))
            repo.preserve_stage(REFACTOR, start=False)
            self.assertRefused(repo.check(), "tests/test_api.py", "2.1", merge[:7])


class TestATreeGitCannotList(LockCase):
    """Regression guarded: a commit the lock cannot read passed as one that
    changed nothing."""

    def test_an_unreadable_tree_is_refused_naming_the_task_and_the_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.start("2.1")
            repo.write("src/parser.py", PARSER_SRC_V2)
            first = repo.commit_past_hooks("refactor, part one")
            repo.write("src/parser.py", PARSER_SRC_V3)
            repo.commit_past_hooks("refactor, part two")
            repo.drop_tree(f"{first}:src")
            repo.preserve_stage({}, start=False)
            self.assertRefused(repo.check(), "2.1", first[:7])


class TestTheWalk(LockCase):
    """Regressions guarded: a refactor as the first task refused because
    nothing is committed yet, and a walk that cannot run read as "nothing
    changed" (or failing every other task's commit)."""

    def test_a_preserve_task_first_on_a_lane_with_no_commits_holds_once_green(self):
        held = {"1.1": "a refactor: every existing test stays as it is",
                "2.1": {"tests/test_widget.py": WIDGET_TEST}}
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp), tasks=FIRST_TASK_PRESERVE)
            repo.author(held, commit=False)
            repo.preserve_stage(REFACTOR, task="1.1")
            self.assertHolds(repo.check())

    def test_a_shallow_clone_refuses_a_preserve_task_and_no_other(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp))
            repo.author()
            repo.write("docs/notes.md", "notes\n")
            repo.gated_commit("notes")
            preserve = repo.clone("shallow-preserve", shallow=True)
            repo.preserve_stage(REFACTOR, cwd=preserve)
            self.assertRefused(repo.check(cwd=preserve), "2.1", "HEAD")
            other = repo.clone("shallow-other", shallow=True)
            repo.red_task("1.1", {"src/widget.py": WIDGET_SRC}, commit=False, cwd=other)
            self.assertHolds(repo.check(cwd=other))

    def test_no_resolvable_merge_target_refuses_a_preserve_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp))
            repo.author()
            repo.write("docs/notes.md", "notes\n")
            repo.gated_commit("notes")
            clone = repo.clone("no-target", target=False)
            repo.preserve_stage(REFACTOR, cwd=clone)
            self.assertRefused(repo.check(cwd=clone), "2.1", "HEAD")


if __name__ == "__main__":
    unittest.main()
