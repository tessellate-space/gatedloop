"""`gates tests adopt <change>` (openspec change `approved-tests`, design D2;
task 2.1).

An approved plan binds the tree of the preflight snapshot its planner saved
(`x-gatedloop-preflight-tree`). On the change's branch, `adopt` copies the
held files of every task whose inputs have not moved into the holding area,
and prints which tasks it adopted, which are stale (the author must write
them) and which were already present. Real git repositories (`AdoptRepo`: a
planner's checkout with a bare `origin`, and the implementer's lane worktree);
the shim is driven as a subprocess. `_preflight_stale` is pure and is called
directly.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _adopt_fixture import (  # noqa: E402
    BRANCH, HELD, HELD_SHARED, REF, TRACKING, AdoptRepo, report,
)
from _preflight_fixture import CHANGE, GATES_SHIM, git, write  # noqa: E402

ALL = ["1.1", "1.2", "2.1"]


def load_shim():
    """`bin/gates` has no `.py` suffix, so it is loaded by path."""
    loader = importlib.machinery.SourceFileLoader("gates_shim_adopt", str(GATES_SHIM))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(mod)
    return mod


def advance_bare_branch(repo: Path, ref: str) -> str:
    """A later commit on `ref` in a repository that has no committer identity
    (a bare origin; CI has no global git config either), with a tree that
    differs from the tip's. The identity is passed per call."""
    tip = git(repo, "rev-parse", ref).stdout.strip()
    entries = git(repo, "ls-tree", tip).stdout
    blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=repo, input="later\n",
                          capture_output=True, text=True, check=True).stdout.strip()
    tree = subprocess.run(["git", "mktree"], cwd=repo, input=entries + f"100644 blob {blob}\tlater.txt\n",
                          capture_output=True, text=True, check=True).stdout.strip()
    new = git(repo, "-c", "user.name=T", "-c", "user.email=t@example.com",
              "commit-tree", tree, "-p", tip, "-m", "a later save").stdout.strip()
    git(repo, "update-ref", ref, new)
    return new


def drop_digest(task):
    def edit(store: Path) -> None:
        path = store / "digests.json"
        data = json.loads(path.read_text())
        del data["tasks"][task]
        path.write_text(json.dumps(data, indent=2) + "\n")
    return edit


def drop_held_files(task):
    def edit(store: Path) -> None:
        shutil.rmtree(store / "authored" / task)
    return edit


class AdoptBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def repo(self, **kw) -> AdoptRepo:
        return AdoptRepo(self.tmp / "repo", **kw)

    def adopted_doc(self, a: AdoptRepo) -> dict:
        return json.loads(a.adopted_json.read_text())

    def lane_state(self, a: AdoptRepo):
        """Everything a refusal must leave as it was."""
        files = sorted(str(p.relative_to(a.holding)) for p in a.holding.rglob("*")) if a.holding.exists() else None
        return files, git(a.lane, "status", "--porcelain", "--untracked-files=all").stdout


