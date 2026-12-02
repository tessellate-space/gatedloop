"""The preserve rule from commits alone: `gates tests check --ref` and the
readers built on it (openspec change `preserve-oracle`, design D3 to D5).

A fresh clone holds no staged tree and no in-flight task, so `--ref` judges
each preserve task at the commit that ticks it: the test paths its commits
changed since the last commit ticking another task (a sync of the target
left out, a side branch charged), and a passing run of its gate recorded
there. A plan with no preserve task checks byte for byte as v0.13.0 did.

Real repositories (`_preserve_fixture.PreserveRepo`); the v0.13.0 shim is
read from this repository's own tags and the comparison fails loudly when it
cannot be. Stdlib only, per `zero-dep-shim`.

Run with:  python3 -m unittest discover -s tests
"""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _forge_fixture import NO_CI, PR_MODE, Forge  # noqa: E402
from _merge_fixture import combined, git  # noqa: E402
from _preserve_fixture import (  # noqa: E402
    ACCEPTANCE_FEATURES, ACCEPTANCE_MALFORMED, CHECK_SRC_V2, FEATURE, FEATURE_EDITED,
    PARSER_TEST_EDITED, PARSER_TEST_V2, PROJECT, TASKS, WIDGET_SRC, WIDGET_TEST,
    PreserveRepo, api_test, manifest, reference_shim,
)
from test_preserve_oracle_lock import REFACTOR, LockCase, after_widget, commit_merge  # noqa: E402


def refactored(repo: PreserveRepo, edits: dict, **kw) -> str:
    """Task 2.1 staged with `edits` and committed with its `ci` row: C."""
    repo.preserve_stage(edits, **kw)
    return repo.gated_commit("task 2.1", "2.1")


class TestTheTickingCommit(LockCase):
    """Regressions guarded: a refactor that edited a test (in the ticking
    commit or an earlier one of the task) or never ran its gate green,
    passing once it is only commits (issue #217)."""

    def test_a_test_changed_in_the_ticking_commit_is_refused_naming_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            c = refactored(repo, {**REFACTOR, "tests/test_parser.py": PARSER_TEST_EDITED})
            self.assertRefused(repo.check_ref(), "tests/test_parser.py", "2.1", c[:7])

    def test_a_test_changed_in_an_earlier_commit_of_the_task_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.start("2.1")
            repo.write("tests/test_parser.py", PARSER_TEST_EDITED)
            repo.commit_past_hooks("the parser test, by the way")
            refactored(repo, REFACTOR, start=False)
            self.assertRefused(repo.check_ref(), "tests/test_parser.py", "2.1")

    def test_no_passing_run_recorded_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            c = refactored(repo, REFACTOR, green=False)
            self.assertRefused(repo.check_ref(), "unit", "2.1", c[:7])

    def test_a_clean_refactor_holds_in_a_fresh_clone(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            refactored(repo, REFACTOR)
            clone = repo.clone("fresh")
            self.assertHolds(repo.check_ref(cwd=clone))


class TestWhatIsNotJudged(LockCase):
    """Regressions guarded: the rule reaching a task not yet ticked, a task
    ticked before the walk's seed, a later task's rewrite, or a sync."""

    def test_an_unticked_preserve_task_is_not_judged(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.start("2.1")
            repo.write("tests/test_parser.py", PARSER_TEST_EDITED)
            repo.commit_past_hooks("work in progress")
            self.assertHolds(repo.check_ref())

    def test_a_preserve_task_already_ticked_at_the_seed_is_not_judged(self):
        held = {"1.1": {"tests/test_widget.py": WIDGET_TEST},
                "2.1": "a refactor: every existing test stays as it is",
                "3.1": {"src/checks/ParserCheck.java": CHECK_SRC_V2,
                        "tests/test_parser.py": PARSER_TEST_V2}}
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp), tasks=TASKS.replace("- [ ] 2.1", "- [x] 2.1"))
            repo.author(held)
            repo.widget_task({"tests/test_api.py": api_test(top="    assert get() == 2")})
            self.assertHolds(repo.check_ref())

    def test_a_later_task_rewriting_a_test_is_not_charged_to_the_refactor(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            refactored(repo, REFACTOR)
            repo.red_task("3.1", {})
            self.assertHolds(repo.check_ref())

    def test_a_sync_between_the_seed_and_the_ticking_commit_is_not_charged(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.start("2.1")
            repo.advance_target("tests/test_api.py", api_test(bottom="    assert put() == 2"))
            m = repo.merge_target()
            self.assertEqual(m.returncode, 0, combined(m))
            commit_merge(repo)
            refactored(repo, REFACTOR, start=False)
            self.assertHolds(repo.check_ref())

    def test_a_side_branch_merged_during_the_task_is_charged_naming_the_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = after_widget(tmp)
            repo.start("2.1")
            merge = repo.merge_side_branch("tests/test_api.py", api_test(bottom="    assert put() == 2"))
            refactored(repo, REFACTOR, start=False)
            self.assertRefused(repo.check_ref(), "tests/test_api.py", "2.1", merge[:7])


class TestTheReaders(LockCase):
    """Regression guarded: a check that refuses on its own while the push
    check, the tests marker or the merge -- each a reader of `--ref` --
    lets the same commit through."""

    def test_every_reader_refuses_an_acceptance_file_changed_by_the_refactor(self):
        rel = "features/login.feature"
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp), files={**PROJECT, rel: FEATURE},
                                manifest_extra=ACCEPTANCE_FEATURES + PR_MODE)
            forge = Forge(Path(tmp) / "forge.json").install(repo.bin)
            repo.author()
            repo.widget_task()
            c = refactored(repo, {**REFACTOR, rel: FEATURE_EDITED})

            self.assertRefused(repo.check_ref(), rel, "2.1", c[:7])
            self.assertRefused(repo.gates("discipline", "check-push", c, cwd=repo.lane, **NO_CI),
                               rel, "2.1")

            marker = repo.gates("marker", "publish", "tests", "--sha", c, cwd=repo.lane, **NO_CI)
            posted = forge.statuses(c)
            self.assertFalse(any(s["state"] == "success" for s in posted),
                             f"a tests marker passed: {posted} {combined(marker)}")
            self.assertTrue(marker.returncode != 0 or any(s["state"] == "failure" for s in posted),
                            combined(marker))

            repo.prove_head(live_check=False)
            main_before = repo.origin_main()
            self.assertRefused(repo.merge(cwd=repo.lane, **NO_CI), rel, "2.1")
            self.assertEqual(repo.origin_main(), main_before)


