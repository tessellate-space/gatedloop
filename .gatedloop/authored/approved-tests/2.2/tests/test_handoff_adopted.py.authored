"""A handoff records the tests it adopted (openspec change `approved-tests`,
design D3; task 2.2).

`gates tests adopt` writes `ADOPTED.json` beside the adopted tasks. The next
full, non-dry `gates tests handoff` reads it, records `preflight_tree` and
`adopted` on its `tests-handoff` row (the tasks whose files all still match
the snapshot, read from the tree object by its sha) and deletes the file.
Every other row carries both fields as `null`.

Real git repositories (`AdoptRepo`), the shim driven as a subprocess. Stdlib
only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from _adopt_fixture import (  # noqa: E402
    HELD_TWO_FILES, UNIT_RED_MANIFEST, WIDGET, AdoptRepo,
)
from _preflight_fixture import CHANGE, git  # noqa: E402

ALL = ["1.1", "1.2", "2.1"]
ABSENT_TREE = "1" * 40


class HandoffAdoptedBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def adopted(self, **kw) -> AdoptRepo:
        """A lane that has run `gates tests adopt` and adopted every task."""
        a = AdoptRepo(self.tmp / "repo", **kw)
        a.must_adopt()
        return a

    def full_handoff_row(self, a: AdoptRepo, *args) -> dict:
        out = a.handoff(*args)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        rows = [r for r in a.handoff_rows() if r["task"] is None]
        self.assertTrue(rows, "a full handoff appends a row that names no task")
        return rows[-1]


class RecordedAdoptionTest(HandoffAdoptedBase):
    def test_every_adopted_task_is_listed_and_the_file_is_deleted(self):
        a = self.adopted()
        row = self.full_handoff_row(a)
        self.assertEqual(row["preflight_tree"], a.tree)
        self.assertEqual(row["adopted"], ALL)
        self.assertFalse(a.adopted_json.exists())

    def test_a_task_reauthored_after_adoption_is_not_listed(self):
        a = self.adopted()
        a.hold_in_lane("1.1", "tests/test_widget.py.authored", WIDGET + "\n# re-authored\n")
        row = self.full_handoff_row(a)
        self.assertEqual(row["preflight_tree"], a.tree)
        self.assertEqual(row["adopted"], ["1.2", "2.1"])
        self.assertEqual(sorted(row["tests"]), ["1.1", "1.2"])

    def test_a_task_with_a_file_added_after_adoption_is_not_listed(self):
        a = self.adopted()
        a.hold_in_lane("1.2", "tests/test_extra.py.authored", "def test_extra():\n    assert 1\n")
        self.assertEqual(self.full_handoff_row(a)["adopted"], ["1.1", "2.1"])

    def test_a_task_with_a_held_file_deleted_after_adoption_is_not_listed(self):
        a = self.adopted(held=HELD_TWO_FILES)
        (a.holding / "1.1" / "tests/_widget_helper.py.authored").unlink()
        row = self.full_handoff_row(a)
        self.assertEqual(row["adopted"], ["1.2", "2.1"])
        self.assertEqual(sorted(row["tests"]["1.1"]), ["tests/test_widget.py"])

    def test_adoption_read_with_no_listed_task_still_matching_records_an_empty_list(self):
        a = self.adopted()
        a.hold_in_lane("1.1", "tests/test_widget.py.authored", "changed\n")
        a.hold_in_lane("1.2", "tests/test_gadget.py.authored", "changed\n")
        a.hold_in_lane("2.1", "NO-TESTS", "a different reason\n")
        row = self.full_handoff_row(a)
        self.assertEqual(row["preflight_tree"], a.tree)
        self.assertEqual(row["adopted"], [])
        self.assertFalse(a.adopted_json.exists())

    def test_adopted_tasks_are_listed_in_tasks_md_order(self):
        a = self.adopted()
        a.hold_in_lane("1.2", "tests/test_gadget.py.authored", "changed\n")
        a.adopted_json.write_text(json.dumps({"tree": a.tree, "tasks": ["2.1", "1.1"]}))
        self.assertEqual(self.full_handoff_row(a)["adopted"], ["1.1", "2.1"])

    def test_an_inline_handoff_records_both_fields_and_deletes_the_file(self):
        a = self.adopted()
        row = self.full_handoff_row(a, "--inline")
        self.assertEqual(row["author"], "inline")
        self.assertEqual(row["preflight_tree"], a.tree)
        self.assertEqual(row["adopted"], ALL)
        self.assertFalse(a.adopted_json.exists())

    def test_the_tree_is_read_by_its_sha_with_no_snapshot_search_or_fetch(self):
        a = self.adopted()
        a.drop_local_snapshot()
        git(a.root, "remote", "set-url", "origin", str(self.tmp / "no-such-remote.git"))
        self.assertEqual(self.full_handoff_row(a)["adopted"], ALL)


class NoAdoptionRecordedTest(HandoffAdoptedBase):
    def hold_by_hand(self, a: AdoptRepo) -> None:
        a.hold_in_lane("1.1", "tests/test_widget.py.authored", WIDGET)
        a.hold_in_lane("1.2", "tests/test_gadget.py.authored", "def test_gadget():\n    assert 2\n")
        a.hold_in_lane("2.1", "NO-TESTS", "docs only\n")

    def test_a_handoff_without_adopted_json_records_null_for_both(self):
        a = AdoptRepo(self.tmp / "repo")
        self.hold_by_hand(a)
        row = self.full_handoff_row(a)
        self.assertIn("preflight_tree", row)
        self.assertIn("adopted", row)
        self.assertIsNone(row["preflight_tree"])
        self.assertIsNone(row["adopted"])

    def test_a_task_or_dry_run_handoff_leaves_the_file_and_records_null(self):
        a = self.adopted()
        kept = a.adopted_json.read_text()
        dry = a.handoff("--dry-run")
        self.assertEqual(a.adopted_json.read_text(), kept, dry.stdout + dry.stderr)
        self.assertEqual(a.handoff("--task", "1.1").returncode, 0)
        self.assertEqual(a.adopted_json.read_text(), kept)
        for row in a.handoff_rows():
            self.assertIsNone(row["preflight_tree"])
            self.assertIsNone(row["adopted"])
        self.assertEqual(self.full_handoff_row(a)["adopted"], ALL)
        self.assertFalse(a.adopted_json.exists())

    def test_a_tree_that_is_not_readable_refuses_and_leaves_everything(self):
        a = self.adopted()
        a.adopted_json.write_text(json.dumps({"tree": ABSENT_TREE, "tasks": ALL}))
        kept = a.adopted_json.read_text()
        out = a.handoff()
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn(ABSENT_TREE, out.stdout + out.stderr)
        self.assertIn("gates tests adopt", out.stdout + out.stderr)
        self.assertEqual(a.handoff_rows(), [])
        self.assertEqual(a.adopted_json.read_text(), kept)

    def test_a_row_of_another_kind_carries_both_fields_as_null(self):
        a = self.adopted()
        out = a.gates("run", "ci", "--task", "1.1")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        rows = [r for r in a.rows() if r["gate"] == "ci"]
        self.assertTrue(rows)
        for row in rows:
            self.assertIn("preflight_tree", row)
            self.assertIn("adopted", row)
            self.assertIsNone(row["preflight_tree"])
            self.assertIsNone(row["adopted"])


class AdoptedTestsAreLockedTest(HandoffAdoptedBase):
    def test_adopted_tests_are_placed_run_red_and_locked_like_any_others(self):
        a = self.adopted(manifest=UNIT_RED_MANIFEST)
        self.full_handoff_row(a)
        self.assertEqual(a.gates("task", "start", "1.1").returncode, 0)
        placed = a.gates("tests", "place", "1.1")
        self.assertEqual(placed.returncode, 0, placed.stdout + placed.stderr)
        self.assertEqual((a.lane / "tests" / "test_widget.py").read_text(), WIDGET)
        red = a.gates("run", "unit", "--task", "1.1", "--attempt", "1")
        self.assertNotIn(red.returncode, (0, 75), red.stdout + red.stderr)
        (a.lane / "tests" / "test_widget.py").write_text("def test_widget():\n    assert True\n")
        git(a.lane, "add", "-A")
        check = a.gates("tests", "check")
        self.assertEqual(check.returncode, 1, check.stdout + check.stderr)
        self.assertIn("tests/test_widget.py", check.stdout + check.stderr)


if __name__ == "__main__":
    unittest.main()
