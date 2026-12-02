"""A `rewrites:` path resolves on the change branch as well as the base
(change `plan-amendment-staleness`, D3, #212).

The plan check, the preflight brief, the dry run, the preflight digest and
`gates tests show --preflight` read a declared rewrite on the change's own
branch (`refs/heads/<change>`, else `refs/remotes/origin/<change>`) first,
then at the base; a real handoff still reads `HEAD` alone. Every case runs
the shim on a real repository, because the answer is a function of git refs.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _preflight_fixture import CHANGE, PreflightRepo, git, write  # noqa: E402
from _staleness_fixture import (  # noqa: E402
    commit,
    commit_on,
    of_kind,
    out,
    plan_check,
    preflight_sets,
)

NEW = "tests/test_new.py"
BRANCH_REF = f"refs/heads/{CHANGE}"
BRANCH_COPY = "def test_from_the_change_branch():\n    assert True\n"
BASE_COPY = "def test_from_the_base():\n    assert True\n"

TASKS = f"""\
# Tasks

## 1. New test

- [ ] 1.1 Create the test in `{NEW}` [oracle: unit]

## 2. Rework

- [ ] 2.1 Rework the new test [oracle: unit rewrites: {NEW}]
"""


class _Repo(unittest.TestCase):
    """The plan on `plan/<change>`, whose `HEAD` lacks `tests/test_new.py`."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.repo = PreflightRepo(self.tmp / "r", tasks=TASKS)

    def branch_holds_the_file(self, text: str = BRANCH_COPY):
        commit_on(self.repo, CHANGE, {NEW: text}, start="main")

    def base_and_branch_hold_the_file(self):
        """`main` (and so `HEAD`, which merges it) holds the base copy; the
        change branch, cut from `main`, holds its own."""
        commit_on(self.repo, "main", {NEW: BASE_COPY})
        git(self.repo.root, "merge", "-q", "--no-edit", "main")
        commit_on(self.repo, CHANGE, {NEW: BRANCH_COPY}, start="main")

    def hold_rewrite(self, text: str = BRANCH_COPY):
        self.repo.hold("2.1", f"{NEW}.authored", text + "\ndef test_reworked():\n    assert False\n")

    def dry_run_2_1(self):
        d = self.repo.gates("tests", "handoff", self.repo.change, "--dry-run", "--task", "2.1")
        self.assertEqual(d.returncode, 0, out(d))


class PlanCheckTest(_Repo):

    def test_against_the_target_on_the_plan_branch_is_clean(self):
        self.branch_holds_the_file()
        code, findings, raw = plan_check(self.repo, "--against", "main")
        self.assertEqual((code, findings), (0, []), raw)

    def test_plain_check_on_the_plan_branch_is_clean(self):
        self.branch_holds_the_file()
        code, findings, raw = plan_check(self.repo)
        self.assertEqual((code, findings), (0, []), raw)

    def test_only_the_remote_tracking_change_branch_holds_the_file(self):
        self.branch_holds_the_file()
        origin = self.tmp / "origin.git"
        git(self.tmp, "init", "-q", "--bare", str(origin))
        git(self.repo.root, "remote", "add", "origin", str(origin))
        git(self.repo.root, "push", "-q", "origin", f"{CHANGE}:{CHANGE}")
        git(self.repo.root, "branch", "-D", CHANGE)
        git(self.repo.root, "fetch", "-q", "origin")
        code, findings, raw = plan_check(self.repo)
        self.assertEqual((code, findings), (0, []), raw)

    def test_a_change_branch_lacking_the_file_keeps_the_finding(self):
        commit_on(self.repo, CHANGE, {"src/unrelated.py": "Y = 1\n"}, start="main")
        code, findings, raw = plan_check(self.repo)
        absent = of_kind(findings, "rewrite-absent")
        self.assertEqual(code, 1, raw)
        self.assertEqual([(f["task"], f["path"]) for f in absent], [("2.1", NEW)], raw)
        self.assertIn("task 1.1 creates the file", absent[0]["detail"])

    def test_no_change_branch_keeps_the_finding(self):
        code, findings, raw = plan_check(self.repo)
        absent = of_kind(findings, "rewrite-absent")
        self.assertEqual(code, 1, raw)
        self.assertEqual([(f["task"], f["path"]) for f in absent], [("2.1", NEW)], raw)


