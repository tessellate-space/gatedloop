"""The round digest and the preflight digests read what checkers read
(change `plan-amendment-staleness`, D1).

A task's block (the lines indented under its task line) and the change's
supporting files (what git's index lists in the change directory beyond the
plan's own artifacts) enter `tasks_sha` and the per-task preflight digests;
the approval digest does not move. The block parser is a pure function and
is tested at its seam; everything else runs the shim on real repositories,
because the digests are read from git's index, the working tree and the
store, and the stale set is what `gates tests brief --preflight` prints.
"""

from __future__ import annotations

import hashlib
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _preflight_fixture import PreflightRepo, git, write  # noqa: E402
from _staleness_fixture import (  # noqa: E402
    RUN_MANIFEST,
    approval_sha,
    commit,
    out,
    preflight_sets,
    shim,
    tasks_sha,
)

BLOCK_TASKS = """\
# Tasks

## 1. Widget

- [ ] 1.1 Add the widget in `src/widget.py` [oracle: unit]
  - [ ] the test asserts A
  - [ ] the test asserts B
- [ ] 2.1 Add the sprocket in `src/sprocket.py` [oracle: unit]
  - [ ] the test asserts C
- [ ] 3.1 Document it in `docs/widget.md` [oracle: none]
"""

ALL = {"1.1", "2.1", "3.1"}
FEATURE = "features/login.feature"


def blocks(text: str) -> dict:
    return shim()._task_blocks_text(text)


class TaskBlocksTextTest(unittest.TestCase):
    """`_task_blocks_text`: the lines indented under each task line."""

    def test_nested_sub_bullets_belong_to_the_task(self):
        text = ("- [ ] 1.1 Do it [oracle: unit]\n"
                "  - [ ] asserts A\n"
                "    - [x] a nested detail\n"
                "- [ ] 1.2 Other [oracle: unit]\n")
        self.assertEqual(blocks(text)["1.1"], ["- [ ] asserts A", "- [ ] a nested detail"])

    def test_an_indented_continuation_line_belongs_to_the_block(self):
        text = ("- [ ] 1.1 Do it, and the sentence\n"
                "  wraps onto a second line\n"
                "- [ ] 1.2 Other\n")
        self.assertEqual(blocks(text)["1.1"], ["wraps onto a second line"])

    def test_a_blank_line_inside_a_block_does_not_end_it(self):
        text = ("- [ ] 1.1 Do it\n"
                "  - first\n"
                "\n"
                "  - second\n"
                "- [ ] 1.2 Other\n")
        self.assertEqual(blocks(text)["1.1"], ["- first", "- second"])

    def test_a_heading_ends_the_block(self):
        text = ("## 1. One\n\n"
                "- [ ] 1.1 Do it\n"
                "  - under the task\n"
                "## 2. Two\n"
                "  - under the heading\n")
        self.assertEqual(blocks(text)["1.1"], ["- under the task"])

    def test_a_sibling_task_ends_the_block(self):
        b = blocks("- [ ] 1.1 Do it\n"
                   "  - one\n"
                   "- [ ] 1.2 Other\n"
                   "  - two\n")
        self.assertEqual((b["1.1"], b["1.2"]), (["- one"], ["- two"]))

    def test_a_ticked_checkbox_and_its_spacing_are_normalised(self):
        cases = [
            ("- [x] A", "- [ ] A"),
            ("* [X] A", "* [ ] A"),
            ("1. [x] A", "1. [ ] A"),
            ("-   [ ] A", "- [ ] A"),
            ("-   [x] A", "- [ ] A"),
        ]
        for line, expected in cases:
            with self.subTest(line=line):
                text = f"- [ ] 1.1 Do it\n  {line}\n"
                self.assertEqual(blocks(text)["1.1"], [expected])


class _Repo(unittest.TestCase):
    """A plan with blocks under two tasks and a staged feature file, whose
    every task is authored in the store with a clean dry run."""

    manifest = RUN_MANIFEST

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = PreflightRepo(Path(self._tmp.name) / "r", tasks=BLOCK_TASKS,
                                  manifest=self.manifest)
        write(self.repo.change_dir, FEATURE, "Feature: login\n  Scenario: a user logs in\n")
        commit(self.repo, "add the feature file")

    def tasks_path(self) -> str:
        return f"{self.repo.rel_dir}/tasks.md"

    def author_all(self):
        r = self.repo
        r.hold("1.1", "tests/test_widget.py.authored", "def test_widget():\n    assert False\n")
        r.hold("2.1", "tests/test_sprocket.py.authored", "def test_sprocket():\n    assert False\n")
        r.hold("3.1", "NO-TESTS", "documentation only\n")
        d = r.gates("tests", "handoff", r.change, "--dry-run")
        self.assertEqual(d.returncode, 0, out(d))
        self.assertEqual(preflight_sets(r), (set(), ALL))


