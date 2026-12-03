# Design

## Context

See proposal.md, Why. Issue #251 and its two comments report three symptoms, and the
brief that dispatched this plan named a cause for each. The plan re-checked each
against the code and against the real commits:

- **"The commit hook runs `_lock_problems` with `only` set to the current task."** It
  does not. `hooks/gate-commit.sh` and `templates/git-hooks/pre-commit` both run
  `gates tests check` with no `--task`, so `only` is `None` at commit and condition 3
  already covers every task in force. `only` is set only by a manual
  `gates tests check --task`.
- **#255, "a red run lost in a sync".** The red run (row 47 of plan-send-backs' ledger)
  is present at the refused head `ad9f9ec`. Task 1.1 had a `setup` defect after
  completion (row 66), a re-handoff and a re-placement (row 74). Under
  test-discipline's reopen rule, its first placement's red run is the record.
- **#257, "a byte-identical re-handoff voids the placement".** `_active_placements`
  never reads a handoff row. What voided task 2.1 at the forge was a `halt` (row 88) at
  a completed task, which must not void it.

Both forge refusals reproduce exactly with the plugin each PR shipped. Run
`gates tests check --ref <head> --change <c>` in a clone with no `origin/HEAD` and no
local `main`, which is what `actions/checkout` of a pull request's head sha leaves: it
fails with the forge's text. Set `origin/HEAD` and it passes. `_task_completion` walks
`merge-base(target, head)..head`. With no target it walks the head alone, so `tick_at`
is empty and no task is ever completed:

