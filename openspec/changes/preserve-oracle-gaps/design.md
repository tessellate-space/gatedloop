# Design

## Context

See proposal.md, Why. The shim at the base (v0.14.0), as it bears on each follow-up:

- **The walk and the parentless commit.** `_commit_test_changes(root, commit, counts)` lists a commit's changes with `git diff-tree -r --no-renames --name-status -z <first parent> <commit>`, or, for a commit with no parent, with `--no-commit-id --root <commit>`, which reports every path in the commit as added. Without `--no-commit-id`, `--root` prints the commit id as the first NUL-separated field, every (status, path) pair shifts by one, and no path is reported. A first-parent walk (`_task_completion`: `git rev-list --first-parent --reverse <merge-base>..<ref>`) reaches a parentless commit only when the lane's first-parent chain holds a root commit, for example an orphan commit later merged with the target as its second parent. The walk seeds with the first walked commit's first parent, and falls back to the merge-base when that commit has none.
- **`--ref` and an unticked checked task.** `_preserve_ref_problems` judges each preserve task at `completion.commits[completion.tick_at[task]]`. `tick_at` is set only for a walk index above 0, the first commit at which the task is checked. When `tick_at` has no entry, or one past the walked commits, the task is skipped with no message. `preserve-oracle` D5 calls that state unreachable after a walk that ran, and asks for a defensive refusal there anyway, "unless the walk succeeded and the task was already checked at the seed". `_Completion` keeps `checked_at_ref` but not the seed's checked set, so that exception cannot be checked today.
- **Absence and read errors.** `_path_state(root, tree_ish, path)` runs `git rev-parse --verify --quiet <tree_ish>:<path>` and returns `None` on any non-zero exit, which covers both an absent path and an object git cannot read. At a qualifying sync merge, `_commit_test_changes` drops a path when its state at the merge commit equals its state at the second parent or in the `git merge-tree --write-tree` result. A path the merge deleted (`None`) therefore matches a second parent git could not read (`None`), and the path is dropped as the sync's own. `_sync_own_paths` (the staged half, `sync-merge-lock`) has the same conflation in its local `state_in`: a staged deletion matches an unreadable `MERGE_HEAD`. `git ls-tree -z <tree_ish> -- <path>` tells the two apart. It exits 0 with no output for an absent path and exits non-zero when it cannot read a tree on the way, which `_tree_blobs` already relies on for whole trees.
- **The commit gate and the review.** Both commit hooks (`hooks/gate-commit.sh` and the git-layer `templates/git-hooks/pre-commit`) run `gates discipline check-commit <tree>`, then `gates tests check`. `_check_commit_verdict` allows a planning-grade or a ledger-grade commit outright and otherwise needs a `ci` marker for the staged tree (or a `unit` one under `loop.ci-at: ready`). It never reads a `review` row. That is deliberate: the comment above `REVIEW_VERDICTS` (loop-hardening D1) says that blocking a commit on a self-recorded verdict "would enforce only that a command was typed", and `review-provenance` lists "making [review] block commits" as a non-goal. Since `review-provenance`, a row can say `via: subagent`, which the host's `SubagentStop` record backs, not the caller. `gates merge` step 1 under `loop.review: isolated` refuses a task whose latest clean review is inline, and states that "a task with no clean review is not this check's concern". So under `isolated`, skipping the review costs less than running it inline.
- **What the loop stages before the review.** `skills/tdd-apply/SKILL.md` 5f stages the task's files and its `tasks.md` tick before the commit gate's run, dispatches the review on that index, and records the verdict. Only the ledger row is staged after that (5h). A `review` row's `tree` is `git write-tree` of the index when it is recorded. `_normalize_tree` removes `.gatedloop/runs/` from a tree, so a ledger row staged later does not change what a marker compares.

## Goals / Non-Goals

**Goals:**

- the parentless-commit fix has a test that fails if the fix is reverted;
- no preserve task checked at the ref is skipped without a word under `--ref`;
- a sync's own path is decided only from states git could read;
- a project that chose `loop.review: isolated` cannot commit a task without that task's isolated clean review on the committed tree, and cannot merge a ticked task that has no clean review.

**Non-Goals:**

- **#309.** Whether a `via: subagent` row records the verdict the subagent itself returned is #309's subject, planned separately for 0.15.0. D5 sets out the split.
- **A review requirement by default.** Under `recorded` (the default) nothing new refuses. Making `isolated` the default is review-provenance D6's "revisit at 1.0", left to that decision.
- **Judging a review's quality.** This change checks only that the row exists, is clean and matches the tree, as review-provenance does.
- **The forge.** The commit condition is local, like the preserve 4b tree compare. `--ref` and the `gatedloop/tests` status are unchanged. The merge-side check (D4) is by task, not by tree, the same parity D5 of `preserve-oracle` declares.