class AdoptCategoriesTest(AdoptBase):
    def test_every_task_still_matching_is_adopted(self):
        a = self.repo()
        out = a.adopt()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(report(out), {"adopted": ALL, "stale": [], "present": []})
        for task, files in HELD.items():
            self.assertEqual(a.files_of(task), sorted(files))
            for rel, text in files.items():
                self.assertEqual((a.holding / task / rel).read_text(), text)
        doc = self.adopted_doc(a)
        self.assertEqual(doc["tree"], a.tree)
        self.assertEqual(sorted(doc["tasks"]), ALL)

    def test_the_three_lines_come_in_order_and_say_none(self):
        a = self.repo()
        lines = [x for x in a.adopt().stdout.splitlines()
                 if x.split(":")[0] in ("adopted", "stale", "present")]
        self.assertEqual(lines, ["adopted: 1.1, 1.2, 2.1", "stale: none", "present: none"])

    def test_a_task_whose_rewritten_file_moved_is_stale(self):
        a = self.repo()
        a.move_gadget_test()
        out = a.adopt()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(report(out), {"adopted": ["1.1", "2.1"], "stale": ["1.2"], "present": []})
        self.assertEqual(a.holding_tasks(), ["1.1", "2.1"])
        self.assertEqual(sorted(self.adopted_doc(a)["tasks"]), ["1.1", "2.1"])

    def test_a_stale_task_drags_in_the_task_sharing_its_path(self):
        a = self.repo(held=HELD_SHARED)
        a.move_gadget_test()
        out = a.adopt()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(report(out), {"adopted": ["2.1"], "stale": ["1.1", "1.2"], "present": []})
        self.assertEqual(a.holding_tasks(), ["2.1"])
        self.assertEqual(self.adopted_doc(a)["tasks"], ["2.1"])

    def test_a_present_task_is_left_untouched_and_not_listed(self):
        a = self.repo()
        a.hold_in_lane("1.1", "tests/test_widget.py.authored", "written by an earlier run\n")
        out = a.adopt()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(report(out), {"adopted": ["1.2", "2.1"], "stale": [], "present": ["1.1"]})
        self.assertEqual((a.holding / "1.1" / "tests/test_widget.py.authored").read_text(),
                         "written by an earlier run\n")
        self.assertEqual(a.files_of("1.1"), ["tests/test_widget.py.authored"])
        self.assertEqual(sorted(self.adopted_doc(a)["tasks"]), ["1.2", "2.1"])

    def test_a_task_with_no_saved_digest_is_stale(self):
        a = self.repo(edit_store=drop_digest("2.1"))
        out = a.adopt()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(report(out), {"adopted": ["1.1", "1.2"], "stale": ["2.1"], "present": []})
        self.assertNotIn("2.1", a.holding_tasks())

    def test_a_kept_task_with_no_held_files_is_stale(self):
        a = self.repo(edit_store=drop_held_files("1.1"))
        out = a.adopt()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(report(out), {"adopted": ["1.2", "2.1"], "stale": ["1.1"], "present": []})
        self.assertNotIn("1.1", a.holding_tasks())

    def test_a_rerun_before_the_handoff_adopts_what_was_removed_and_merges_the_file(self):
        a = self.repo()
        a.must_adopt()
        shutil.rmtree(a.holding / "1.2")
        out = a.adopt()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(report(out), {"adopted": ["1.2"], "stale": [], "present": ["1.1", "2.1"]})
        self.assertEqual(a.files_of("1.2"), ["tests/test_gadget.py.authored"])
        doc = self.adopted_doc(a)
        self.assertEqual(doc["tree"], a.tree)
        self.assertEqual(sorted(doc["tasks"]), ALL)


class AdoptFindsTheSnapshotTest(AdoptBase):
    def unreachable_origin(self, a: AdoptRepo) -> None:
        """A fetch would fail loudly, so a pass shows none was needed."""
        git(a.root, "remote", "set-url", "origin", str(self.tmp / "no-such-remote.git"))

    def test_a_commit_in_the_local_branchs_history_is_enough(self):
        a = self.repo()
        a.advance_branch(a.root)
        self.assertNotEqual(a.snapshot_tree(), a.tree)
        self.unreachable_origin(a)
        out = a.adopt()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(report(out)["adopted"], ALL)

    def test_a_snapshot_only_on_the_remote_is_fetched(self):
        a = self.repo()
        a.push_snapshot()
        a.drop_local_snapshot()
        out = a.adopt()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(report(out)["adopted"], ALL)
        self.assertEqual(git(a.root, "rev-parse", f"{TRACKING}^{{tree}}").stdout.strip(), a.tree)

    def test_a_remote_commit_that_is_not_the_remote_tip_is_found(self):
        a = self.repo()
        a.push_snapshot()
        advance_bare_branch(a.bare, REF)
        a.drop_local_snapshot()
        out = a.adopt()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(report(out)["adopted"], ALL)

    def test_a_remote_tracking_ref_that_already_holds_it_needs_no_fetch(self):
        a = self.repo()
        a.push_snapshot()
        tip = git(a.root, "rev-parse", REF).stdout.strip()
        a.drop_local_snapshot()
        git(a.root, "update-ref", TRACKING, tip)
        self.unreachable_origin(a)
        out = a.adopt()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(report(out)["adopted"], ALL)

    def test_the_fetch_names_its_refspec_whatever_the_remote_configures(self):
        a = self.repo()
        a.push_snapshot()
        a.drop_local_snapshot()
        git(a.root, "config", "remote.origin.fetch", "+refs/heads/main:refs/remotes/origin/main")
        out = a.adopt()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(git(a.root, "rev-parse", f"{TRACKING}^{{tree}}").stdout.strip(), a.tree)


