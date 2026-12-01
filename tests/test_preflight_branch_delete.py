"""The preflight branch is deleted once the change is archived (openspec
change `approved-tests`, design D5; task 4.1).

`gates merge` (direct mode) deletes `gatedloop/preflight/<change>` locally
after its push, and on the target's remote when that has it; `gates
record-merged` (pull-request mode) does the same, against `origin`, after
its record commit succeeds. A deletion that fails prints the command to run
and never changes the exit status.

Real repositories with a bare remote: a refused deletion, an unreachable
remote and a refused commit are real git refusals. Stdlib only, per
`zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _lock_fixture import finished_lane  # noqa: E402
from _merge_fixture import CHANGE as THING, combined, git  # noqa: E402
from _plan_fixture import MERGED_AT, PLAN, PlanRepo  # noqa: E402

THING_BRANCH = f"gatedloop/preflight/{THING}"
PLAN_BRANCH = f"gatedloop/preflight/{PLAN}"
SELF = "approval:\n  plan: self\n"


def has_branch(repo: Path, branch: str) -> bool:
    return bool(git(repo, "branch", "--list", branch, check=False))


def delete_command(branch: str) -> str:
    return f"git push origin --delete {branch}"


class DirectMergeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def finished(self, on_remote: bool = True, branch: bool = True, **kw):
        repo = finished_lane(self.tmp, **kw)
        if branch:
            git(repo.primary, "branch", THING_BRANCH, "main")
            if on_remote:
                git(repo.primary, "push", "-q", "origin", THING_BRANCH)
        repo.prove_head()
        return repo

    def merged(self, repo):
        out = repo.merge()
        self.assertEqual(out.returncode, 0, combined(out))
        return combined(out)

    def test_the_local_and_the_remote_branch_are_deleted(self):
        repo = self.finished()
        self.merged(repo)
        self.assertFalse(has_branch(repo.primary, THING_BRANCH))
        self.assertFalse(has_branch(repo.bare, THING_BRANCH))

    def test_a_branch_only_local_is_deleted_and_no_remote_deletion_is_printed(self):
        repo = self.finished(on_remote=False)
        output = self.merged(repo)
        self.assertFalse(has_branch(repo.primary, THING_BRANCH))
        self.assertNotIn("--delete", output)

    def test_a_local_target_deletes_the_local_branch_and_attempts_no_remote_deletion(self):
        repo = self.finished(on_remote=False, manifest_extra=SELF)
        git(repo.primary, "remote", "remove", "origin")
        output = self.merged(repo)
        self.assertFalse(has_branch(repo.primary, THING_BRANCH))
        self.assertNotIn("--delete", output)

    def test_no_branch_deletes_nothing_and_prints_nothing_about_it(self):
        repo = self.finished(branch=False)
        output = self.merged(repo)
        self.assertNotIn("preflight", output)
        self.assertNotIn("--delete", output)

    def test_a_refused_remote_deletion_keeps_the_exit_and_prints_the_command(self):
        repo = self.finished()
        git(repo.bare, "config", "receive.denyDeletes", "true")
        output = self.merged(repo)
        self.assertIn(delete_command(THING_BRANCH), output)
        self.assertFalse(has_branch(repo.primary, THING_BRANCH))
        self.assertTrue(has_branch(repo.bare, THING_BRANCH))

    def test_an_unreachable_remote_keeps_the_exit_and_prints_the_command(self):
        repo = self.finished()
        gone = self.tmp / "gone.git"
        hook = repo.bare / "hooks" / "post-receive"
        # After the push lands, the remote stops answering: `ls-remote` then
        # fails with an exit other than 2 (the branch is absent).
        hook.write_text(
            "#!/bin/sh\ncat >/dev/null\n"
            f"echo push >> '{repo.push_log}'\n"
            f"git config --file '{repo.primary}/.git/config' remote.origin.url '{gone}'\n"
        )
        output = self.merged(repo)
        self.assertIn(delete_command(THING_BRANCH), output)
        self.assertFalse(has_branch(repo.primary, THING_BRANCH))
        self.assertTrue(has_branch(repo.bare, THING_BRANCH))


class RecordMergedTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.p = PlanRepo(self.tmp)
        self.bare = self.p.repo.bare
        self.plan_squash = self.p.merge_plan_pr(42)

    def tearDown(self):
        self._tmp.cleanup()

    def preflight_branch(self, on_remote: bool = True) -> None:
        git(self.p.primary, "branch", PLAN_BRANCH, "main")
        if on_remote:
            git(self.p.primary, "push", "-q", "origin", PLAN_BRANCH)

    def merge_implementation(self, number: int = 43) -> str:
        (self.p.primary / "impl.txt").write_text("implemented\n")
        squash = self.p.commit_on_main(f"implement {PLAN} (#{number})")
        self.p.push_main()
        self.p.forge.add_pr(number, PLAN, base="main", merged_by="alice",
                            merged_at=MERGED_AT, merge_commit=squash)
        self.p.forge.add_merged_pull(number, PLAN, squash)
        return squash

    def record(self, sha: str):
        return self.p.gates("record-merged", sha)

    def test_recording_the_implementation_deletes_both_branches(self):
        self.preflight_branch()
        out = self.record(self.merge_implementation())
        self.assertEqual(out.returncode, 0, combined(out))
        self.assertFalse(has_branch(self.p.primary, PLAN_BRANCH))
        self.assertFalse(has_branch(self.bare, PLAN_BRANCH))

    def test_a_plan_record_leaves_the_branch_and_the_implementation_record_deletes_it(self):
        self.preflight_branch()
        planned = self.record(self.plan_squash)
        self.assertEqual(planned.returncode, 0, combined(planned))
        self.assertTrue(has_branch(self.p.primary, PLAN_BRANCH))
        self.assertTrue(has_branch(self.bare, PLAN_BRANCH))
        out = self.record(self.merge_implementation())
        self.assertEqual(out.returncode, 0, combined(out))
        self.assertFalse(has_branch(self.p.primary, PLAN_BRANCH))
        self.assertFalse(has_branch(self.bare, PLAN_BRANCH))

    def test_a_branch_only_local_is_deleted_and_no_remote_deletion_is_printed(self):
        self.preflight_branch(on_remote=False)
        out = self.record(self.merge_implementation())
        self.assertEqual(out.returncode, 0, combined(out))
        self.assertFalse(has_branch(self.p.primary, PLAN_BRANCH))
        self.assertNotIn("--delete", combined(out))

    def test_no_branch_prints_nothing_about_it(self):
        out = self.record(self.merge_implementation())
        self.assertEqual(out.returncode, 0, combined(out))
        self.assertNotIn("preflight", combined(out))
        self.assertNotIn("--delete", combined(out))

    def test_a_refused_remote_deletion_keeps_the_exit_and_prints_the_command(self):
        self.preflight_branch()
        git(self.bare, "config", "receive.denyDeletes", "true")
        out = self.record(self.merge_implementation())
        self.assertEqual(out.returncode, 0, combined(out))
        self.assertIn(delete_command(PLAN_BRANCH), combined(out))
        self.assertFalse(has_branch(self.p.primary, PLAN_BRANCH))
        self.assertTrue(has_branch(self.bare, PLAN_BRANCH))

    def test_an_unreachable_remote_keeps_the_exit_and_prints_the_command(self):
        self.preflight_branch()
        squash = self.merge_implementation()
        git(self.p.primary, "remote", "set-url", "origin", str(self.tmp / "gone.git"))
        out = self.record(squash)
        self.assertEqual(out.returncode, 0, combined(out))
        self.assertIn(delete_command(PLAN_BRANCH), combined(out))
        self.assertFalse(has_branch(self.p.primary, PLAN_BRANCH))
        self.assertTrue(has_branch(self.bare, PLAN_BRANCH))

    def test_a_refused_record_commit_leaves_the_branch(self):
        self.preflight_branch()
        squash = self.merge_implementation()
        hook = self.p.primary / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\necho refused by a hook >&2\nexit 1\n")
        hook.chmod(0o755)
        out = self.record(squash)
        self.assertNotEqual(out.returncode, 0, combined(out))
        self.assertTrue(has_branch(self.p.primary, PLAN_BRANCH))
        self.assertTrue(has_branch(self.bare, PLAN_BRANCH))


if __name__ == "__main__":
    unittest.main()
