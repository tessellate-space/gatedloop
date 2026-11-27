"""A sync of the merge target is not implementation, and placement holds a
task's held tests to its current tag (change `sync-merge-lock`, task 1.1,
design D1-D4).

Two behaviours, both observed on real git in temporary repositories driven
through the shim, because the lock reads git's index and `MERGE_HEAD`, which
only a real repository has:

- `SyncOfTheTargetTest` (task 1.1): while `git merge --no-commit` of the merge
  target is in progress, `gates tests check` does not read the merge's own
  result as implementing the current, unplaced task. Anything else staged
  still does.

`LockRepo` (a bare `origin`, a lane worktree, the loop's own steps) is the
fixture. Stdlib only, per `zero-dep-shim`. Run with:
python3 -m unittest discover -s tests
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _lock_fixture
from _lock_fixture import TEST_REL, TEST_V1, TEST_V2, LockRepo
from _merge_fixture import CHANGE, combined, git

TASKS_REL = f"openspec/changes/{CHANGE}/tasks.md"
OTHER_REL = "tests/test_other.py"
OTHER_V1 = "def test_other():\n    assert other() == 3\n"
NOT_PLACED = "its authored tests are not placed"


def tasks_md(*lines: str) -> str:
    return "## 1. Do it\n\n" + "\n".join(lines) + "\n"


THREE_TASKS = tasks_md(
    "- [ ] 1.1 Add the thing",
    "- [ ] 1.2 Extend the thing",
    "- [ ] 1.3 Document it",
)


def plan(repo: LockRepo, tasks: str, files: dict | None = None) -> None:
    """Land the plan (and any pre-existing project file) on `main` and push it,
    before the change branch is cut."""
    p = repo.primary
    for rel, content in {TASKS_REL: tasks, **(files or {})}.items():
        f = p / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content)
    repo.approve_plan()
    git(p, "add", "-A")
    git(p, "commit", "-q", "-m", "plan: amended")
    git(p, "push", "-q", "origin", "HEAD:main")


def target_commit(repo: LockRepo, files: dict, subject: str = "upstream change") -> None:
    """Another integrator lands a commit on origin's main; a `None` content
    deletes the file. The lane then fetches it."""
    other = repo.other
    git(other, "pull", "-q", "--ff-only", "origin", "main")
    for rel, content in files.items():
        f = other / rel
        if content is None:
            f.unlink()
        else:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(content)
    git(other, "add", "-A")
    git(other, "commit", "-q", "-m", subject)
    git(other, "push", "-q", "origin", "HEAD:main")
    git(repo.lane, "fetch", "-q", "origin")


def tick(repo: LockRepo, task: str) -> None:
    f = repo.lane / TASKS_REL
    f.write_text(f.read_text().replace(f"- [ ] {task} ", f"- [x] {task} "))


def done(repo: LockRepo, task: str, extra: dict | None = None) -> str:
    """One task the loop's way: place, red, implement, tick, gated commit."""
    repo.place(task)
    repo.red(task)
    repo.write(f"src/task_{task.replace('.', '_')}.txt", f"task {task}\n")
    for rel, content in (extra or {}).items():
        repo.write(rel, content)
    tick(repo, task)
    return repo.gated_commit(f"task {task}", task)