class TestAWalkThatCannotRun(LockCase):
    """Regression guarded: a missing history read as "nothing changed" when a
    preserve task is ticked, or failing a plan where none is."""

    def _ticked_lane(self, tmp) -> PreserveRepo:
        repo = after_widget(tmp)
        refactored(repo, REFACTOR)
        return repo

    def test_a_shallow_clone_refuses_naming_the_task_and_the_ref(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._ticked_lane(tmp)
            clone = repo.clone("shallow", shallow=True)
            self.assertRefused(repo.check_ref("HEAD", cwd=clone), "2.1", "HEAD")

    def test_a_shallow_clone_holds_while_the_preserve_task_is_unticked(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp))
            repo.author()
            repo.write("docs/notes.md", "notes\n")
            repo.gated_commit("notes")
            clone = repo.clone("shallow", shallow=True)
            self.assertHolds(repo.check_ref("HEAD", cwd=clone))

    def test_no_merge_target_refuses_naming_the_task_and_the_ref(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._ticked_lane(tmp)
            clone = repo.clone("no-target", target=False)
            self.assertRefused(repo.check_ref("HEAD", cwd=clone), "2.1", "HEAD")


NO_PRESERVE_PLAN = """\
## 1. Widget

- [ ] 1.1 Add the widget in `src/widget.py` [oracle: unit]
- [ ] 1.2 Document the widget [oracle: none]
"""
NO_PRESERVE_HELD = {"1.1": {"tests/test_widget.py": WIDGET_TEST},
                    "1.2": "documentation only"}


class TestAPlanWithNoPreserveTask(unittest.TestCase):
    """Regression guarded: the upgrade changing what `--ref` says (or exits)
    for a plan that never used the modifier."""

    @classmethod
    def setUpClass(cls):
        cls._ref_dir = tempfile.mkdtemp()
        cls.reference = reference_shim(Path(cls._ref_dir))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls._ref_dir, ignore_errors=True)

    def _repo(self, tmp) -> PreserveRepo:
        repo = PreserveRepo(Path(tmp), tasks=NO_PRESERVE_PLAN)
        repo.author(NO_PRESERVE_HELD)
        return repo

    def _same_as_reference(self, repo: PreserveRepo):
        now = repo.check_ref()
        old = subprocess.run([sys.executable, str(self.reference), "tests", "check", "--ref", "HEAD"],
                             cwd=repo.lane, capture_output=True, text=True, env=repo.env())
        self.assertEqual((now.returncode, now.stdout, now.stderr),
                         (old.returncode, old.stdout, old.stderr))
        return now

    def test_a_passing_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(tmp)
            repo.widget_task()
            self._same_as_reference(repo)

    def test_a_placed_test_edited_past_the_hooks(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(tmp)
            repo.widget_task()
            repo.write("tests/test_widget.py", WIDGET_TEST + "\n\ndef test_more():\n    pass\n")
            repo.commit_past_hooks("loosen the widget test")
            r = self._same_as_reference(repo)
            self.assertNotEqual(r.returncode, 0, combined(r))

    def test_a_halt_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(tmp)
            repo.start("1.1")
            repo.must("halt", "record", "weak-spec", "--task", "1.1",
                      "--detail", "the spec says nothing of an empty widget")
            repo.commit_past_hooks("halt 1.1")
            self._same_as_reference(repo)

    def test_a_malformed_acceptance_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._repo(tmp)
            repo.widget_task({"src/widget.py": WIDGET_SRC})
            repo.write(".gates.yaml", manifest(ACCEPTANCE_MALFORMED))
            self._same_as_reference(repo)
            repo.must("task", "start", "1.2")
            repo.write("docs/widget.md", "The widget.\n")
            repo.tick("1.2")
            git(repo.lane, "add", "docs/widget.md", "openspec")
            r = repo.check()
            self.assertEqual(r.returncode, 0, combined(r))


if __name__ == "__main__":
    unittest.main()
