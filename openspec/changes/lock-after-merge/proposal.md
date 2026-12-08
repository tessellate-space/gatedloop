# Proposal

## Why

In pull-request mode, `main` goes red between an implementation's squash merge and its
archive (issue #298). After `prompt-evals` (#272) was squash-merged, `gatedloop/tests`
failed for the squash commit and for every pull request synced past it (#295):

```
gatedloop: authored tests check failed for 'prompt-evals' at c59f5d971c5e:
  - task 3.1: no failing `unit` run is recorded after its tests were placed — red before green is required.
```

The lock judges a change from its ledger and from its branch's history: the completion
walk reads which tasks were ticked before a halt or a test defect. A squash leaves the
ledger on `main` but drops the history. Task 3.1 was completed, then reopened by a test
defect. It was re-placed, and its next `unit` run passed against code that already
existed. On the branch the walk sees the reopen, so the first placement's red run is
the record, and the lock held. On `main` the walk has nothing to walk. 3.1 reads as
never completed, the reopen is lost, and red-before-green fails.

The status stays red until record-merged's archive PR (#296 here) lands and takes the
change out of the tree's active set. Every pull request opened or synced in that window
gets a red `gatedloop/tests` for a change it never touched. The window closes, but a
named change still fails afterwards: `gates tests check --ref HEAD --change
prompt-evals` on today's `main` fails 3.1 the same way. Two of its placed tests now
also differ, because later changes rewrote them through their own plans.

## What Changes

- The lock ends where a change's implementation reaches the merge target. When the
  target, at its merge-base with the evaluated commit, already carries the change's
  test handoff (a `tests-handoff` row in the change's ledger), the change is merged. The
  lock does not judge it at that commit, and says so: it held on the branch, and
  `gates merge` proved it on the head before the squash.
- `gates tests check --ref` and `gates marker publish tests` apply this, through
  `_lock_at_commit` (the push gate and the merge's head proof share that function, but
  never reach a merged change; design D3). A pull request synced past another change's squash publishes
  `gatedloop/tests` from its own change alone. A change still being implemented is
  judged exactly as before, on every commit of its branch.
- Where no merge target resolves, or the commit shares no merge-base with it, nothing
  is released. The change is judged as before, and an unreadable history still refuses
  with its cause (`lock-parity` D2).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `test-discipline`: the lock at a commit releases a change whose implementation the
  merge target already holds.

## Impact

- `bin/gates`: `_lock_at_commit` (one new check before the conditions), one helper that
  reads the change's ledger at the merge-base, and the summary line naming the release.
  `_lock_problems`, the completion walk and staged `gates tests check` are unchanged.
- Tests: a new module covering the squash, a synced pull request, a named archived
  change, a change still in flight, and no merge target.
- Docs: SETUP's `tests check --ref` paragraph and `gatedloop/tests` text, and
  AUTOMATION's lock row, say when the lock ends.
- Public contract: unchanged. No flag, subcommand, ledger field, status context or exit
  code is added, so `tests/contract.json` does not move. A commit that passed still
  passes. One that failed only because a merged change's history was gone now passes.
- Adopters: nothing to adopt. The shipped workflow needs no change.