class SyncOfTheTargetTest(unittest.TestCase):
    """A branch whose task 1.1 is done and whose task 1.2 is started and not
    placed, syncing a target that moved."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = LockRepo(Path(self._tmp.name))
        plan(self.repo, THREE_TASKS, {"obsolete.txt": "obsolete\n"})
        self.repo.start_change(lane=True)
        self.repo.author()
        done(self.repo, "1.1", {"shared.txt": "ONE\ntwo\nthree\n"})
        self.repo.must("task", "start", "1.2")

    def tearDown(self):
        self._tmp.cleanup()

    # ---- helpers ---------------------------------------------------------

    def sync(self, *refs: str) -> None:
        """`git merge --no-commit` of the target, the loop's own step. A
        conflict is expected in some tests and is left for the test."""
        git(self.repo.lane, "merge", "--no-commit", "--no-ff", *(refs or ("origin/main",)), check=False)

    def check(self):
        return self.repo.gates("tests", "check", cwd=self.repo.lane)

    def assert_passes(self, r):
        self.assertEqual(r.returncode, 0, combined(r))

    def assert_refused_unplaced(self, r, task: str = "1.2"):
        self.assertEqual(r.returncode, 1, combined(r))
        self.assertIn(
            f"task {task}: {NOT_PLACED} — run `gates tests place {task}` and a red "
            f"`gates run unit --task {task}` before implementing it",
            r.stderr,
        )

    # ---- the exemption ---------------------------------------------------

    def test_a_sync_at_a_task_boundary_with_the_next_task_unplaced(self):
        """Fails if a clean sync of the target is read as implementing task 1.2
        (#221): the lane could then never commit its documented sync."""
        target_commit(self.repo, {"upstream.txt": "from the target\n"})
        self.sync()

        self.assert_passes(self.check())

    def test_the_sync_commit_passes_a_gated_commit(self):
        """Fails if the merge commit cannot be made: the check refuses the
        staged sync, so the gated commit is never reached."""
        target_commit(self.repo, {"upstream.txt": "from the target\n"})
        self.sync()
        self.assert_passes(self.check())

        merge = self.repo.gated_commit("sync the target")

        parents = git(self.repo.lane, "rev-list", "--parents", "-n", "1", merge).split()
        self.assertEqual(len(parents), 3, "the commit is a merge of two parents")
        self.assertEqual((self.repo.lane / "upstream.txt").read_text(), "from the target\n")

    def test_both_sides_changed_tasks_md(self):
        """Fails if the change's tasks.md, resolved as the target's file with
        the branch's ticks, counts as implementing: it equals neither side."""
        amended = tasks_md(
            "- [ ] 1.1 Add the thing",
            "- [ ] 1.2 Extend the thing, twice",
            "- [ ] 1.3 Document it",
        )
        target_commit(self.repo, {TASKS_REL: amended})
        self.sync()
        (self.repo.lane / TASKS_REL).write_text(amended.replace("- [ ] 1.1 ", "- [x] 1.1 "))
        git(self.repo.lane, "add", TASKS_REL)

        self.assert_passes(self.check())

    def test_both_sides_changed_a_file_without_conflict(self):
        """Fails if git's automatic merge of a file both sides changed counts as
        implementing: it equals neither the branch's nor the target's blob."""
        target_commit(self.repo, {"shared.txt": "one\ntwo\nTHREE\n"})
        self.sync()

        self.assertEqual((self.repo.lane / "shared.txt").read_text(), "ONE\ntwo\nTHREE\n")
        self.assert_passes(self.check())

    def test_a_deletion_the_target_brought(self):
        """Fails if a path absent after the sync (deleted by the target) counts
        as implementing, because it has no blob to equal."""
        target_commit(self.repo, {"obsolete.txt": None})
        self.sync()

        self.assertFalse((self.repo.lane / "obsolete.txt").exists())
        self.assert_passes(self.check())

    # ---- everything else still implements --------------------------------

    def test_implementation_staged_inside_the_sync(self):
        """Fails if a staged project file that equals neither side nor their
        automatic merge rides through because a merge is in progress."""
        target_commit(self.repo, {"upstream.txt": "from the target\n"})
        self.sync()
        self.repo.write("upstream.txt", "from the target\nand task 1.2's code\n")
        git(self.repo.lane, "add", "-A")

        self.assert_refused_unplaced(self.check())

    def test_a_staged_sync_carrying_an_extra_project_edit(self):
        """Fails if one project edit added to an otherwise exempt sync commit
        is excused: the message must be the unchanged refusal."""
        target_commit(self.repo, {"upstream.txt": "from the target\n"})
        self.sync()
        self.repo.write("src/task_1_2.txt", "task 1.2\n")
        git(self.repo.lane, "add", "-A")

        self.assert_refused_unplaced(self.check())

    def test_a_conflict_resolved_by_hand(self):
        """Fails if a hand resolution of a conflicted project file is excused:
        it equals neither side nor the conflict-marked automatic merge."""
        target_commit(self.repo, {"shared.txt": "uno\ntwo\nthree\n"})
        self.sync()
        self.repo.write("shared.txt", "ONE and uno\ntwo\nthree\n")
        git(self.repo.lane, "add", "shared.txt")

        self.assert_refused_unplaced(self.check())

    def test_a_merge_of_a_ref_the_target_does_not_contain(self):
        """Fails if any in-progress merge is exempt: a side branch's commit is
        not reachable from the merge target, so its content is the lane's to
        answer for."""
        side = self.repo.tmp / "side"
        git(self.repo.primary, "worktree", "add", "-q", "-b", "side", str(side), "main")
        (side / "side.txt").write_text("not on the target\n")
        git(side, "add", "-A")
        git(side, "commit", "-q", "-m", "a side branch")
        self.sync("side")

        self.assertEqual((self.repo.lane / "side.txt").read_text(), "not on the target\n")
        self.assert_refused_unplaced(self.check())

    def test_an_octopus_merge(self):
        """Fails if a merge of two commits, each reachable from the target, is
        exempt: only a single incoming commit qualifies."""
        other = self.repo.other
        git(other, "pull", "-q", "--ff-only", "origin", "main")
        tips = []
        for name in ("b1", "b2"):
            git(other, "checkout", "-q", "-b", name, "main")
            (other / f"{name}.txt").write_text(f"{name}\n")
            git(other, "add", "-A")
            git(other, "commit", "-q", "-m", name)
            tips.append(git(other, "rev-parse", "HEAD"))
        git(other, "checkout", "-q", "main")
        git(other, "merge", "-q", "--no-ff", "-m", "both", "b1", "b2")
        git(other, "push", "-q", "origin", "HEAD:main")
        git(self.repo.lane, "fetch", "-q", "origin")
        self.sync(*tips)

        merge_head = Path(git(self.repo.lane, "rev-parse", "--git-path", "MERGE_HEAD"))
        if not merge_head.is_absolute():
            merge_head = self.repo.lane / merge_head
        self.assertEqual(len(merge_head.read_text().split()), 2, "an octopus merge is in progress")
        self.assert_refused_unplaced(self.check())

    def test_no_resolvable_merge_target(self):
        """Fails if a sync is exempt when the merge target cannot be resolved:
        with no `origin/HEAD` and no local main or master there is nothing the
        incoming commit can be proven reachable from."""
        target_commit(self.repo, {"upstream.txt": "from the target\n"})
        git(self.repo.lane, "symbolic-ref", "--delete", "refs/remotes/origin/HEAD")
        git(self.repo.primary, "branch", "-m", "main", "trunk")
        self.sync()

        self.assertEqual((self.repo.lane / "upstream.txt").read_text(), "from the target\n")
        self.assert_refused_unplaced(self.check())


class SyncDroppedATaskTest(unittest.TestCase):
    """Four tasks, 1.1 to 1.3 with authored tests and 1.4 behaviour-free. The
    branch ticks 1.1 and 1.2 and starts 1.3, unplaced."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = LockRepo(Path(self._tmp.name))
        plan(self.repo, tasks_md(
            "- [ ] 1.1 Add the thing",
            "- [ ] 1.2 Extend the thing",
            "- [ ] 1.3 Add the other thing",
            "- [ ] 1.4 Document it",
        ))
        self.repo.start_change(lane=True)
        authored = {
            "1.1": {TEST_REL: TEST_V1},
            "1.2": {TEST_REL: TEST_V2},
            "1.3": {OTHER_REL: OTHER_V1},
        }
        with mock.patch.dict(_lock_fixture.AUTHORED, authored, clear=True), \
                mock.patch.dict(_lock_fixture.BEHAVIOUR_FREE, {"1.4": "docs only"}, clear=True):
            self.repo.author()
        done(self.repo, "1.1")
        done(self.repo, "1.2")
        self.repo.must("task", "start", "1.3")

    def tearDown(self):
        self._tmp.cleanup()

    def test_the_target_dropped_a_task_the_branch_completed(self):
        """Fails if tasks.md resolved as the target's file with the branch's
        remaining ticks is excused although the target no longer has task 1.1,
        which the branch ticked: a dropped completed task is a plan problem,
        not a sync, so the staged file counts as implementing."""
        amended = tasks_md(
            "- [ ] 1.2 Extend the thing",
            "- [ ] 1.3 Add the other thing",
            "- [ ] 1.4 Document it",
        )
        target_commit(self.repo, {TASKS_REL: amended})
        git(self.repo.lane, "merge", "--no-commit", "--no-ff", "origin/main", check=False)
        (self.repo.lane / TASKS_REL).write_text(amended.replace("- [ ] 1.2 ", "- [x] 1.2 "))
        git(self.repo.lane, "add", TASKS_REL)

        r = self.repo.gates("tests", "check", cwd=self.repo.lane)

        self.assertEqual(r.returncode, 1, combined(r))
        self.assertIn(f"task 1.3: {NOT_PLACED}", r.stderr)


if __name__ == "__main__":
    unittest.main()
