"""The approval binds the preflight snapshot (openspec change
`approved-tests`, design D1; task 1.1).

`gates plan save` records the saved tree in the change's `.openspec.yaml` as
`x-gatedloop-preflight-tree`; when that key is present the approval sha
covers its value, and the plan loop's own digests (`plan_sha`) do not, so a
save never moves a round. Real git repositories, the shim driven as a
subprocess. The expected sha of a plan without the key is a literal: it is
what `gates approval sha` printed before the key existed, for
`_preflight_fixture`'s plan.

Stdlib only, per `zero-dep-shim`. Run with:  python3 -m unittest discover -s tests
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
    KEY, REF, YAML_REL, AdoptRepo, author_round, key_lines, set_key,
)
from _approved_plan import write_approved_plan  # noqa: E402
from _preflight_fixture import CHANGE, PreflightRepo, git  # noqa: E402

# `gates approval sha add-widget` for `PreflightRepo`'s plan, as it was
# before the key existed.
PLAN_SHA_WITHOUT_KEY = "09ccf1dd776ceaef9874842cd89270b3752e18d19aab795d95b4f75308605311"
TREE_A = "a" * 40
TREE_B = "b" * 40


class PreflightBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.r = PreflightRepo(self.tmp / "work")
        self.yaml = self.r.root / YAML_REL

    def tearDown(self):
        self._tmp.cleanup()

    def save(self):
        out = self.r.gates("plan", "save", CHANGE)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        return out

    def tree(self) -> str:
        return git(self.r.root, "rev-parse", f"{REF}^{{tree}}").stdout.strip()

    def approval_sha(self) -> str:
        out = self.r.gates("approval", "sha", CHANGE)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        return out.stdout.strip()

    def plan_status(self) -> dict:
        out = self.r.gates("plan", "status", CHANGE, "--json")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        return json.loads(out.stdout)


class SaveWritesTheKeyTest(PreflightBase):
    def test_save_writes_the_snapshot_tree(self):
        author_round(self.r)
        self.save()
        self.assertEqual(self.yaml.read_text().splitlines(),
                         ["schema: spec-driven", f"{KEY}: {self.tree()}"])

    def test_an_identical_resave_writes_the_same_value(self):
        author_round(self.r)
        self.save()
        first = self.yaml.read_text()
        self.save()
        self.assertEqual(self.yaml.read_text(), first)
        self.assertEqual(len(key_lines(first)), 1)

    def test_a_resave_with_changed_content_replaces_the_line_in_place(self):
        approval = ["x-gatedloop-approved-by: T <t@example.com>",
                    "x-gatedloop-approved-at: '2026-10-20T09:00:00Z'",
                    "x-gatedloop-approved-sha: " + "c" * 64]
        self.yaml.write_text("\n".join(["schema: spec-driven", f"{KEY}: stale", "created: 2026-10-20",
                                        *approval]) + "\n")
        author_round(self.r)
        self.save()
        first_tree = self.tree()
        expected = ["schema: spec-driven", f"{KEY}: {first_tree}", "created: 2026-10-20", *approval]
        self.assertEqual(self.yaml.read_text().splitlines(), expected)
        self.r.hold("1.1", "tests/test_widget.py.authored", "def test_widget():\n    assert None\n")
        self.save()
        self.assertNotEqual(self.tree(), first_tree)
        expected[1] = f"{KEY}: {self.tree()}"
        self.assertEqual(self.yaml.read_text().splitlines(), expected)

    def test_a_missing_key_is_appended_after_every_other_line(self):
        self.yaml.write_text("schema: spec-driven\ncreated: 2026-10-20\n")
        author_round(self.r)
        self.save()
        self.assertEqual(self.yaml.read_text().splitlines(),
                         ["schema: spec-driven", "created: 2026-10-20", f"{KEY}: {self.tree()}"])

    def test_a_refused_save_writes_no_key_and_a_later_save_does(self):
        self.assertEqual(self.r.gates("plan", "save", CHANGE).returncode, 1)
        self.assertEqual(key_lines(self.yaml.read_text()), [])
        author_round(self.r)
        self.save()
        self.assertEqual(len(key_lines(self.yaml.read_text())), 1)

    def test_without_an_openspec_yaml_the_snapshot_is_saved_and_the_key_is_not(self):
        author_round(self.r)
        self.yaml.unlink()
        out = self.save()
        self.assertFalse(self.yaml.exists())
        self.assertTrue(self.tree())
        self.assertRegex(out.stdout + out.stderr, r"(?i)bind")


class TheApprovalShaCoversTheKeyTest(PreflightBase):
    def test_a_change_without_the_key_hashes_as_before(self):
        self.assertEqual(self.approval_sha(), PLAN_SHA_WITHOUT_KEY)

    def test_the_key_is_covered_by_its_value(self):
        set_key(self.yaml, TREE_A)
        with_a = self.approval_sha()
        self.assertNotEqual(with_a, PLAN_SHA_WITHOUT_KEY)
        set_key(self.yaml, TREE_B)
        self.assertNotEqual(self.approval_sha(), with_a)
        set_key(self.yaml, TREE_A)
        self.assertEqual(self.approval_sha(), with_a)

    def test_the_value_is_stripped_of_whitespace(self):
        set_key(self.yaml, TREE_A)
        plain = self.approval_sha()
        self.yaml.write_text(f"schema: spec-driven\n{KEY}:   {TREE_A}  \n")
        self.assertEqual(self.approval_sha(), plain)

    def test_other_openspec_yaml_lines_stay_uncovered(self):
        set_key(self.yaml, TREE_A)
        plain = self.approval_sha()
        self.yaml.write_text(self.yaml.read_text() + "created: 2026-10-20\n")
        self.assertEqual(self.approval_sha(), plain)


class SavingDoesNotMoveThePlanLoopTest(PreflightBase):
    def test_a_save_leaves_plan_sha_alone_while_the_approval_sha_moves(self):
        author_round(self.r)
        before = self.plan_status()
        approval_before = self.approval_sha()
        self.save()
        self.assertEqual(len(key_lines(self.yaml.read_text())), 1)
        after = self.plan_status()
        self.assertEqual(after["digests"], before["digests"])
        self.assertFalse(after["green_round_moved"])
        self.assertNotEqual(self.approval_sha(), approval_before)
        msg = git(self.r.root, "log", "-1", "--format=%B", REF).stdout
        self.assertIn(f"plan_sha: {before['digests']['plan_sha']}", msg)

    def test_a_second_save_still_leaves_the_digests_alone(self):
        author_round(self.r)
        self.save()
        first = self.plan_status()["digests"]
        self.save()
        self.assertEqual(self.plan_status()["digests"], first)


class ApprovedSnapshotTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.a = AdoptRepo(self.tmp / "repo")

    def tearDown(self):
        self._tmp.cleanup()

    def check(self, *changes):
        return self.a.gates("approval", "check", *changes, cwd=self.a.root)

    def push_main(self, message: str) -> None:
        git(self.a.root, "add", "-A")
        git(self.a.root, "commit", "-m", message)
        git(self.a.root, "push", "-q", "origin", "main")

    def test_the_recorded_approved_sha_covers_the_snapshot_tree(self):
        doc = json.loads(self.a.gates("approval", "check", "--json", CHANGE, cwd=self.a.root).stdout)
        approved = doc["results"][0]["approved_sha"]
        self.assertTrue(doc["results"][0]["ok"])
        self.assertNotEqual(approved, PLAN_SHA_WITHOUT_KEY)
        self.assertEqual(approved, self.a.gates("approval", "sha", CHANGE, cwd=self.a.root).stdout.strip())

    def test_a_snapshot_saved_again_after_approval_fails_the_check(self):
        self.assertEqual(self.check(CHANGE).returncode, 0)
        before = key_lines((self.a.root / YAML_REL).read_text())
        self.a.pre.hold("1.1", "tests/test_widget.py.authored", "def test_widget():\n    assert None\n")
        out = self.a.gates("plan", "save", CHANGE, cwd=self.a.root)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        after = key_lines((self.a.root / YAML_REL).read_text())
        self.assertEqual(len(after), 1)
        self.assertNotEqual(after, before)
        self.push_main("bind the re-saved snapshot")
        failed = self.check(CHANGE)
        self.assertEqual(failed.returncode, 1, failed.stdout + failed.stderr)
        self.assertIn("edited after approval", failed.stdout + failed.stderr)

    def test_the_batched_check_agrees_with_the_single_check(self):
        write_approved_plan(self.a.root, "add-other")
        self.push_main("another approved change, no snapshot")

        def agree(expected_widget_ok: bool) -> None:
            doc = json.loads(self.a.gates("approval", "check", "--json", CHANGE, "add-other",
                                          cwd=self.a.root).stdout)
            oks = {r["change"]: r["ok"] for r in doc["results"]}
            for change, ok in oks.items():
                self.assertEqual(self.check(change).returncode == 0, ok, change)
            self.assertEqual(oks[CHANGE], expected_widget_ok)
            self.assertTrue(oks["add-other"])

        agree(True)
        set_key(self.a.root / YAML_REL, TREE_A)
        self.push_main("rebind the key")
        agree(False)


if __name__ == "__main__":
    unittest.main()