class PreflightReadsTheChangeBranchTest(_Repo):

    def test_the_preflight_brief_prints_the_branch_copy_and_the_plain_brief_does_not(self):
        self.branch_holds_the_file()
        pre = self.repo.gates("tests", "brief", self.repo.change, "--preflight")
        self.assertEqual(pre.returncode, 0, out(pre))
        self.assertIn(f"(content at {BRANCH_REF})", pre.stdout)
        self.assertIn("test_from_the_change_branch", pre.stdout)
        plain = self.repo.gates("tests", "brief", self.repo.change)
        self.assertEqual(plain.returncode, 0, out(plain))
        self.assertIn("absent at HEAD", plain.stdout)
        self.assertNotIn("test_from_the_change_branch", plain.stdout)

    def test_the_dry_run_accepts_it_and_a_real_handoff_refuses_it(self):
        self.branch_holds_the_file()
        self.hold_rewrite()
        self.dry_run_2_1()
        write(self.repo.holding, f"2.1/{NEW}.authored", BRANCH_COPY)
        real = self.repo.gates("tests", "handoff", self.repo.change, "--task", "2.1")
        self.assertNotEqual(real.returncode, 0, out(real))
        self.assertIn(f"rewrites: {NEW}, which does not exist at HEAD", out(real))

    def test_the_digest_moves_with_the_branch_copy(self):
        self.branch_holds_the_file()
        self.hold_rewrite()
        self.dry_run_2_1()
        self.assertIn("2.1", preflight_sets(self.repo)[1])
        commit_on(self.repo, CHANGE, {NEW: BRANCH_COPY + "\ndef test_later():\n    assert True\n"})
        self.assertIn("2.1", preflight_sets(self.repo)[0])


class BranchCopyWinsTest(_Repo):

    def setUp(self):
        super().setUp()
        self.base_and_branch_hold_the_file()

    def test_the_preflight_brief_prints_the_branch_copy(self):
        pre = self.repo.gates("tests", "brief", self.repo.change, "--preflight")
        self.assertEqual(pre.returncode, 0, out(pre))
        self.assertIn(f"(content at {BRANCH_REF})", pre.stdout)
        self.assertIn("test_from_the_change_branch", pre.stdout)
        self.assertNotIn("test_from_the_base", pre.stdout)

    def test_the_digest_hashes_the_branch_copy(self):
        self.hold_rewrite()
        self.dry_run_2_1()
        self.repo.edit(NEW, "test_from_the_base", "test_from_the_base_edited")
        commit(self.repo, "edit the base copy", NEW)
        self.assertIn("2.1", preflight_sets(self.repo)[1])

    def test_tests_show_names_the_branch_as_the_base(self):
        self.hold_rewrite()
        shown = self.repo.gates("tests", "show", self.repo.change, "--preflight", "--json")
        self.assertEqual(shown.returncode, 0, out(shown))
        rewrite = json.loads(shown.stdout)["tasks"]["2.1"]["rewrites"][NEW]
        self.assertEqual(rewrite["base"], BRANCH_REF)
        diff = self.repo.gates("tests", "show", self.repo.change, "--preflight", "--diff")
        self.assertEqual(diff.returncode, 0, out(diff))
        headers = [x for x in diff.stdout.splitlines() if x.startswith("--- ")]
        self.assertTrue(headers and all(BRANCH_REF in x for x in headers), diff.stdout)
        self.assertNotIn("HEAD", diff.stdout)


if __name__ == "__main__":
    unittest.main()
