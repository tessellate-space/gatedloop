"""Tests for change `lock-after-merge`: the authored-test lock ends where a
change's implementation reaches the merge target (design D1-D3).

A change is merged as of commit S when the change's ledger in the merge-base
of S and the merge target carries a `tests-handoff` row. Which merge target
resolves, what the merge-base is, and whether a shallow clone can reach it
are git's answers, so every case here builds real repositories (a bare
`origin`, lane worktrees, clones shaped like a CI checkout) on
`_lock_fixture.LockRepo` and reads them through the shim. No cheaper layer
can observe a merge-base.

The merged change is the shape that fails today (design, Context): a test
defect at a task the branch had completed, its tests re-handed off,
re-placed and run green, then squash-merged onto `main` with its ledger and
not archived. On the branch that history passes; at the squash the
completion walk is empty and the reopen reads as a task in flight.

The `unit` gate is `_preserve_fixture`'s: it reads its exit status from the
untracked `.unit-rc`, so one lane records both the red run of a placement and
the green run of a reopen. Its manifest, exclude entry and switch are reused
from there, never copied.

Stdlib only, per `zero-dep-shim`.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from _approved_plan import approval_sha, write_approved_plan
from _forge_fixture import NO_CI, PR_MODE, Forge
from _lock_fixture import TEST_REL, LockRepo
from _lock_parity_fixture import (
    NO_MERGE_BASE,
    NO_TARGET,
    REVISED,
    defect_at,
    done,
    forge_clone,
    hold,
    plan,
    target_commit,
)
from _merge_fixture import CHANGE, LEDGER_REL, MergeRepo, combined, git
from _preserve_fixture import PreserveRepo, manifest
from _send_backs_fixture import append_row

OTHER = "other-thing"
OTHER_TASKS_REL = f"openspec/changes/{OTHER}/tasks.md"
OTHER_TEST_REL = "tests/test_other_thing.py"
OTHER_TEST = "def test_other_thing():\n    assert other_thing() == 1\n"

EDITED = "# a locked test, edited past the commit hooks\n"
STATUS = "gatedloop/tests"


class MergedRepo(LockRepo):
    """`LockRepo` on `_preserve_fixture`'s manifest (its `unit` reads
    `.unit-rc`, ignored through the common `info/exclude`, so every worktree
    ignores it), in pull-request mode, with the fake forge's `gh` on the
    shim's PATH. The `.unit-rc` switch, the recorded run, the gated commit
    and the start-and-place step are `PreserveRepo`'s own methods, each
    taking the worktree as `cwd`."""

    unit_rc = PreserveRepo.unit_rc
    run_gate = PreserveRepo.run_gate
    gated_commit = PreserveRepo.gated_commit
    start = PreserveRepo.start

    def __init__(self, tmp: Path):
        MergeRepo.__init__(self, tmp, manifest=manifest(PR_MODE))
        PreserveRepo._exclude(self.primary)
        self.forge = Forge(self.tmp / "forge.json").install(self.bin)


def reopened_lane(repo: MergedRepo) -> str:
    """Change `add-thing` on its lane: authored, 1.1 done, then a test defect
    at the completed 1.1, its tests re-handed off, re-placed and run green
    against the committed code. Returns the head, which the lock passes."""
    repo.start_change(lane=True)
    repo.unit_rc(1)
    repo.author()
    done(repo, "1.1")
    defect_at(repo, "1.1")
    hold(repo, "1.1", TEST_REL, REVISED)
    repo.must("tests", "handoff", CHANGE, "--task", "1.1")
    repo.gated_commit("re-author tests: 1.1")
    repo.place("1.1")
    repo.run_gate("1.1", passing=True)
    head = repo.gated_commit("task 1.1 reopened: re-placed tests green", "1.1")
    on_branch = repo.check_ref(head, "--change", CHANGE)
    if on_branch.returncode != 0:
        raise AssertionError(f"fixture lane head does not pass the lock: {combined(on_branch)}")
    return head


def edited_before_squash(repo: MergedRepo, head: str) -> str:
    """A change-branch commit past `head` that edits the placed test, kept
    under a tag; the lane goes back to `head` so the squash does not carry it."""
    edited = repo.edit_past_the_hooks(TEST_REL, EDITED)
    git(repo.lane, "tag", "edited-before-squash", edited)
    git(repo.lane, "reset", "-q", "--hard", head)
    return edited


def plan_with_its_rows(repo: MergedRepo) -> None:
    """Land the plan on `main` as a plan pull request does: the approved plan
    and the change's plan-loop rows (a `plan-round`, then a clean
    `plan-review`), never a handoff (design D1). The branch later appends to
    the same ledger file, so these rows stay its first lines."""
    plan(repo)
    p = repo.primary
    sha = approval_sha(p, CHANGE)
    append_row(p, CHANGE, gate="plan-round", loop=1, round=1, tier="full", plan_sha=sha)
    append_row(p, CHANGE, gate="plan-review", loop=1, round=1, checker="test-author",
               verdict="clean", plan_sha=sha)
    git(p, "add", "-A")
    git(p, "commit", "-q", "-m", f"plan rows: {CHANGE}")
    git(p, "push", "-q", "origin", "HEAD:main")


def squash_onto_main(repo: MergedRepo) -> str:
    """Squash the change branch onto `main` with its ledger, unarchived, and
    push it, as the forge's squash of the change's pull request would."""
    p = repo.primary
    git(p, "merge", "-q", "--squash", CHANGE)
    git(p, "commit", "-q", "-m", f"{CHANGE} (#1)")
    git(p, "push", "-q", "origin", "HEAD:main")
    git(repo.lane, "fetch", "-q", "origin")
    return git(p, "rev-parse", "HEAD")


def land_other_plan(repo: MergedRepo) -> None:
    p = repo.primary
    write_approved_plan(p, OTHER)
    git(p, "add", "-A")
    git(p, "commit", "-q", "-m", f"plan: {OTHER}")
    git(p, "push", "-q", "origin", "HEAD:main")


def other_lane(repo: MergedRepo) -> Path:
    """Change `other-thing` on its own lane, cut from `main` before the
    squash: authored, placed, run red, implemented and ticked."""
    lane = repo.tmp / "lane-other"
    git(repo.primary, "worktree", "add", "-q", "-b", OTHER, str(lane), "main")
    repo.unit_rc(1, lane)
    held = lane / ".gatedloop" / "authored" / OTHER / "1.1" / f"{OTHER_TEST_REL}.authored"
    held.parent.mkdir(parents=True, exist_ok=True)
    held.write_text(OTHER_TEST)
    repo.must("tests", "handoff", OTHER, cwd=lane)
    repo.gated_commit(f"author tests: {OTHER}", cwd=lane)
    repo.start("1.1", cwd=lane)
    repo.run_gate("1.1", passing=False, cwd=lane)
    (lane / "src").mkdir(exist_ok=True)
    (lane / "src" / "other_thing.txt").write_text("other thing\n")
    tasks = lane / OTHER_TASKS_REL
    tasks.write_text(tasks.read_text().replace("- [ ] 1.1 ", "- [x] 1.1 "))
    repo.gated_commit("task 1.1", "1.1", cwd=lane)
    return lane


def sync_and_push(repo: MergedRepo, lane: Path) -> str:
    """Merge the target into the pull request's branch, push its head."""
    git(lane, "fetch", "-q", "origin")
    git(lane, "merge", "-q", "--no-edit", "origin/main")
    return push_other(lane)


