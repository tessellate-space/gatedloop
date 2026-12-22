## Why

A lane that syncs the merge target into its change branch (`git merge --no-commit <target>`, the route `sync-merge-lock` made committable) still can't commit the sync through the loop in two common cases, seen on 0.15.0 with `loop.ci-at: ready` and `loop.attempts: 2`:

- **#367.** A `gates run unit|ci` with no `--task` on the staged sync is charged to the started task's attempt budget (retry-budget D2). A red there, caused by debt in an earlier, committed task, spends task T's budget, and the next run of the commit gate on the same staged sync is refused before it runs. `gates attempt restart` needs a clean tree, which an open merge is not. Task T's budget and its one restart are spent on work that is not T's.
- **#370.** Under `ready` the sync's working set crosses surfaces, so `unit` runs at full scope and is red on a test the change keeps red until a later task N (task commits run a scoped `unit` and stay green; READY's full `ci` is where the red must be gone). The commit hook wants a green marker for the staged tree, so the only way through is a human committing by hand, with a hand-run script guarding the tree.

Both force a hand-run sync on every affected lane sync. Both fail the same promise: the sync's own commit is separate from the task (`sync-merge-lock` D1), and only content the shim can prove came from the target passes as a sync.

## What Changes

- **A gate run on a pure sync is a sync run, not a task's attempt (#367).** While a qualifying sync merge is open and nothing but the sync's own result is in the working tree (the incoming commit is not already in `HEAD`, the staged tree outside `.gatedloop/` is exactly `git merge-tree --write-tree HEAD <incoming>`'s result, the change's `tasks.md` aside under the tick rule, no index entry hides an edit, and nothing unstaged or untracked but the started task's placed tests, unedited since placement, with untracked files judged against the committed `.gitignore` files only, no self-ignoring `.gitignore`, and no repository-local git setting that hides an edit), a `gates run unit|ci` with no `--task` records no task and is not budgeted. The sync is judged again after the gate ran, and a run that left it impure is the task's. Its row records the incoming commit in a new `sync` field. A run with `--task` stays budgeted, as budget-ticked-task D1 keeps it. A sync with a hand resolution or any other edit riding along (the task's own implementation edits included) stays charged to the task, as today.
- **A recorded known red lets the sync commit, and only it (#370).** New verb `gates sync accept-red --until <N.M> --id <test-id> [--id …] --reason "<text>"`. On an open pure sync whose latest commit-gate run on exactly the staged tree is red, it checks each id appears in that run's captured output and that task N.M is unchecked, then appends a `sync-red` ledger row binding the ids, N.M, the reason, the tree and the incoming commit. The commit check then allows that tree, and no other, on that row (new verdict token `sync-red`). The audit accepts the row as the sync commit's gating evidence.
- **READY and the merge stay closed to red.** `gates ledger record-ready` refuses, in both `ci-at` modes, while any `sync-red` row's task is unchecked at `HEAD` or no green unscoped `ci` names the head's tree. `gates merge` is unchanged: it already needs an unscoped `ci` on the head and runs a full `ci` on the merged tree.
- **Policy is the project's.** New key `loop.sync-red: human | agent` (absent reads `human`). Under `human`, `gates sync accept-red` refuses inside an agent session, and a new `PreToolUse` hook denies the verb on any agent tool call (so clearing the session variable, setting a `GIT_…` variable in any form, or changing directory with `env -C` or `pushd`, doesn't get past it); a lane halts and a human records it, then the lane commits through the loop. Under `agent`, a lane records it itself. A new adoption item asks the question.
- **Run rows name their captured output.** `unit`/`ci` run rows gain a `logs` field (the captured output paths), which is how the verb reads "that run's output". Log rotation runs once per run and never deletes a log the run's own row names, so a wide union run keeps its evidence.
- The loop's prompts (`skills/tdd-apply/SKILL.md`, `agents/tdd-implementer.md`) say the sync's commit gate runs with no `--task`, and when to record a known red or halt for one. README.md, SETUP.md and AUTOMATION.md say all of the above; `docs/candidates.md` records the failing-test-id extractor this change declines.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `retry-budget`: a run with no `--task` on a pure sync of the merge target belongs to no task, is not budgeted, and its row records the sync.
- `loop-enforcement`: a recorded known-red sync commits on its record and only on its tree; READY refuses while a record's task is unchecked or the head's full `ci` isn't green; the audit accepts the record; the new `loop.sync-red` key decides who may record one.

## Impact

- `bin/gates`: `cmd_run` (budget, `sync` and `logs` fields, one rotation per run), `_run_gate_captured`, `_rotate_out_logs`, a pure-sync helper beside `_sync_own_paths`, a new `sync` subcommand group, `gates discipline check-sync-red`, `_GIT_CWD_KINDS`, `_commit_grade_verdict`, `record-ready`, `_GreenCiMatcher`, `_usage_record`, `LOOP_KEYS` and validation, `LEDGER_ROW_FIELDS` (`sync`, `known_red`, `logs`).
- `hooks/gate-commit.sh` (the `sync-red` token), new `hooks/gate-sync-red.sh`, `hooks/_gate_match.py` (kind `sync-accept-red`), `hooks/hooks.json`, `schema/gates.schema.json`, `adoption/catalog.json`. `templates/git-hooks/pre-commit` is unchanged: it already handles any non-`ledger` token.
- `skills/tdd-apply/SKILL.md`, `agents/tdd-implementer.md`.
- `tests/` (new modules, `tests/_ledger_fields.py`, `tests/contract.json`, `tests/parser-structure.json`), README.md, SETUP.md, AUTOMATION.md, `docs/candidates.md`.
- Additive for a project that never syncs with a red: a pure-sync run that today spends a task's budget no longer does; nothing else changes unless `gates sync accept-red` is run. Fixes #367 and #370.
- Release note (for the 0.16.0 `CHANGELOG.md` entry): #367 is fixed for a sync git resolves on its own. A sync with a hand-resolved conflict stays charged to the started task, by design (design D1).