- a halt at a completed task then voids (#257);
- a defect at a completed task does not reopen it, so the red run from the first
  placement stops counting (#255).

The lock's other target readers degrade too:

- `_oracle_drift_problems` returns no problems (laxer);
- `_release_blocker` refuses with "the approved plan could not be read" (stricter);
- `_sync_own_paths` exempts nothing.

For the two sync refusals in the issue body, a scratch reproduction on the lock fixture
gives:

- **A restarted, unplaced task.** A sync that stages only the merge's result passes
  today (the sync-merge-lock exemption, as specified). The refusal appears when the
  halted attempt's leftovers are staged with the merge: the placed test at its placed
  content and its holding-file removal, which `gates attempt restart` counts as clean
  and leaves in the worktree. The lock then reports the leftovers under condition 1,
  condition 2 and the in-flight half, and none of the three messages names the cause.
- **A placed test both sides changed.** git's automatic merge equals neither the placed
  blob nor the target's. Condition 1 refuses it with the general "the implementer never
  edits an authored test" text, which names the wrong route for a sync.

## Goals / Non-Goals

**Goals:**

- On one commit, `gates tests check` at commit time (where the index is that commit's
  tree), `gates tests check --ref` on a laptop and `gates tests check --ref` in a CI
  checkout give one verdict, or the CI checkout refuses and names why it cannot judge.
- A sync's refusals name the sync's route.
- A byte-identical answer to a defect at a completed task costs nothing beyond the
  handoff.

**Non-Goals:**

- Reading the commit-time ledger from the index instead of the working file. The forge
  checks pushed heads, and every row is committed by then. A commit-time lock that
  ignored unstaged rows would refuse commits the head later satisfies, and nothing in
  #251 traces to it.
- Changing the sync-merge-lock exemption rule (which staged paths are the sync's own).
- Re-activating a placement on restart. lane-unstick D2 keeps that, and
  `human-attempt-grant` (#211/#213, unplanned) will revisit restarts.
- Changing the workflow files. The fallback in D1 makes the shipped and sample
  workflows resolve a target as they are, because both already fetch full history
  (`fetch-depth: 0`).

## Decisions

### D1. Resolve the remote-tracking default branch when nothing else resolves

`_resolve_merge_target` gains a last step. After `origin/HEAD`, local `main` and local
`master`, it tries `refs/remotes/origin/main`, then `refs/remotes/origin/master`, and
returns `origin/main` or `origin/master`. Its docstring lists the five steps in order.
Its failure reason, which its callers print, becomes "no origin/HEAD, local 'main' or
'master', or remote-tracking 'origin/main' or 'origin/master' found". No test pins the
old text. Every earlier step is unchanged, so a repository
that resolved a target before resolves the same one. Only a repository that resolved
none (the forge's detached checkout) gains one. That fixes all four target readers in
the lock at once, and the same holds for the shim's other callers.

*Alternatives.*

- A lock-local resolver: it would leave `gates merge`, the scoped selection and the
  audit reading a different target from the lock's on the same machine.
- Requiring `git remote set-head origin --auto` in the workflow: every adopter would
  have to edit their copy of the sample, and an unedited one keeps failing silently.

### D2. The completion walk refuses rather than degrades

`_lock_completion` runs the walk only when a `halt` or `test-defect` row names a task.
That does not change. When it runs and no merge target resolves, or the target and the
head share no merge-base, `_task_completion` raises a new `_CompletionUnavailable`. No
merge-base is the case for a shallow checkout and for unrelated histories. The new
exception is deliberately not a subclass of `_LedgerRewritten`: every caller that catches
that one today falls back to `_active_placements(rows)`, which is exactly the degraded
read this decision forbids. Its message names the cause and the remedy: fetch the full
history, or set `origin/HEAD` (`git remote set-head origin --auto`). The two causes
have distinct wording.

Every caller of `_lock_completion` handles it explicitly, and none reads every task as
uncompleted. The scope follows: while a `halt` or `test-defect` row names any task and
the walk cannot run, every `gates tests handoff` of the change is refused, including an
unrelated task's, a changed re-handoff and a `--dry-run`. So is `gates tests show`. A
laptop with a target never meets this. A forge checkout runs neither command.
The callers:

- **`_lock_problems`** returns the message as its single problem, as it does for
  `_LedgerRewritten`, so `gates tests check` and `--ref` refuse with it.
- **`_restore_no_tests`** (the per-task handoff's behaviour-free restore) refuses the
  handoff with the message and writes nothing.
- **`_tests_handoff`'s full-set dropped-task check** refuses the handoff with the
  message and writes no row.
- **`_tests_handoff`'s per-task kept-placement path (D4)** computes the reopened set, so
  it is a caller too. It refuses the handoff with the message, writes no row and
  removes no holding file, consistent with the full-set check. A per-task `--dry-run`
  walks too, and refuses with the message, writing nothing.
- **`_lock_at_commit`** keeps the refusal `_lock_problems` already put in `problems` and
  lists no verified or held tasks. Those lists appear only in a passing summary, and
  this result never passes.
- **`_tests_show_doc`** makes `gates tests show` exit 1 with the message, since a report
  whose placements are unknown would mislead.

The `_LedgerRewritten` fallbacks at the same call sites are left as they are. They are
outside #251, and that refusal already reaches the lock through `_lock_problems`.

`_release_blocker`'s no-target branch ("the approved plan … could not be read") becomes
unreachable from `_lock_problems`. A release only applies to a placement voided by a
`halt` or `test-defect` row naming a task, and that row triggers the walk, whose
refusal now comes first. The branch stays, as a defence: `_release_blocker` resolves
the target itself, and keeping a refusal there costs nothing, while removing it would
make the function's correctness depend on its one caller's ordering.
`test_release_voided_lock.py`'s `test_no_merge_target_resolves` now expects D2's
refusal.

This follows `fail-loud-gates` and gate-binding's "degrades loudly". The walk's only
input that cannot be read is the target, so refusing is the only honest verdict.

*Alternative:* treat every task as completed when the walk cannot run. That is laxer
than the laptop in the other direction, since a halt in flight would stop voiding.

### D3. `--task` keeps the red-run condition for every task (decision a)

Condition 3's red-after-placement loop drops its `only` filter, so it checks every task
in force, as `--ref` and the commit hooks do. `--task` still scopes condition 1's
placed-path checks, the tag-drift check and the in-flight half to the named task: those
are its purpose, a diagnostic for one task. The change cannot loosen anything, since no
hook passes `--task`. It closes the one way a local run could pass a gap `--ref`
refuses.

### D4. A byte-identical re-handoff of a reopened task keeps its placement (decision b)

A `test-defect` at a completed task reopens it (test-discipline, "A test defect at a
completed task reopens it"). `_reopened_tasks` records the voided placement's
`{path: blob}`. Suppose a later `tests-handoff` row with `task` equal to that task holds
`tests[task]` equal to that map: same paths, same blobs, no `no_behaviour` or
`characterization` entry for it. Then the voided placement is back in force from that
row:

- `_active_placements` treats it as active at the voided placement's index, so condition
  1 pins the same content and condition 2 expects no holding files;
- the red run from the first placement stays the record, unchanged from the reopen rule.

The rule holds with or without `--defend`. A defence is byte-identical by construction,
and a plain re-handoff that changes nothing says the same thing.

Every per-task handoff, a `--dry-run` included, computes the reopened set, so the walk
(and D2's refusal when it cannot run) applies to both. Only the removal is limited to
real handoffs. `_tests_handoff`, on recording such a row (never on a `--dry-run`, which
records no row), removes that task's holding files, as `gates tests place` would, and prints that the
placement stays in force with the paths to stage. Nothing is written to the placed
paths: they already hold the content, because the committed tree has held it since the
task's commit.

The rule is limited to reopened tasks. When a defect voids the task in flight, the
implementer discards the task's work (`git checkout -- .`), which takes the placed path
back to its base. A kept placement there would point the lock at content the tree no
longer holds, and its refusal would tell the implementer to stage a file it just
restored. Re-placing an in-flight task is one command in the same session. The PR's
Decisions taken section records this narrowing of decision (b) for the maintainer.

The lock computes the rule from rows alone, so `--ref` applies it identically. No
ledger field is added.

### D5. A sync names its route for a placed test both sides changed (decision c)

During a merge `_sync_own_paths` would accept: one incoming commit, reachable from the
target. In that state, condition 1's refusal for a placed path whose staged content
differs from its placed blob is reworded when the incoming commit changed that path
since the merge-base. It says that the target changed task T's placed test, that the
sync's result differs from the placed copy, and the route:

1. `git merge --abort`, after committing any uncommitted ledger rows on their own (an
   abort discards them);
2. `gates tests defect T --kind setup --cite <path> --detail "the target changed it"`;
3. the author re-hands off T against the target's content;
4. `gates tests place T`;
5. sync again.

The refusal itself is unchanged: git's automatic merge of a placed test is not accepted.
Accepting it would let a sync rewrite a locked test with no author involved. To expose
the merge state without duplicating it, `_sync_own_paths` is split: a helper returns
the qualifying `MERGE_HEAD` (or `None`), and `_sync_own_paths` and the wording both call
it. The exemption rule does not change.

### D6. A sync after a fresh restart: confirmed, pinned, and its refusal named (decision d)

The reproduction confirms that a sync after `gates attempt restart` passes when only the
merge's result is staged and the restarted task's held copy (its holding file in the
index) is unchanged. The sync-merge-lock exemption already covers it, because the
restart row is in the state directory and the held copy is untouched. A test pins it.

What fails is staging the halted attempt's leftovers with the merge. That merge commit
would carry a placed test with no placement in force, which `--ref` refuses at the
forge. So the refusal stays. Its wording changes, in the qualifying-merge state, for a
restarted task whose latest `restart` row follows its voided placement. The in-flight
half names each staged non-own path that is a placed path of that task at its last
placed blob, or a removal of its holding file. It says these are the restarted
attempt's leftovers, that a sync carries only the merge's result, and to unstage them
(`git restore --staged <paths>`). Conditions 1 and 2 stay as they are.

### D7. Parity is pinned by running all three readers on the same states

A new `tests/test_lock_parity.py` builds lane states with `_lock_fixture.LockRepo`.
After each state is committed and the tree is clean, it runs:

1. `gates tests check` in the lane;
2. `gates tests check --ref HEAD` in the lane;
3. `gates tests check --ref <sha> --change <c>` in a fresh clone of `origin`, detached at
   the head with no `origin/HEAD` and no local `main`, which is what a CI checkout
   leaves.

It asserts one exit code across all three, and on a refusal the same first problem.
The forge-like clone is `git clone file://<bare>` of the fixture's origin, after the
lane pushes its branch. It is detached at the head, with `refs/remotes/origin/HEAD`
deleted and no local `main`. The shallow clone adds `--depth 1 --no-single-branch`:
`--depth` needs a `file://` URL to take effect, and `--no-single-branch` keeps
`refs/remotes/origin/main`, so the cause is the missing merge-base and not the missing
target.

The states:

- a clean lane;
- a halt at a completed task (#257's shape);
- a defect at a completed task, a re-handoff and a re-placement with no new red run
  (#255's shape);
- a byte-identical re-handoff of a reopened task (D4);
- a placed test edited past the hooks (the case that must refuse everywhere).

Two more cases must refuse with D2's message, each naming its own cause:

- the #257 shape in a shallow clone (no merge-base);
- the #257 shape in the forge-like clone after `git update-ref -d` of
  `refs/remotes/origin/main` (no target).

Task 1.2's test (`tests/test_completion_unavailable.py`) pins both refusals, with the
clone constructions described above; they are its red oracle. This characterization
module does not repeat them.

## Interactions

- **confirm-scoping** (#94) plans changes in `_select_scoped_gate` and `_merge_confirm`.
  Both read the merge target, and D1 changes what `_resolve_merge_target` returns only
  where it returned `None` before. Neither plan edits the other's functions. Whichever
  merges second re-runs its tests against the other.
- **plan-amendment-staleness** (#226, #262, #212) edits the `_oracle_handoff_problems`
  call in `_tests_handoff`, adding `rewrite_fallback=dry`. D4 edits the same function
  after its ledger read (the kept-placement removal of holding files), not that call.
  The two edits are a few lines apart, and whichever merges second rebases over a
  one-line context change.
- **reviewer-allowlist-hardening**, **ledger-field-pins**,
  **author-read-provenance**, **ledger-digest**, **plan-rounds-five**: none touches the
  lock, the resolver or the handoff's per-task path. `ledger-field-pins` changes the
  field pins in tests, and this change adds no ledger field.
- **human-attempt-grant** (#211/#213, unplanned) will touch restart and sync code. This
  change edits no restart code. D6's wording reads the `restart` row through one
  predicate, `_restarted_unplaced(rows, task)`, so a later grant row can be added in
  one place.

## Risks / Trade-offs

- [D1 resolves `origin/main` in a clone whose real default branch is something else
  while `origin/HEAD` is unset] → The step runs only when nothing resolved before,
  where the alternative was no target at all. A project whose default branch has
  another name sets `origin/HEAD` (or a local branch of that name), and the earlier
  steps win.
- [D2 makes a shallow CI checkout that passed before now refuse] → It passed only when
  no halt or defect named a task, and it still does: the walk runs only for such rows.
  Where it now refuses, the old pass or fail was read from a walk of one commit. The
  sample workflow already uses `fetch-depth: 0`.
- [D4 keeps a placement whose placed path no longer holds the content] → Condition 1
  still compares the tree with the placed blob, and refuses as for any placed test.
- [Existing tests pin the changed behaviour] → D5 and D6 only add cases. No existing
  case stages a placed test both sides changed, or stages a restarted task's leftovers.
  D1 changes two existing no-target cases, because each keeps the lane's
  `origin/main`: `test_sync_merge_lock.py`'s `test_no_resolvable_merge_target` and
  `test_release_voided_lock.py`'s `test_no_merge_target_resolves`. Task 1.1 declares
  `rewrites:` for both, to delete `origin/main` in their setup. Task 1.2 also declares
  `rewrites: tests/test_release_voided_lock.py`, to change the second case's expected
  text to D2's refusal.

## Migration Plan

No manifest key, no ledger field, no data migration. Rolling back restores the old
verdicts. In-flight lanes need nothing. A lane that hand-recorded a redundant red run or
re-placement to satisfy the old forge keeps those rows, and they remain valid.
