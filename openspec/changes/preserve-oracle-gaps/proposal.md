# Proposal

## Why

The convention review of `preserve-oracle` (#295) left four follow-ups, filed as #297. Two are places where the preserve lock passes when it should refuse, one is a fix that has no regression test, and one is a commit that went through without the review the loop requires:

- **A parentless commit's fix has no test.** `git diff-tree --root` printed the commit id first, which shifted every later field and dropped a parentless commit's test paths from the preserve lock. #295 fixed it with `--no-commit-id`, but nothing would catch the bug coming back.
- **`--ref` skips a checked preserve task that no walked commit ticks.** `_preserve_ref_problems` moves on, without a word, when a preserve task is checked at the ref but no walked commit ticks it. `preserve-oracle` D5 asks for a defensive refusal there, unless the task was already checked at the walk's seed.
- **An unreadable object reads as a deleted path.** `_path_state` returns `None` both when a path is absent and when git cannot read the tree. At a sync merge, an unreadable second parent then matches a path the merge deleted, and the path is dropped as the sync's own. A partial or treeless clone is enough to cause this. The staged-side helper, `_sync_own_paths`, has the same conflation in its `state_in`.
- **A task commit doesn't need a review row.** During `preserve-oracle` task 4.1, `gates review record` failed and the task commit went through anyway, because the commit hooks check only the `ci` marker. The loop says the gate is `ci` green **and** a clean review before the commit. No check enforces the second half.

## What Changes

- **A regression test for the parentless-commit fix.** A preserve task's range holds a parentless commit that edits a test path. The lock refuses in staged mode and under `--ref`.
- **`--ref` never skips a checked preserve task.** A preserve task checked at the ref and not checked at the seed, with no walked commit ticking it, is refused, naming the task and the ref. `_Completion` records the tasks checked at the seed so the exception can be read rather than inferred.
- **The sync rule reads absence and read errors apart.** One helper reads a path's state in a tree as `(object id or absent, readable)`, using `git ls-tree`, which exits non-zero when it cannot read a tree and prints nothing for an absent path. In the preserve walk an unreadable state refuses, naming the task and the commit, the way an unreadable tree already does. In `_sync_own_paths` an unreadable state means the path is not the sync's own, so it keeps counting as implementing.
- **Under `loop.review: isolated`, a commit that ticks a task needs that task's review.** `gates discipline check-commit`, which both commit hooks run, refuses a commit on a change branch whose staged `tasks.md` ticks a task unless that task's latest review row is clean, `via: subagent`, and on the staged tree, ledger aside. `gates merge` step 1 under `isolated` also refuses a task ticked on the branch with no clean review row. Under `recorded`, the default, nothing is refused: step 1 prints how many ticked tasks have no clean review, next to its inline count.
- **The prompts and docs say so.** `skills/tdd-apply/SKILL.md` 5f, `agents/tdd-implementer.md`, SETUP.md's `loop.review` section, the README's review bullet and the schema's `loop.review` description. An adoption item `review-at-commit` (0.15.0) tells a project that already set `loop.review` what `isolated` now also refuses.

Not in this change:

- #309, the implementer recording a clean review itself after the reviewer returned no verdict. That is about whether a `via: subagent` row is the subagent's own verdict, and another plan covers it. This change only requires that a row exists. Design D5 sets out the split.
- Requiring a review under `recorded`. That would be new default behaviour, which stays opt-in. Revisiting the default is review-provenance D6's "revisit at 1.0" decision, not this change's.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `test-discipline`: a parentless commit in a preserve task's range is judged by its whole tree; a checked preserve task that no walked commit ticks is refused under `--ref`; a sync's own path is decided only on states git could read.
- `review-provenance`: under `loop.review: isolated`, a commit that ticks a task needs that task's isolated clean review on the staged tree, and the merge refuses a ticked task with no clean review; under `recorded`, the merge reports the missing ones.

## Impact

- `bin/gates`: `_Completion` and `_task_completion` (the seed's checked set), `_preserve_ref_problems`, `_path_state` replaced by a readable-aware helper used by `_commit_test_changes` and `_sync_own_paths`, `_check_commit_verdict` (the review condition), `_merge_prove_head` (the missing-review count and refusal).
- Tests, stdlib and offline: new modules for the parentless commit, the unticked-at-ref refusal, the unreadable-object cases, the commit's review condition and the merge's missing-review check.
- Prompts: `skills/tdd-apply/SKILL.md` 5f and `agents/tdd-implementer.md`'s review bullet.
- Docs and data: SETUP.md, README.md, `schema/gates.schema.json`'s `loop.review` description, `adoption/catalog.json`.
- The public contract (`tests/contract.json`) does not change. No subcommand, option, ledger field, manifest key or exit code is added. The `loop.review: isolated` value gains a refusal, which the schema description, SETUP.md and the adoption item state.
