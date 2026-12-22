# Proposal

## Why

Fixes #423. `gates tests handoff` accepts a full handoff that holds nothing for a task tagged `[oracle: none]`, or `[oracle: <gate> preserve]`, although the plan says that task's handoff is its `NO-TESTS` reason and nothing else. The commit check does require the reason ("task N.M: the handoff has neither tests nor a NO-TESTS reason for it"), but only once that task's implementation is staged. So the omission surfaces as a `missing-oracle` halt at the task's own commit, often the change's last task, after its final e2e run, when the test author finished long before. The handoff, its `--dry-run` and the plan loop's preflight dry run all have what they need to say so at authoring time.

This passes the rejection test as "makes a stated guarantee enforceable": the guarantee that a none or preserve task holds its `NO-TESTS` reason is already stated by the brief, the test-author prompt and the commit check; this moves the check to the point where the author can still act on it. It authors no artifact and names no stack command.

## What Changes

- **A full handoff refuses an open none or preserve task with no reason.** `gates tests handoff <change>` without `--task` refuses, writing nothing, when a task tagged `[oracle: none]` or `[oracle: <gate> preserve]` that is not checked in the change's `tasks.md` holds neither tests nor a `NO-TESTS` reason. The refusal names every such task in the commit check's words, `task <N.M>: the handoff has neither tests nor a NO-TESTS reason for it`, followed by the handoff's remedy: write the reason to `<holding area>/<N.M>/NO-TESTS`. The commit check and the handoff build that sentence from one helper, so the wording cannot drift.
- **The dry run refuses alike.** `gates tests handoff <change> --dry-run` runs the same check against the preflight store, so the plan loop's `dry-run` checker (`gates plan record --checker dry-run`) records it as a finding before approval.
- **Unchanged:** a `--task <N.M>` handoff (it already refuses a task whose directory holds nothing, and states only that task); a completed (checked) task, which is never in flight again unless a defect reopens it through a `--task` re-handoff; gate-tagged and untagged tasks with nothing held (see design, Non-Goals); `gates plan check`, which reads the plan and not the store; the commit check's behaviour.
- **The docs follow.** SETUP.md's list of what the handoff refuses, README.md's `test-author` row and the test-author agent's list of handoff refusals name the new refusal.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `test-discipline`: the handoff refuses an open `none` or `preserve` task that holds no `NO-TESTS` reason, in a full handoff and its dry run.

## Impact

- `bin/gates`: `_tests_handoff` (a new full-handoff check after the oracle contradictions), a new shared helper for the "neither tests nor a NO-TESTS reason" sentence, and the commit check's in-flight branch in `_lock_problems` using it.
- `agents/test-author.md` (§7), `SETUP.md`, `README.md`, `docs/candidates.md` (the gate-tagged and untagged case, deferred).
- `tests/`: one new module, `tests/test_handoff_none_reason.py`. No existing module rewrites (the full suite was run against a throwaway copy of the shim carrying the refusal, and none broke).
- Upgrade: a change mid-flight whose recorded handoff already lacks a none task's reason is unaffected until it is handed off again in full; the commit check still catches it at that task, as now.