def push_other(lane: Path) -> str:
    git(lane, "push", "-q", "-f", "origin", f"HEAD:refs/heads/{OTHER}")
    return git(lane, "rev-parse", "HEAD")


class _Repo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = MergedRepo(Path(tmp.name))

    def assert_released(self, proc, base: str, sha: str) -> None:
        out = combined(proc)
        self.assertIn(f"'{CHANGE}' is merged into '", out)
        self.assertIn(f"as of {base[:12]}", out)
        self.assertIn(f"nothing to verify at {sha[:12]}", out)

    def assert_judged(self, proc, path: str) -> None:
        out = combined(proc)
        self.assertNotEqual(proc.returncode, 0, out)
        self.assertNotIn("is merged into", out)
        self.assertIn(path, proc.stderr or "")


class TheSquashOnTheTarget(_Repo):
    """Change `add-thing` squash-merged onto `main`, unarchived."""

    def setUp(self):
        super().setUp()
        plan_with_its_rows(self.repo)
        head = reopened_lane(self.repo)
        self.edited = edited_before_squash(self.repo, head)
        self.squash = squash_onto_main(self.repo)

    def test_the_squash_commit_passes_and_names_the_release(self):
        # fails if the lock still judges a merged change at its squash, where
        # the empty completion walk reads the reopened 1.1 as in flight and
        # asks for a red run after its re-placement
        r = self.repo.check_ref(self.squash, "--change", CHANGE, cwd=self.repo.primary)
        self.assertEqual(r.returncode, 0, combined(r))
        self.assert_released(r, base=self.squash, sha=self.squash)

    def test_publishing_on_the_squash_commit_posts_no_authored_tests(self):
        # fails if `marker publish tests` on the squash commit, where the
        # merged change is the only active change, counts it as authored and
        # judges it (a failure today)
        active = git(self.repo.primary, "ls-tree", "--name-only",
                     f"{self.squash}:openspec/changes").split()
        self.assertEqual([c for c in active if c != "archive"], [CHANGE])
        clone = forge_clone(self.repo, self.squash, name="ci-main")
        r = self.repo.gates("marker", "publish", "tests", cwd=clone, **NO_CI)
        self.assertEqual(r.returncode, 0, combined(r))
        status = self.repo.forge.latest_status(self.squash, STATUS)
        self.assertIsNotNone(status, combined(r))
        self.assertEqual(status["state"], "success", status)
        self.assertRegex(status["description"] or "", r"^tree [0-9a-f]+ \(no authored tests\)$")

    def test_a_merged_change_named_after_its_archive_passes(self):
        # fails if a change named explicitly after its merge is judged
        # against a history it no longer has, and against a placed test a
        # later commit on the target rewrote
        p = self.repo.primary
        archived = Path("openspec/changes/archive") / f"2026-12-07-{CHANGE}"
        (p / archived.parent).mkdir(parents=True, exist_ok=True)
        git(p, "mv", f"openspec/changes/{CHANGE}", str(archived))
        git(p, "commit", "-q", "-m", f"archive change: {CHANGE}")
        (p / TEST_REL).write_text(EDITED)
        git(p, "commit", "-q", "-am", "a later change rewrites the thing's tests")
        git(p, "push", "-q", "origin", "HEAD:main")
        head = git(p, "rev-parse", "HEAD")
        r = self.repo.check_ref("HEAD", "--change", CHANGE, cwd=p)
        self.assertEqual(r.returncode, 0, combined(r))
        self.assert_released(r, base=head, sha=head)

    def test_a_change_branch_commit_from_before_the_squash_is_judged(self):
        # fails if the release is read from the target's tip rather than
        # from the commit's own merge-base, passing an edit the squash never
        # carried, or from any row of the change's ledger instead of a
        # `tests-handoff` row: the merge-base holds the plan's rows only
        base = git(self.repo.primary, "merge-base", self.edited, "main")
        rows = self.repo.rows_at(base)
        self.assertTrue(rows, f"no plan rows for {CHANGE} at the merge-base {LEDGER_REL}")
        self.assertNotIn("tests-handoff", [row.get("gate") for row in rows])
        r = self.repo.check_ref(self.edited, "--change", CHANGE, cwd=self.repo.primary)
        self.assert_judged(r, TEST_REL)

    def test_no_readable_target_history_releases_nothing(self):
        # fails if a release is granted where the merge target or the
        # merge-base cannot be read, instead of the walk's refusal (D2)
        git(self.repo.primary, "push", "-q", "origin", f"{self.squash}:refs/heads/squash-point")
        target_commit(self.repo, {"later.txt": "later\n"})
        clones = {
            NO_TARGET: forge_clone(self.repo, self.squash, name="no-target", drop_target=True),
            NO_MERGE_BASE: forge_clone(self.repo, self.squash, name="shallow", shallow=True),
        }
        for cause, clone in clones.items():
            with self.subTest(cause=cause):
                r = self.repo.check_ref(self.squash, "--change", CHANGE, cwd=clone)
                out = combined(r)
                self.assertNotEqual(r.returncode, 0, out)
                self.assertNotIn("is merged into", out)
                self.assertIn(cause, out)


