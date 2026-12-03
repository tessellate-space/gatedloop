# Proposal: plan-amendment-staleness

## Why

Amending a plan whose loop has already run goes wrong in three ways, and each one lets content that nobody checked through to the lane:

- **#226.** An edit to a task's sub-bullets, or to a supporting file in the change directory (a staged `features/*.feature`), moves no plan digest. `gates plan round` records the same `tasks_sha` as before. `gates plan record` does not refuse verdicts on the amended content. The preflight brief lists every task as kept, so the test author keeps tests written for the old text.
- **#262.** An amendment can add or retag a task without carrying a test entry or a NO-TESTS reason for it. The loop goes green and the amendment is approved. In the lane, the task's commit is then refused with missing-oracle.
- **#212.** `gates plan check` looks up a `rewrites:` path only at its base (`HEAD`, or `--against <ref>`). When an amendment rewrites a file that an earlier task of the same in-flight change created, the file exists only on the change branch, so every such amendment fails its drift check and can never be handed off.

## What Changes

- **The round digest and the per-task preflight digests read what checkers read (#226).**
  - `tasks_sha` (`_plan_tasks_sha`) hashes each task's sub-bullets after its line, and the change directory's supporting files (every file other than the plan artifacts, `tasks.md` and dot-named paths, such as `features/*.feature`).
  - The per-task preflight digest (`_preflight_task_digests`) adds the task's own sub-bullets. The change-wide part adds the supporting files.
  - Ticking a box still moves nothing.
  - A plan with neither sub-bullets nor supporting files hashes exactly as before.
  - The approval digest is unchanged, so no in-flight approval is voided.
- **An amendment carries its tests (#262).** Under `loop.plan-preflight: run`, `gates plan check` and `gates plan round` report a new finding, `amendment-untested`. It is raised for each task added or retagged since the plan as it stands on the merge target, when the preflight store holds no current entry for that task (tests, CHARACTERIZATION or NO-TESTS, with a digest that has not moved). Under `skip`, nothing changes.
- **A rewrite resolves on the change branch too (#212).** A `rewrites:` path that is absent at the base but present on the change's own branch (`refs/heads/<change>`, else `refs/remotes/origin/<change>`) is no longer a `rewrite-absent` finding. That branch is where the handoff reads it. A fresh plan with no change branch is reported exactly as today.
- Docs: `SETUP.md` (digest contents, the new finding, the change-branch lookup) and `README.md` (the plan check's finding list), plus `commands/propose.md` and `agents/test-author.md` for the remedy to the new finding.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `plan-preflight`: the round digest and the preflight reuse digests cover sub-bullets and supporting files. The plan check gains `amendment-untested` and resolves a rewrite on the change branch.

## Impact

- `bin/gates`:
  - `_plan_tasks_sha`, `_preflight_task_digests` and `_preflight_change_wide`;
  - new helpers `_task_blocks_text` and `_change_supporting_files`;
  - `_plan_check_findings`, `_plan_check_doc` and `_plan_round`, which already calls the findings.
- Prompts: `commands/propose.md` and `agents/test-author.md` (the preflight-mode remedy for `amendment-untested`).
- Docs: `SETUP.md` and `README.md`.
- New tests:
  - `tests/test_plan_digest_blocks.py`;
  - `tests/test_plan_amendment_untested.py`;
  - `tests/test_plan_check_change_branch.py`.
- Migration: none for plans without sub-bullets or supporting files. A store whose tasks have sub-bullets re-authors those tasks once after upgrade.