## Decisions

### D1. The parentless commit gets a characterization test, in both modes

The fix is already in `_commit_test_changes`, so the test pins behaviour the shim already has: its first run passes (`[oracle: unit characterization]`). The history is the shortest one in which a first-parent walk reaches a parentless commit inside a preserve task's range:

1. The plan's first task is the preserve task (a `tasks` override of the preserve fixture), so no other task's tick can set S past the parentless commit.
2. After `gates task start 1.1`, the lane's tree (the ledger row included) plus an edit to `tests/test_parser.py` is committed as an orphan, R (`git commit-tree` with no parent).
3. A merge M with first parent R and the merge target's tip as its second parent (`git commit-tree -p R -p main`, with R's tree) becomes the lane's head. The walk is then `base..M` = R, M, seeded with the merge-base, because R has no first parent.

R is diffed with `--root`, so every path in it is added. The lock must refuse and name `tests/test_parser.py`: in staged mode, with 1.1's tick staged and green, and under `--ref` at a commit that ticks 1.1 on top of M. Reverting `--no-commit-id` makes the walk report nothing for R, and both assertions fail. That is what makes this a regression test.

### D2. `--ref` refuses a checked preserve task that no walked commit ticks

`_Completion` gains `checked_at_seed`, the tasks checked at walk index 0, set by `_task_completion` from the checked ids it already reads at that index. It is empty when the walk falls back (`walked` false). With a walk that ran but found no commits, the ref is index 0, so `checked_at_seed` equals `checked_at_ref`, which matches D5's "a walk with no commits makes the ref its own seed". The constructor takes it as a keyword argument with an empty default, so its other callers are unchanged.

In `_preserve_ref_problems`, after the existing `walked`-false branch, a preserve task is refused when all of these hold:

- it is in `checked_at_ref`;
- it is not in `checked_at_seed`;
- `tick_at` has no entry for it, or the entry is not a walked index.