class AdoptRefusalsTest(AdoptBase):
    def test_off_the_change_branch_it_refuses(self):
        a = self.repo()
        out = a.gates("tests", "adopt", CHANGE, cwd=a.root)
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertFalse((a.root / ".gatedloop" / "authored").exists())
        self.assertFalse(a.holding.exists())

    def test_an_edit_after_approval_refuses(self):
        a = self.repo()
        design = a.root / "openspec" / "changes" / CHANGE / "design.md"
        design.write_text(design.read_text() + "\nAn edit after approval.\n")
        git(a.root, "add", "-A")
        git(a.root, "commit", "-m", "edit the design after approval")
        git(a.root, "push", "-q", "origin", "main")
        self.assertEqual(a.gates("approval", "check", CHANGE).returncode, 1)
        out = a.adopt()
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertFalse(a.holding.exists())

    def test_a_change_already_handed_off_refuses(self):
        a = self.repo()
        for task, files in HELD.items():
            for rel, text in files.items():
                a.hold_in_lane(task, rel, text)
        self.assertEqual(a.handoff().returncode, 0)
        self.assertTrue(a.handoff_rows())
        before = self.lane_state(a)
        out = a.adopt()
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertEqual(self.lane_state(a), before)

    def test_a_different_tree_in_adopted_json_refuses(self):
        a = self.repo()
        write(a.holding, "ADOPTED.json", json.dumps({"tree": "0" * 40, "tasks": ["1.1"]}))
        before = self.lane_state(a)
        out = a.adopt()
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertEqual(self.lane_state(a), before)
        self.assertEqual(a.holding_tasks(), [])

    def test_a_missing_snapshot_refuses_naming_the_tree_and_the_branch(self):
        a = self.repo()
        a.drop_local_snapshot()
        out = a.adopt()
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn(a.tree, out.stdout + out.stderr)
        self.assertIn(BRANCH, out.stdout + out.stderr)
        self.assertFalse(a.holding.exists())

    def test_a_plan_binding_no_snapshot_has_nothing_to_adopt(self):
        a = self.repo(bind=False)
        out = a.adopt()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertTrue(any(x.rstrip().endswith("nothing to adopt.") for x in out.stdout.splitlines()),
                        out.stdout)
        self.assertFalse(a.holding.exists())


class PreflightStaleTest(unittest.TestCase):
    """`_preflight_stale(current, saved, held) -> (stale, kept)`, the rule
    `gates tests brief --preflight` and `adopt` share."""

    @classmethod
    def setUpClass(cls):
        cls.stale_of = staticmethod(load_shim()._preflight_stale)

    def split(self, current, saved, held):
        stale, kept = self.stale_of(current, saved, held)
        return set(stale), set(kept)

    def test_unchanged_digests_are_kept(self):
        digests = {"1.1": "a", "1.2": "b"}
        held = {"1.1": ["tests/x.py"], "1.2": ["tests/y.py"]}
        self.assertEqual(self.split(digests, dict(digests), held), (set(), {"1.1", "1.2"}))

    def test_a_moved_digest_is_stale_and_the_other_task_stays_kept(self):
        held = {"1.1": ["tests/x.py"], "1.2": ["tests/y.py"]}
        self.assertEqual(self.split({"1.1": "a", "1.2": "B"}, {"1.1": "a", "1.2": "b"}, held),
                         ({"1.2"}, {"1.1"}))

    def test_a_task_with_no_saved_digest_is_stale(self):
        held = {"1.1": ["tests/x.py"]}
        self.assertEqual(self.split({"1.1": "a", "3.1": "c"}, {"1.1": "a"}, held), ({"3.1"}, {"1.1"}))

    def test_a_task_sharing_a_path_with_a_stale_task_is_stale(self):
        held = {"1.1": ["tests/x.py"], "1.2": ["tests/x.py", "tests/y.py"], "2.1": ["tests/z.py"]}
        current = {"1.1": "a", "1.2": "B", "2.1": "c"}
        saved = {"1.1": "a", "1.2": "b", "2.1": "c"}
        self.assertEqual(self.split(current, saved, held), ({"1.1", "1.2"}, {"2.1"}))


if __name__ == "__main__":
    unittest.main()