class StalenessTest(_Repo):

    def test_a_sub_bullet_edit_moves_tasks_sha_and_stales_only_its_task(self):
        self.author_all()
        before = tasks_sha(self.repo)
        self.repo.edit(self.tasks_path(), "the test asserts C", "the test asserts D")
        self.assertNotEqual(tasks_sha(self.repo), before)
        self.assertEqual(preflight_sets(self.repo), ({"2.1"}, {"1.1", "3.1"}))

    def test_a_feature_file_edit_moves_tasks_sha_and_stales_every_task(self):
        self.author_all()
        before = tasks_sha(self.repo)
        self.repo.edit(f"{self.repo.rel_dir}/{FEATURE}", "a user logs in", "a user logs out")
        self.assertNotEqual(tasks_sha(self.repo), before)
        self.assertEqual(preflight_sets(self.repo), (ALL, set()))

    def test_a_tick_or_a_reindent_moves_neither(self):
        self.author_all()
        before = tasks_sha(self.repo)
        original = (self.repo.root / self.tasks_path()).read_text()
        edits = [
            ("  - [ ] the test asserts A", "  - [x] the test asserts A"),
            ("  - [ ] the test asserts B", "      -   [ ] the test asserts B"),
        ]
        for old, new in edits:
            with self.subTest(edit=new):
                self.repo.set_tasks(original.replace(old, new, 1))
                self.assertEqual(tasks_sha(self.repo), before)
                self.assertEqual(preflight_sets(self.repo), (set(), ALL))
        self.repo.set_tasks(original)

    def test_dot_named_untracked_and_ignored_files_move_neither(self):
        self.author_all()
        before = tasks_sha(self.repo)
        d = self.repo.change_dir
        write(d, ".draft/notes.md", "a dot-named directory\n")
        write(d, ".scratch.md", "a dot-named file\n")
        git(self.repo.root, "add", "-f", "--", str(d / ".draft" / "notes.md"),
            str(d / ".scratch.md"))
        write(d, "notes.md", "untracked\n")
        write(self.repo.root, ".gitignore", f"{self.repo.rel_dir}/ignored.txt\n")
        write(d, "ignored.txt", "ignored\n")
        self.assertEqual(tasks_sha(self.repo), before)
        self.assertEqual(preflight_sets(self.repo), (set(), ALL))

    def test_an_untracked_file_once_staged_moves_both(self):
        self.author_all()
        before = tasks_sha(self.repo)
        p = write(self.repo.change_dir, "notes.md", "now part of the plan\n")
        git(self.repo.root, "add", "--", str(p))
        self.assertNotEqual(tasks_sha(self.repo), before)
        self.assertEqual(preflight_sets(self.repo), (ALL, set()))


class RoundDigestTest(_Repo):

    def test_gates_plan_record_refuses_after_a_sub_bullet_edit(self):
        r = self.repo
        c = r.gates("plan", "classify", r.change, "--unavailable", "timeout")
        self.assertEqual(c.returncode, 0, out(c))
        rnd = r.gates("plan", "round", r.change, "--tier", "full")
        self.assertEqual(rnd.returncode, 0, out(rnd))
        r.edit(self.tasks_path(), "the test asserts A", "the test asserts Z")
        rec = r.gates("plan", "record", r.change, "--checker",
                      "lens:gatedloop.implementability", "--verdict", "clean")
        self.assertEqual(rec.returncode, 1, out(rec))
        self.assertFalse([x for x in r.rows() if x.get("checker") == "lens:gatedloop.implementability"])

    def test_the_approval_digest_ignores_sub_bullets_and_supporting_files(self):
        before = approval_sha(self.repo)
        self.repo.edit(self.tasks_path(), "the test asserts A", "the test asserts Z")
        self.repo.edit(f"{self.repo.rel_dir}/{FEATURE}", "a user logs in", "a user logs out")
        self.assertEqual(approval_sha(self.repo), before)


def line_only_sha(text: str) -> str:
    """`tasks_sha` as it was before blocks and supporting files counted: each
    task line from its id on, newline-terminated."""
    h = hashlib.sha256()
    for line in text.splitlines():
        m = re.match(r"^\s*[-*]\s+\[[ xX]\]\s+(\d+(?:\.\d+)+\s.*)$", line)
        if m:
            h.update((m.group(1) + "\n").encode())
    return h.hexdigest()


class UnchangedDigestTest(unittest.TestCase):

    def test_a_plan_without_blocks_or_supporting_files_keeps_its_tasks_sha(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreflightRepo(Path(tmp) / "r")
            text = (repo.change_dir / "tasks.md").read_text()
            self.assertEqual(tasks_sha(repo), line_only_sha(text))


if __name__ == "__main__":
    unittest.main()