The refusal reads: `<label> and checked at <ref>, but no commit the lock walked up to <ref> ticks it, and it was not checked at the walk's seed — refusing rather than skipping it`. A task not checked at the ref, or checked at the seed, is skipped as today. This replaces the silent `continue`. With a walk that ran, git cannot produce this state (D5's argument), so it is tested by calling `_preserve_ref_problems` directly with a constructed `_Completion`, loaded through `SourceFileLoader` as other shim-level tests do. That D5 skipped this test is #297's point 2: a defensive branch with no test is the one a later edit removes unnoticed.

### D3. One state reader, which reports a read error apart from absence

`_path_state` is replaced by `_tree_path_state(root, tree_ish, path) -> tuple[str | None, bool]`. It returns `(object id, True)` when the path is present, `(None, True)` when it is absent, and `(None, False)` when git could not read a tree on the way. It runs `git --literal-pathspecs ls-tree -z <tree_ish> -- <path>`:

- a non-zero exit means unreadable;
- empty output means absent;
- otherwise it takes the entry whose path equals `path` exactly, and returns its object id, or absent when no entry has that path.

A path that is a directory in that tree yields the tree's id, which never equals a blob, so it is not the sync's own. That fails closed.

- **In the preserve walk** (`_commit_test_changes`), each changed test path at a qualifying sync merge is read at the merge commit, at the second parent and, when `merge-tree` produced one, in its result. If any of these reads is unreadable, the function returns `([], False)`. Both callers already turn that into a refusal naming the task and the commit ("git could not list a tree of `<commit>`"), so no new message is added, and the existing scenario "A tree that cannot be read" covers it. A refusal is chosen over charging the path, because charging it would name a `deleted` or `modified` change that git never actually showed.
- **In `_sync_own_paths`**, `state_in` becomes the same reader. A candidate state that could not be read never matches, so a path whose only match would be an unreadable state is not the sync's own, and it keeps counting as implementing. This function returns a set and has no refusal channel. "Not the sync's own" is already its fail-closed answer, the one it gives when `git ls-files` fails. For a preserve task in flight, such a path is then judged by 4a's staged part and refused as a change to a test path.

`merge-tree` failing on an unreadable object is unchanged: it exits neither 0 nor 1, and only the second-parent candidate applies (preserve-oracle D4).

The `sync-merge-lock` reader is fixed together with the preserve one because they are the same rule. `preserve-oracle` D4 calls the helper rather than copying it, so the lock has one notion of a sync, and fixing only one copy would give it two.

### D4. Under `loop.review: isolated`, a ticking commit needs its task's isolated review

**At the commit.** In `_check_commit_verdict`, after any grade has allowed the commit (planning-grade, or a `ci` or `unit` marker), a review condition applies when all of these hold:

- `loop.review` is `isolated`;
- the current branch names an active change (`_current_branch` and `_is_active_change`, as `_unit_commits_allowed` reads them). This leaves out `main`, a `plan/*` branch and the detached HEAD `gates merge` commits on;
- the staged tree holds the change's `tasks.md`.

The tasks the commit ticks are `_checked_task_ids(<tree>:tasks.md) − _checked_task_ids(HEAD:tasks.md)`, read with `_blob_at`. For each one, the latest row in the change's ledger with `gate: review`, that `task` and a `scope` other than `authored` must:

- exist;
- have `exit: 0`;
- have `via: subagent`;
- have `_normalize_tree(root, row["tree"]) == _normalize_tree(root, tree)`.

Every failing task is named in one refusal. It opens with `gatedloop: \`loop.review: isolated\` refuses a commit that ticks a task without its clean isolated review:`, then one line per failing task, `  - <N.M>: <reason>`, where the reason is one of `no review recorded`, `findings` (the latest review had findings), `ran inline`, or `another tree` (it was on another tree), then one remedy line that names no task id. The remedy is: stage the task's changes and its tick, dispatch the `convention-review` subagent, run `gates review record clean --task <N.M>`, then commit. The verdict is exit 1 with no token, so both hooks deny the commit. It applies on the planning-grade path too: a task whose whole diff is under `openspec/**` or the rules-doc (a plan-text or conventions task) is committed planning-grade, and exempting it would let a ticking commit skip the review by touching only those paths. A ledger-grade commit stages only `.gatedloop/runs/**`, so it never ticks a task and the condition never applies to it. The condition runs inside `check-commit` rather than as a new subcommand, so both hooks get it without a change and the public contract stays the same. A commit that ticks nothing passes as today. That includes an authoring commit, a re-handoff, a halt and a sync, which brings the target's `tasks.md` with `HEAD`'s ticks. `gates merge`'s own commits run on a detached HEAD or on the target, so the condition does not apply to them.

**Why `isolated` and not a new value.** `isolated` already means that every clean review must have run as the subagent. A task with no review at all is weaker evidence than an inline one, so an `isolated` that refuses inline but accepts nothing would reward skipping the review. Refusing the missing review is what the adopter chose when they set `isolated`. The commit is the earliest point at which the loop's rule ("ci green **and** review clean before the commit") can be checked, and it is where #297 point 4 was seen to fail. A new value such as `required` would split one policy in two with no case for wanting only half of it.

**Why not under `recorded`.** A commit refusal by default is new adopter-facing behaviour, which stays opt-in. On a host without nested subagents every review is inline, and a default that refused inline reviews would refuse every commit there. A default that refused only a missing row would enforce "a command was typed", which is loop-hardening D1's objection, unchanged.

**At the merge.** In `_merge_prove_head`, next to the inline check, the tasks ticked on the branch are those checked in the head's `tasks.md` (`refs/heads/<change>`) and not in the merge target's copy. When the target's copy cannot be read, every task checked at the head counts. A ticked task with no `review` row that has `exit: 0` and that `task` (scope other than `authored`) is:

- **under `isolated`**, one problem: `gatedloop: \`loop.review: isolated\` refuses a ticked task with no clean review: <N.M>[, <N.M>]` followed by `-> run each as the \`convention-review\` subagent (staged index, then \`gates review record clean --task <N.M>\`), then merge.`;
- **under `recorded`**, counted in one advisory line, printed only when the count is above 0: `gatedloop: merge — <n> ticked task(s) have no clean review (loop.review: recorded; set isolated to refuse them)`.

No tree is compared at the merge. That is the same parity the inline check keeps, and the commit hook is where the tree is exact. The merge-side check catches a ticking commit that the hooks never saw, such as one made outside an agent session and pushed to the lane.

### D5. How this divides the work with #309

#309: the reviewer returned no verdict, the implementer judged the diff itself, ran `gates review record clean`, and the row read `via: subagent` because a subagent had stopped on that tree. Its proposed fix is a re-dispatch-then-halt rule in the prompts and a binding between the recorded verdict and the subagent's own output.

- **This change** answers "must a clean review row exist, isolated, on the committed tree, before a ticking commit?" It reads the fields `review-provenance` already writes (`exit`, `via`, `tree`, `task`, `scope`) and changes neither `gates review record` nor `gates review provenance`.
- **#309** answers "does a `via: subagent` row carry the subagent's verdict?" It owns `cmd_review`, the provenance row and the prompts' no-verdict route.

Each closes a gap the other leaves. Without #309, a self-judged clean row passes D4's check. Without this change, no row at all passes the commit. If #309 lands first and narrows when `via: subagent` is written, D4 inherits that with no edit, because it reads `via` as written. If #309 adds a field, D4 ignores it. Whichever change lands second syncs the target and re-runs its tests. Neither changes the other's functions. The two prompt edits touch the same 5f bullet in `skills/tdd-apply/SKILL.md` and the same review bullet in `agents/tdd-implementer.md`. This change adds one sentence about the commit refusal, and #309 adds the no-verdict route, so a textual conflict there is resolved by keeping both sentences.

### D6. The prompts, the docs and the adoption item

- `skills/tdd-apply/SKILL.md` 5f, "record the verdict" bullet, and `agents/tdd-implementer.md`'s review bullet gain one sentence: under `loop.review: isolated`, the commit hooks refuse a commit that ticks a task until the task's latest review row is clean, `via: subagent`, and on the staged tree, so record the verdict before the commit and stage nothing after the review but the ledger row. `agents/tdd-implementer.md`'s halt table, the only one, gains a row: under `loop.review: isolated`, a ticking commit refused because no `convention-review` subagent can run on this host → `environment`, detail `review-at-commit <N.M>: no reviewer subagent`. A refusal for any other reason (findings, another tree) is fixed in the loop, never halted on.
- `SETUP.md`'s `loop.review` section replaces "A task with no clean review is not this check's concern" with D4's commit condition and merge check under `isolated`, and the advisory line under `recorded`. The README's "How each convention review ran" bullet gains the clause: "`isolated` also refuses a commit that ticks a task until that task's clean `via: subagent` review is on the staged tree, and a merge of a ticked task with no clean review; `recorded` reports the missing ones at merge". The description of `loop.review` in `schema/gates.schema.json` says what `isolated` now also refuses. The key, its values and its default do not change.
- `adoption/catalog.json` gains `review-at-commit`: `since: 0.15.0`, detector `decision-only`, a `confirm` action, and `applies_when` set to `{kind: manifest-key, key: loop.review}`, so only a project that already set the key is asked. Its detail says that from 0.15.0 `isolated` also refuses a commit that ticks a task without that task's isolated clean review on the staged tree, and a merge of a ticked task with no clean review, that `recorded` refuses neither, and that a session still on 0.14.0 does not check it. A project that set the key in 0.14.0 chose a narrower `isolated`, so it is told once rather than finding out at a refused commit.

## Public contract

`tests/contract.json` does not change. No subcommand, option, ledger field, manifest key, exit code, status context or document key is added or removed. The `loop.review` key keeps its values and default. What `isolated` refuses grows, which the schema description, SETUP.md, the adoption item and the CHANGELOG state. The release notes must call it out for adopters who set `isolated` in 0.14.0.

## Interactions

- **#309's plan** (D5): disjoint functions, and adjacent sentences in two prompts.
- **`sync-merge-lock`** (archived): `_sync_own_paths` keeps its contract. Only the comparison of an unreadable candidate changes (D3).
- **`preserve-oracle`** (archived): D2 implements its D5 refusal as written, with the seed exception made checkable.

## Risks / Trade-offs

- [An `isolated` adopter on a host that loses nested subagents mid-change] → its task commits are refused, not just its merge. The implementer halts on `environment` at the first ticking commit instead of finishing and failing at the merge. That is earlier and cheaper. The remedy is the one review-provenance already gives: re-run the review as the subagent, or move to `recorded`.
- [A review recorded, then a source edit staged] → refused as "on another tree". That is the point: the review saw a different tree. The loop's order (stage, gate, review, record, commit) already avoids it.
- [`git ls-tree` per path at a sync merge] → one process per changed test path at a qualifying merge, the same count as the `rev-parse` it replaces.
- [The merge-side check reads the target's `tasks.md`] → when the target has moved and amended the plan, the head's ticks are compared with a different task list. A task only the head has is counted as ticked on the branch, which errs toward asking for a review.
- [#309 lands after this] → a self-judged `via: subagent` row satisfies D4 until then. That is stated, not hidden: D4 makes the row required, and #309 makes it honest.

## Migration Plan

Additive for every project except one that set `loop.review: isolated` in 0.14.0. Such a project's next ticking commit needs its task's isolated clean review on the staged tree, and its next merge needs a clean review for every ticked task. A change in flight under `isolated` with tasks committed without a review is refused at the merge until each of those tasks gets a clean review row. A review of the head, recorded with `--task <N.M>`, satisfies the merge, which compares no tree. Rollback is a revert. No data format changes.