class APullRequestSyncedPastTheSquash(_Repo):
    """Change `other-thing`'s branch, cut before `add-thing`'s squash and
    synced with `main` after it."""

    def setUp(self):
        super().setUp()
        plan_with_its_rows(self.repo)
        land_other_plan(self.repo)
        reopened_lane(self.repo)
        self.lane = other_lane(self.repo)
        squash_onto_main(self.repo)

    def publish(self, head: str):
        clone = forge_clone(self.repo, head, name=f"ci-{head[:7]}")
        r = self.repo.gates("marker", "publish", "tests", cwd=clone, **NO_CI)
        return r, self.repo.forge.latest_status(head, STATUS)

    def test_its_own_intact_lock_publishes_success(self):
        # fails if the publisher judges the other, merged change the sync
        # brought in, whose reopen fails at any commit past its squash
        head = sync_and_push(self.repo, self.lane)
        r, status = self.publish(head)
        self.assertEqual(r.returncode, 0, combined(r))
        self.assertIsNotNone(status, combined(r))
        self.assertEqual(status["state"], "success", status)

    def test_its_own_edited_test_still_fails(self):
        # fails if the release reaches the pull request's own change, whose
        # handoff the merge-base does not hold
        sync_and_push(self.repo, self.lane)
        (self.lane / OTHER_TEST_REL).write_text(EDITED)
        self.repo.gated_commit("edit a locked test", cwd=self.lane)
        head = push_other(self.lane)
        r, status = self.publish(head)
        self.assertEqual(r.returncode, 1, combined(r))
        self.assertIsNotNone(status, combined(r))
        self.assertEqual(status["state"], "failure", status)
        self.assertIn(OTHER_TEST_REL, (status["description"] or "") + combined(r))
        with self.subTest(reader="tests check --ref"):
            self.assert_judged(self.repo.check_ref(head, "--change", OTHER, cwd=self.lane),
                               OTHER_TEST_REL)


if __name__ == "__main__":
    unittest.main()
