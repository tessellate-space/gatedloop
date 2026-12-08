# Design

## Context

See proposal.md, Why. Reproduced on `origin/main` at v0.14.0 (2b9fc8d):

- `gates tests check --ref c59f5d9 --change prompt-evals` fails task 3.1 with the
  forge's text.
- `gates tests check --ref HEAD --change prompt-evals` fails 3.1 the same way. It also
  fails `tests/test_eval_prompts.py` and `tests/test_release_prompts_changed.py`, which
  later changes edited through their own approved plans.

The cause is in `_task_completion`. It walks `merge-base(target, sha)..sha` first-parent.
On a commit the target contains, the merge-base is the commit itself, the walk is
empty, and `tick_at` is empty. A defect at a task the branch had completed then reads as
a defect in flight. `_reopened_tasks` returns nothing, and condition 3 asks for a red run
after the re-placement, which cannot exist. The same emptiness makes a halt at a
completed task void its placement. Any change whose ledger carries a halt or a defect at
a completed task fails this way after a squash.

Who evaluates the lock at a commit (`_lock_at_commit`):

| Reader | Commit | Change(s) |
|---|---|---|
| `gates tests check --ref` | any | the branch's change, or `--change` |
| `gates marker publish tests` | a PR head, a record-merged head | every active change in the tree (`_active_changes_at`) |
| push gate (`_push_tree_problems`) | the pushed commit | changes the push carries in (`_push_changes`) |
| `gates merge` step 1 | `refs/heads/<change>` | the change |

Staged `gates tests check` (the commit hooks) calls `_lock_problems` directly and judges
only the checked-out change.

## Goals / Non-Goals

Goals: no commit fails `gatedloop/tests` for a change that is already merged. A change
named explicitly after its merge is not judged against a history it no longer has.

Non-goals: changing any condition of the lock for a change in flight; changing when
record-merged archives; making the completion walk read history a squash discarded.

## Decisions

### D1. The lock ends at the merge, and the target's ledger says when

A change is **merged as of commit S** when the merge target resolves, S shares a
merge-base B with it, and the change's ledger in B's tree carries a `tests-handoff` row
(`_authoring_state` of those rows is not `None`). `_lock_at_commit` checks this after it
finds a handoff at S, and before any condition. A merged change returns a result with
no problems and no verified tasks, and is marked released.

Why the handoff on the target is the signal: a handoff row is written only on the
change branch, by `gates tests handoff` or `gates tests adopt`, during implementation.
The plan PR carries the change's plan-loop rows (`plan-round`, `plan-review`,
`approval-local`) and never a handoff; on `main` at the last attestation (503cf8d),
`eval-reliability`'s ledger holds exactly those. So a handoff reaches the target only
inside the change's own squash, or in a local `gates merge`'s single push. After that,
the change's branch history is gone from every commit built on the target, and the
lock has done its job. Step 1 of `gates merge` proved it on the head in both modes, and
the forge's `gatedloop/tests` on the change's own PR head required it.

The merge-base, not S itself, is read so that the answer depends on what the target
holds:

- the squash commit on `main`: B is the commit itself;
- a PR synced past the squash: B is the sync point;
- a change branch: B is its fork or last sync point, which holds no handoff of its own
  change, so its own lock is judged as before, on every commit.
- an old commit from before the squash (`--ref <old head>`): B predates the squash, the
  branch history is still walkable, and it is judged as before.

### D2. No target, no release

When no merge target resolves, or S shares no merge-base with it, nothing is released.
The change is judged as before, and where the walk is needed it refuses with lock-parity
D2's cause. A release is a pass, and a pass must never come from an unreadable history
(`fail-loud-gates`).

### D3. Every reader at a commit, through one place

The check lives in `_lock_at_commit`, so all four readers in the Context table reach
the same verdict on the same commit (lock-parity's goal):

- `marker publish tests` leaves a released change out of the authored set. When no
  change in the tree is judged, its description reads `tree <hash> (no authored tests)`,
  as it does today, which `check-remote` already parses.
- `tests check --ref` prints a pass that names the release:
  `gatedloop: tests check — '<change>' is merged into '<target>' as of <B12> (its
  handoff is on the target): the lock held on its branch and ends at the merge; nothing
  to verify at <S12>`. Exit 0.
- The push gate and the merge head proof call the same function, so they get the same
  release, but the spec promises it only for `tests check --ref` and `marker publish
  tests`, the two readers the window reaches. The push gate's `_push_changes` already
  leaves out a branch the target's remote-tracking ref holds, so a merged change does not
  reach it. The merge head proof runs on a change about to be squashed, whose handoff
  the target does not yet hold; a second `gates merge` of a change already merged is not
  a flow the loop has. Neither gets a scenario, and no task tests them.

Staged `gates tests check` is not touched. It runs on a live change branch, whose
merge-base never holds its own handoff.

### D4. The public contract does not move

No flag, subcommand, ledger field, status context, exit code or manifest key is added.
`tests/contract.json` and `tests/parser-structure.json` stay as they are. No existing
test pins a failure at a commit whose merge-base holds the change's handoff: the full
suite ran green against a prototype of D1 in `_lock_at_commit` (the only two failures
were a scratch copy's missing `v0.13.0` tag). So task 1.1 rewrites no existing test. The only
visible change is the pass line in D3 and a pass where there was a failure. This is
recorded because 0.15.0 precedes 1.0: nothing here widens the frozen surface.

## Alternatives considered

The issue asked three questions.

- **Skip a change whose merge row is recorded.** In pull-request mode the `merge` row
  arrives with record-merged's archive PR, the same commit that archives the change.
  That is exactly the end of the window, so this closes nothing. A squash "recorded on
  the target" with no row is D1, read from the handoff instead.
- **Accept a reopened task's green after placement, as the branch does.** Without the
  history, the lock cannot tell a reopened task from one implemented before its tests
  were placed. Accepting the green would weaken red-before-green for every change in
  flight, to fix a check that should not run at all. It also leaves the second failure
  on today's `main`: tests later rewritten through their own plans.
- **Judge only the PR's own change in `marker publish tests`.** This needs the forge's
  head branch name (CI checks out a detached sha), and it gives `tests check --ref` and
  the publisher different verdicts on the same commit, which lock-parity removed. It
  also leaves the named archived change failing. D1 covers the PR case, because a
  synced PR's merge-base holds the other change's handoff.
- **Archive in the same squash.** Impossible in pull-request mode: the forge makes the
  squash, and record-merged archives it afterwards by design (merge-pull-request D3).

## Risks / Trade-offs

- [A change branch that keeps committing after its squash merged, and syncs `main`
  back in] → its lock is released from the sync on. The change is merged; further work
  is a new change with its own plan, so this releases nothing a gate still needs.
- [A stacked branch cut from another change's unmerged branch] → its merge-base with the
  target holds no handoff of the other change, so both changes are judged as today.
- [The target moved since CI fetched it] → B is read from the fetched target. A target
  fetched before the squash releases nothing, so the check is no less strict than today.
