"""A sync's own path is decided only on states git could read (change
`preserve-oracle-gaps`, D3).

`_tree_path_state` tells an absent path from a tree git cannot read. At a
sync merge of the target, a deleted test path whose only matching state is
unreadable is never the sync's own: committed during a preserve task, the
check refuses, naming the task and the merge (staged mode and `--ref`); in
progress, the staged deletion is charged as `deleted`. A deletion the target
really made, with every object readable, stays the sync's own.

The lock tests sit on the git layer on purpose: an unreadable object is a
state of git's object store, which no cheaper layer can produce.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _merge_fixture import GATES_SHIM, combined, git  # noqa: E402
from _preserve_fixture import PARSER_SRC_V2, PreserveRepo  # noqa: E402

API_TEST = "tests/test_api.py"
API_EXTRA = "tests/test_api_extra.py"
API_EXTRA_TEXT = "def test_extra():\n    assert True\n"


def _load_shim():
    loader = importlib.machinery.SourceFileLoader("gates_shim_unreadable", str(GATES_SHIM))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


gates = _load_shim()


def _preserve_in_flight(tmp, target_deletes: bool = False) -> PreserveRepo:
    """Task 1.1 done, then the target edits `tests/test_api_extra.py` (so its
    `tests/` tree is its own object), optionally deletes `tests/test_api.py`
    itself, and preserve task 2.1 starts."""
    repo = PreserveRepo(Path(tmp))
    repo.author()
    repo.widget_task()
    repo.advance_target(API_EXTRA, API_EXTRA_TEXT, "the target adds an api test")
    if target_deletes:
        repo.advance_target(API_TEST, None, "the target deletes the api test")
    repo.start("2.1")
    return repo


def _commit_sync(repo: PreserveRepo, delete_api: bool) -> str:
    """A sync merge of the target committed during 2.1, deleting
    `tests/test_api.py` when told to. Returns the merge commit."""
    r = repo.merge_target()
    if r.returncode != 0:
        raise AssertionError(f"fixture sync failed: {combined(r)}")
    if delete_api:
        repo.write(API_TEST, None)
    return repo.commit_past_hooks("sync the target")


class TestTreePathState(unittest.TestCase):
    def test_present_absent_and_unreadable_are_told_apart(self):
        # Fails if an unreadable tree reads as an absent path (the conflation
        # `_path_state` had), or a present path loses its object id.
        with tempfile.TemporaryDirectory() as tmp:
            repo = PreserveRepo(Path(tmp))
            lane = repo.lane
            blob = git(lane, "rev-parse", "HEAD:tests/test_parser.py")
            self.assertEqual(gates._tree_path_state(lane, "HEAD", "tests/test_parser.py"), (blob, True))
            self.assertEqual(gates._tree_path_state(lane, "HEAD", "tests/test_nope.py"), (None, True))
            repo.drop_tree("HEAD:tests")  # raises, never skips, when not loose
            self.assertEqual(gates._tree_path_state(lane, "HEAD", "tests/test_parser.py"), (None, False))


class TestUnreadableTargetAtACommittedSync(unittest.TestCase):
    def _arrange(self, tmp) -> tuple[PreserveRepo, str]:
        repo = _preserve_in_flight(tmp)
        target = git(repo.lane, "rev-parse", "main")
        merge = _commit_sync(repo, delete_api=True)
        repo.preserve_stage({"src/parser.py": PARSER_SRC_V2}, start=False)
        repo.drop_tree(f"{target}:tests")
        return repo, merge

    def test_staged_mode_refuses_naming_the_task_and_the_merge(self):
        # Fails if a deletion whose second-parent state git could not read is
        # dropped as the sync's own, so 2.1 commits having deleted a test.
        with tempfile.TemporaryDirectory() as tmp:
            repo, merge = self._arrange(tmp)
            r = repo.check()
            self.assertEqual(r.returncode, 1, combined(r))
            self.assertIn("2.1", combined(r))
            self.assertIn(merge[:7], combined(r))

    def test_ref_mode_refuses_naming_the_task_and_the_merge(self):
        # Fails if `--ref` drops the same unreadable deletion as the sync's own.
        with tempfile.TemporaryDirectory() as tmp:
            repo, merge = self._arrange(tmp)
            repo.commit_past_hooks("task 2.1")
            r = repo.check_ref("HEAD")
            self.assertEqual(r.returncode, 1, combined(r))
            self.assertIn("2.1", combined(r))
            self.assertIn(merge[:7], combined(r))


class TestUnreadableMergeHeadWhileSyncing(unittest.TestCase):
    def test_a_staged_deletion_matching_only_an_unreadable_merge_head_is_charged(self):
        # Fails if `_sync_own_paths` matches a staged deletion against a
        # `MERGE_HEAD` it could not read, so the deletion is not charged to 2.1.
        with tempfile.TemporaryDirectory() as tmp:
            repo = _preserve_in_flight(tmp)
            r = repo.merge_target()
            self.assertEqual(r.returncode, 0, combined(r))
            repo.write(API_TEST, None)
            repo.preserve_stage({}, start=False)
            repo.drop_tree("MERGE_HEAD:tests")
            r = repo.check()
            self.assertEqual(r.returncode, 1, combined(r))
            self.assertIn(API_TEST, combined(r))
            self.assertIn("deleted", combined(r))


class TestTargetDeletionStaysTheSyncsOwn(unittest.TestCase):
    def _arrange(self, tmp) -> PreserveRepo:
        repo = _preserve_in_flight(tmp, target_deletes=True)
        _commit_sync(repo, delete_api=False)
        repo.preserve_stage({"src/parser.py": PARSER_SRC_V2}, start=False)
        return repo

    def test_staged_mode_does_not_charge_the_targets_deletion(self):
        # Fails if the new reader stops matching a readable absence on both
        # sides, so a deletion the target made is charged to the refactor.
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._arrange(tmp)
            r = repo.check()
            self.assertEqual(r.returncode, 0, combined(r))
            self.assertNotIn(API_TEST, combined(r))

    def test_ref_mode_does_not_charge_the_targets_deletion(self):
        # Fails if `--ref` charges the target's own deletion to 2.1.
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._arrange(tmp)
            repo.commit_past_hooks("task 2.1")
            r = repo.check_ref("HEAD")
            self.assertEqual(r.returncode, 0, combined(r))
            self.assertNotIn(API_TEST, combined(r))


if __name__ == "__main__":
    unittest.main()
