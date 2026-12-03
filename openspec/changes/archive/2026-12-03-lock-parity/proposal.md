# Proposal

## Why

The authored-test lock gives different verdicts on the same commit depending on where it
runs. Two pull requests passed every commit hook and were then refused by the forge's
`gatedloop/tests` status: #255 ("task 1.1: no failing `unit` run is recorded after its
tests were placed") and #257 ("no placement of it is in force (a defect or halt voided
it)"). Both were recovered by hand, with rows the lock did not need. Issue #251 also
records two sync merges the lock refuses with a message that names the wrong route.

Re-running both forge checks against the real commits gives the cause. It is not what
the lanes guessed (a red run lost in a sync, a re-handoff voiding a placement). The
forge checks out a detached head with no `origin/HEAD` and no local `main`, so the shim
resolves no merge target. The lock's completion walk (which tasks were ticked before a
halt or a defect) then reads nothing as completed:

- a halt at a completed task voids its placement (#257);
- a defect at a completed task no longer reopens it, so the red run from its first
  placement stops counting (#255).

Each commit passes with a merge target and fails without one. The lock degrades
silently, against `fail-loud-gates`, and on a forge it is stricter than on the laptop.

## What Changes

- The merge target also resolves from the remote-tracking `origin/main` or
  `origin/master` when `origin/HEAD` and both local branches are absent. A detached
  CI checkout of full history then resolves the same target a laptop does.
- When the lock needs the completion walk (a `halt` or `test-defect` row names a task)
  but cannot run it, because no merge target resolves or the head shares no merge-base
  with it (a shallow clone), it refuses and names the cause. It no longer reads every
  task as uncompleted.
- `gates tests check --task <N.M>` applies the red-after-placement condition to every
  task in force, as `--ref` does. The commit hooks already check every task. With this,
  no form of the local check passes a red-run gap that `--ref` refuses.
- A per-task re-handoff whose held tests are byte-identical to the placement a defect
  voided at a completed task keeps that placement in force. The handoff removes the
  task's holding files and says so. No re-place and no new red run are needed.
- During a sync of the merge target, a placed test whose sync result differs from its
  placed content, because the target changed it too, is refused with the sync's own
  route named: abort the merge, record the setup defect, re-hand off, re-place, then
  sync. The general "the implementer never edits an authored test" text is not used
  there. git's automatic merge of a placed test is never accepted silently.
- During a sync, a refusal caused by a restarted task's leftover placement (its placed
  test or holding-file removal, staged with the merge) names those paths and says to
  unstage them. A sync that stages only the merge's result after a fresh restart already
  passes. This change pins that with a test.
- A parity test runs `gates tests check` in the lane and `gates tests check --ref` in
  both the lane and a forge-like detached clone, on the same lane states. It requires
  one verdict across all three.
- `tdd-apply`'s sync paragraph, the implementer's copy of it, README's "How tests flow",
  SETUP and AUTOMATION describe the new behaviour.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `test-discipline`: the lock's completion walk refuses rather than degrades without a
  merge target. A byte-identical re-handoff of a reopened task keeps its placement.
  `--task` keeps the red-run condition for every task. A sync names the route for a
  placed test both sides changed and for a restarted task's leftovers. The lock gives
  one verdict on one commit wherever it runs.
- `gate-binding`: merge-target resolution falls back to the remote-tracking default
  branch.

## Impact

- `bin/gates`:
  - `_resolve_merge_target`: one added fallback.
  - `_task_completion` / `_lock_completion`: fail loud.
  - `_lock_problems`: the `--task` filter on condition 3; the sync-aware wording of
    condition 1 and of the in-flight half.
  - `_active_placements` / `_reopened_tasks`: the kept placement.
  - `_tests_handoff`: removing the holding files of a kept placement.
  - `_sync_own_paths`: exposes the merge in progress for the wording. Its exemption
    rule is unchanged.
- Tests: one new parity module; new cases in the sync-merge-lock and reopen modules.
  `tests/contract.json` is regenerated if the public surface moves.
- Prompts: `skills/tdd-apply/SKILL.md` and `agents/tdd-implementer.md` (the sync
  paragraph).
- Docs: README "How tests flow", SETUP (the guarantee table, the `gatedloop/tests` text),
  AUTOMATION (the lock rows).
- Adopters: a forge check that passed keeps passing. One that failed only for want of a
  merge target now passes, or, on a shallow checkout, fails with its cause named. No
  manifest key is added, and no ledger field.
