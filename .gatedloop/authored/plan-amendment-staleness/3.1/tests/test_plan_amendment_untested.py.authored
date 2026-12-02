"""An amendment's added or retagged task needs a current preflight entry
(change `plan-amendment-staleness`, D2, #262).

Under `loop.plan-preflight: run`, when the merge target (or `--against
<ref>`) holds the change's `tasks.md`, `gates plan check` and `gates plan
round` report `amendment-untested` for each task added or retagged since
then, unless the preflight store holds a kept entry for it. Every case runs
the shim on a real repository: the baseline is a git ref, and "kept" is the
store's digests against the plan as it stands.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _preflight_fixture import CHANGE, MANIFEST, PreflightRepo  # noqa: E402
from _staleness_fixture import (  # noqa: E402
    RUN_MANIFEST,
    amend_tasks,
    commit_on,
    of_kind,
    out,
    plan_check,
    plan_on_target,
)

KIND = "amendment-untested"

HEADER = "# Tasks\n\n## 1. Widget\n\n"
T11 = "- [ ] 1.1 Add the widget in `src/widget.py` [oracle: unit]\n"
T12 = "- [ ] 1.2 Test the widget's edge cases in `src/widget.py` [oracle: unit]\n"
BASE = HEADER + T11 + T12
ADDED_13 = "- [ ] 1.3 Note the widget in `docs/notes.md` [oracle: none]\n"

_REMEDY = (", and the preflight store holds no current entry for it — dispatch the test author "
           "in preflight mode for it, ending with `gates tests handoff {change} --dry-run "
           "--task {id}`, so the amendment carries its tests or its NO-TESTS reason")


def added(task: str, baseline: str = "main", change: str = CHANGE) -> str:
    return (f"task {task} is added since the plan on {baseline}"
            + _REMEDY.format(change=change, id=task))


def retagged(task: str, old: str, new: str, baseline: str = "main", change: str = CHANGE) -> str:
    return (f"task {task} is retagged ({old} → {new}) since the plan on {baseline}"
            + _REMEDY.format(change=change, id=task))


class _Repo(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def amendment(self, amended: str, manifest: str = RUN_MANIFEST,
                  target: str = "main") -> PreflightRepo:
        """`target` holds the plan with tasks 1.1 and 1.2; the plan branch
        amends its `tasks.md` to `amended`."""
        repo = PreflightRepo(self.tmp / "r", tasks=BASE, manifest=manifest)
        plan_on_target(repo, target)
        amend_tasks(repo, amended)
        return repo

    def dry_run(self, repo: PreflightRepo, task: str):
        d = repo.gates("tests", "handoff", repo.change, "--dry-run", "--task", task)
        self.assertEqual(d.returncode, 0, out(d))

    def plan_rounds(self, repo: PreflightRepo) -> int:
        return len([x for x in repo.rows() if x.get("gate") == "plan-round"])

    def open_round(self, repo: PreflightRepo):
        c = repo.gates("plan", "classify", repo.change, "--unavailable", "timeout")
        self.assertEqual(c.returncode, 0, out(c))
        return repo.gates("plan", "round", repo.change, "--tier", "full")


class AddedTaskTest(_Repo):

    def test_an_added_task_with_no_entry_fails_the_check_and_opens_no_round(self):
        repo = self.amendment(BASE + ADDED_13)
        code, findings, raw = plan_check(repo)
        found = of_kind(findings, KIND)
        self.assertEqual(code, 1, raw)
        self.assertEqual([(f["task"], f["path"]) for f in found], [("1.3", None)], raw)
        self.assertIn(f"gates tests handoff {CHANGE} --dry-run --task 1.3", found[0]["detail"])
        rnd = self.open_round(repo)
        self.assertEqual(rnd.returncode, 1, out(rnd))
        self.assertEqual(self.plan_rounds(repo), 0)

    def test_its_no_tests_reason_once_dry_run_clears_it(self):
        repo = self.amendment(BASE + ADDED_13)
        repo.hold("1.3", "NO-TESTS", "a note in the docs, no behaviour\n")
        self.dry_run(repo, "1.3")
        code, findings, raw = plan_check(repo)
        self.assertEqual(of_kind(findings, KIND), [], raw)
        self.assertEqual(code, 0, raw)

    def test_the_added_detail_is_the_added_form(self):
        repo = self.amendment(BASE + ADDED_13)
        _, findings, raw = plan_check(repo)
        self.assertEqual([f["detail"] for f in of_kind(findings, KIND)], [added("1.3")], raw)


class RetaggedTaskTest(_Repo):

    def test_an_entry_authored_before_the_retag_is_reported(self):
        repo = PreflightRepo(self.tmp / "r", tasks=BASE, manifest=RUN_MANIFEST)
        plan_on_target(repo)
        repo.hold("1.2", "tests/test_widget_edges.py.authored",
                  "def test_edges():\n    assert False\n")
        self.dry_run(repo, "1.2")
        amend_tasks(repo, HEADER + T11 + T12.replace("[oracle: unit]", "[oracle: none]"))
        _, findings, raw = plan_check(repo)
        self.assertEqual([f["detail"] for f in of_kind(findings, KIND)],
                         [retagged("1.2", "unit", "none")], raw)

    def test_a_tag_dropped_prints_untagged(self):
        repo = self.amendment(HEADER + T11 + T12.replace(" [oracle: unit]", ""))
        _, findings, raw = plan_check(repo)
        self.assertEqual([f["detail"] for f in of_kind(findings, KIND)],
                         [retagged("1.2", "unit", "untagged")], raw)

    def test_a_changed_rewrites_clause_alone_is_a_retag(self):
        repo = self.amendment(HEADER + T11 + T12.replace(
            "[oracle: unit]", "[oracle: unit rewrites: tests/test_gadget.py]"))
        _, findings, raw = plan_check(repo)
        self.assertEqual([f["detail"] for f in of_kind(findings, KIND)],
                         [retagged("1.2", "unit", "unit rewrites: tests/test_gadget.py")], raw)


class NoFindingTest(_Repo):

    def test_a_removed_task_raises_nothing(self):
        repo = self.amendment(HEADER + T11)
        code, findings, raw = plan_check(repo)
        self.assertEqual((code, of_kind(findings, KIND)), (0, []), raw)

    def test_a_fresh_plan_raises_nothing(self):
        repo = PreflightRepo(self.tmp / "r", tasks=BASE + ADDED_13, manifest=RUN_MANIFEST)
        code, findings, raw = plan_check(repo)
        self.assertEqual((code, of_kind(findings, KIND)), (0, []), raw)

    def test_preflight_skipped_raises_nothing(self):
        repo = self.amendment(BASE + ADDED_13, manifest=MANIFEST)
        code, findings, raw = plan_check(repo)
        self.assertEqual((code, of_kind(findings, KIND)), (0, []), raw)


class AgainstTest(_Repo):

    def test_against_uses_that_ref_as_the_baseline(self):
        repo = self.amendment(BASE + ADDED_13, target="approved")
        _, plain, raw = plan_check(repo)
        self.assertEqual(of_kind(plain, KIND), [], raw)
        code, findings, raw = plan_check(repo, "--against", "approved")
        self.assertEqual(code, 1, raw)
        self.assertEqual([f["detail"] for f in of_kind(findings, KIND)],
                         [added("1.3", baseline="approved")], raw)


class ChangeBranchRewriteTest(_Repo):

    def test_an_added_rewrite_of_a_change_branch_file_is_authored_then_a_round_opens(self):
        new = "tests/test_new.py"
        repo = PreflightRepo(self.tmp / "r", tasks=BASE, manifest=RUN_MANIFEST)
        plan_on_target(repo)
        commit_on(repo, CHANGE, {new: "def test_new():\n    assert True\n"}, start="main")
        amend_tasks(repo, BASE + f"- [ ] 1.3 Rework the new test [oracle: unit rewrites: {new}]\n")
        _, findings, raw = plan_check(repo)
        self.assertEqual([f["task"] for f in of_kind(findings, KIND)], ["1.3"], raw)
        repo.hold("1.3", f"{new}.authored",
                  "def test_new():\n    assert True\n\n\ndef test_reworked():\n    assert False\n")
        self.dry_run(repo, "1.3")
        code, findings, raw = plan_check(repo)
        self.assertEqual((code, findings), (0, []), raw)
        rnd = self.open_round(repo)
        self.assertEqual(rnd.returncode, 0, out(rnd))
        self.assertEqual(self.plan_rounds(repo), 1)


if __name__ == "__main__":
    unittest.main()
