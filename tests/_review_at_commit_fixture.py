"""A change with two open tasks and a lane, for the tests of the review
condition at the commit and at the merge (change `preserve-oracle-gaps`, D4).

`ReviewLane` is `_merge_fixture.MergeRepo` (left unchanged) whose plan is
rewritten on `main`, before the change branch is cut, to two unchecked tasks
1.1 and 1.2, re-approved, committed and pushed. Reviews are recorded the way
the loop records them: an isolated one through the host's SubagentStop
payload (`gates review provenance`) then `gates review record`; an inline one
through `gates review record` alone.

Shared by `test_review_at_commit.py` and `test_merge_review_missing.py`, so
neither copies it (`gatedloop.test-quality` item 8).

Stdlib only, per `zero-dep-shim`. Not a test module (no `test` prefix).
"""

from __future__ import annotations

import json
from pathlib import Path

from _merge_fixture import CHANGE, MergeRepo, combined, git
from _provenance_fixture import gates as provenance_gates, payload

ISOLATED = "loop:\n  review: isolated\n"
TASKS_REL = f"openspec/changes/{CHANGE}/tasks.md"
TWO_TASKS = "## 1. Do it\n\n- [ ] 1.1 Add the thing\n- [ ] 1.2 Add the other thing\n"


class ReviewLane:
    """`MergeRepo` with the two-task plan approved on `main` and the change
    branch cut in a lane worktree (`self.lane`)."""

    def __init__(self, tmp, manifest_extra: str = ISOLATED, manifest: str | None = None):
        """`manifest` replaces `MergeRepo`'s base manifest (its `gates:`
        block) when given; `manifest_extra` is appended to it either way."""
        self.tmp = Path(tmp)
        self.repo = MergeRepo(self.tmp, manifest_extra=manifest_extra, manifest=manifest)
        p = self.repo.primary
        (p / TASKS_REL).write_text(TWO_TASKS)
        self.repo.approve_plan()
        git(p, "add", "-A")
        git(p, "commit", "-q", "-m", "plan: two open tasks")
        git(p, "push", "-q", "origin", "HEAD:main")
        self.repo.push_log.write_text("")
        self.lane = self.repo.start_change(lane=True)
        self.n = 0

    # ---- the lane's files ----------------------------------------------------

    def write(self, rel: str, text: str) -> None:
        f = self.lane / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)

    def tick(self, task: str) -> None:
        p = self.lane / TASKS_REL
        text = p.read_text()
        box = f"- [ ] {task} "
        if box not in text:
            raise AssertionError(f"fixture: no open task {task} in {p}")
        p.write_text(text.replace(box, f"- [x] {task} ", 1))

    def stage(self, *paths: str) -> None:
        """Stage `paths`, or everything when none is named."""
        git(self.lane, "add", *(paths or ("-A",)))

    def ci(self) -> None:
        """A green `gates run ci` on the staged tree, its row staged after it."""
        r = self.repo.gates("run", "ci", cwd=self.lane)
        if r.returncode != 0:
            raise AssertionError(f"fixture ci red: {combined(r)}")
        self.stage_ledger()

    def unit(self, task: str) -> None:
        """A green `gates run unit --task <task>` on the staged tree, its row
        staged after it."""
        r = self.repo.gates("run", "unit", "--task", task, cwd=self.lane)
        if r.returncode != 0:
            raise AssertionError(f"fixture unit red: {combined(r)}")
        self.stage_ledger()

    def stage_ledger(self) -> None:
        """Stage the ledger, when a run has written one (a run off a change
        branch may write none)."""
        if (self.lane / ".gatedloop" / "runs").exists():
            self.stage(".gatedloop/runs")

    def tree(self) -> str:
        return git(self.lane, "write-tree")

    # ---- reviews ---------------------------------------------------------------

    def inline(self, verdict: str, task: str) -> None:
        r = self.repo.gates("review", "record", verdict, "--task", task, cwd=self.lane)
        if r.returncode != 0:
            raise AssertionError(f"fixture review record failed: {combined(r)}")

    def subagent(self, verdict: str, task: str) -> None:
        """The reviewer subagent stops on the staged tree, then its verdict is
        recorded."""
        self.n += 1
        transcript = self.tmp / f"agent-{self.n}.jsonl"
        transcript.write_text("{}\n")
        r = provenance_gates(self.lane, "review", "provenance", stdin=json.dumps(
            payload(self.lane, "convention-review", f"agent-{self.n}", transcript,
                    message=f"Reviewed the staged diff.\n\nverdict: {verdict}")))
        if r.returncode != 0:
            raise AssertionError(f"fixture review provenance failed: {combined(r)}")
        self.inline(verdict, task)

    # ---- the gates under test ----------------------------------------------------

    def check_commit(self):
        """`gates discipline check-commit` on the staged tree, as both commit
        hooks run it."""
        return self.repo.gates("discipline", "check-commit", self.tree(), cwd=self.lane)
