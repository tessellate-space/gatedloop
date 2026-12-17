# Design: sync-attempt-charging

## Context

See proposal.md for why. This covers only the code paths the change touches, all in `bin/gates` unless named.

- **The budget.** `cmd_run` budgets `unit` and `ci` (`BUDGETED_GATES`) for a change unless `--full`. With no `--task` it takes `_current_task_after_handoff(rows)` and drops it to `None` only when the task is checked in `HEAD`'s `tasks.md` (budget-ticked-task D1). `_attempt_state` counts only rows whose `task` is the task, so a row with `task: null` is never anyone's attempt.
- **A sync.** `_qualifying_merge_head(root)` returns the one `MERGE_HEAD` the merge target contains (sync-merge-lock D3). `_sync_own_paths(root, change, staged_paths)` returns the staged paths that are the sync's own result: the target's state, the `git merge-tree --write-tree` result, or `tasks.md` as the target's with `HEAD`'s ticks (sync-merge-lock D2, D4). The lock uses it to keep a sync from reading as implementation; nothing else does yet.
- **The commit check.** `_commit_grade_verdict` allows planning-grade and ledger-grade diffs, then needs a `ci` marker for the staged tree, or under `loop.ci-at: ready` on an active change branch (`_unit_commits_allowed`) a `unit` marker (ci-at D2). Markers are written only on a green run. The hooks branch on the verdict token: `ledger` skips the lock; `unit` echoes the allow line; every other token runs `gates tests check`.
- **Captured output.** `_run_gate_captured` writes each run's combined output to `.gatedloop/out/<gate>-<ts>.log` (keeping the last 5 per gate, rotated after every recipe) and returns only the exit code. `--verbose` streams with no capture. A union run (`_run_union`) captures once per recipe. The ledger row records none of it.
- **READY.** `record-ready` refuses under `ready` without a green unscoped `ci` row on the head's tree (ci-at D4); under `task` it only reports. `gates merge` step 1 needs an unscoped `ci` marker on the head under both modes, and step 3 runs `ci --full` on the merged tree.
- **The audit.** `_GreenCiMatcher` indexes green `ci` rows (and green `unit` rows under `ready`) by tree, raw and ledger-blind; a commit with no match taints unless the head's unscoped `ci` vouches for it. `_unrecorded_commits` uses the same matcher without vouching.
- **Usage.** Both commit hooks call `gates usage record --stage` before the commit is made, so `MERGE_HEAD` is still present when a sync commits.

## Goals / Non-Goals

**Goals**

- A sync's own gate runs never spend, or get refused by, a task's attempt budget.
- A sync whose only red is one the change itself keeps red until a named later task commits through the loop, with the record in the ledger, on exactly the tree that was judged.
- No red reaches READY or the target because of that record.

**Non-Goals**

- Proving that no test other than the recorded ids failed (D5).
- `gates attempt grant` and a restart inside an open merge (#213, sync-merge-lock D6).
- Changing usage attribution (whose window a sync's tokens fall in), the lock (beyond D11's one exemption for a pure sync), or `_attempt_state`'s counting window.
- Tick conflicts on sync (#365).

## Decisions

### D1. A pure sync: the sync's own result and nothing else

New helper `_pure_sync_head(root, change) -> str | None`, beside `_sync_own_paths`. It returns `_qualifying_merge_head(root)` when all of these hold, else `None`:

1. `git diff --name-only` (unstaged, tracked) lists no path outside `STATE_PREFIXES` and the placed set below;
2. `git ls-files --others --exclude-standard` lists no path outside `STATE_PREFIXES` and the placed set;
3. `git ls-files --unmerged` is empty;
4. every path of `_staged_diff_paths(root)` outside `STATE_PREFIXES` is in `_sync_own_paths(root, change, staged)`. An unreadable staged diff (`None`) is not pure.

`STATE_PREFIXES` (`.gatedloop/`) is excluded because the ledger conflict resolves to the branch's rows followed by the target's (sync-merge-lock D5's prompt rule), which equals neither side, and the held tests and outputs live there too; none of it is project code a gate judges as the task's work.

**The placed set (amended after the 0.16 audit).** `gates tests place` writes the started task's held tests into the working tree and stages nothing, and `skills/tdd-apply/SKILL.md` expects them to stay there, unstaged, through a sync ("Stage only the merge's result"). Without an exemption, #367's own sequence (task T started, its tests placed and red, the target merged) is never pure, and the run is charged to T exactly as in 0.15. The placed set is: for the started task (`_current_task_after_handoff(rows)`; none when no task is started), each path of its latest `tests-placed` row (`tests: {task: {path: blob}}`) whose working-tree blob (`_file_blob(root, path)`) equals the blob that row records. Such a path is exempt from conditions 1 and 2 only. Condition 4 is unchanged: a placed test that is staged is not the sync's result, and the skill already tells the lane to unstage it. A placed path whose content has moved since placement (any edit to it), and every other unstaged or untracked project file, keeps the run the task's. That includes the task's own implementation edits made mid-attempt: a sync taken with them in the working tree charges the task, as it does today.

A consequence the reviewer should see: with T's tests placed and red, the sync's commit gate is red on those tests by construction (the gate runs on the working tree). The run no longer spends T's budget, but the sync still commits only through a recorded known red (D4) with `--until T`, which check 3 already allows (T is unchecked). Under the default `loop.sync-red: human`, a lane syncing mid-task therefore halts for a human. D9 tells the lane so. The sync commit itself leaves those placed tests unstaged, which the authored-test lock refused until D11.

*Alternative considered:* `_qualifying_merge_head` alone (the issue's ask, literally). Rejected: any edit staged or made during an open merge would then run unbudgeted for as long as the merge stays open, which is the gaming route budget-ticked-task D3 closed for working-tree ticks. A sync with a hand resolution stays the task's, exactly as the lock still reads it as implementing. So #367 with a hand-resolved conflict is not fixed by this change, by design; the docs and the release note say so (D10).

*Alternative considered:* exempt every path any `tests-placed` row names. Rejected: a placed test of an earlier task is committed with that task (done ⟺ committed), so only the started task's can be legitimately unstaged; and a path whose blob moved since placement carries an edit, which is the task's work.

### D2. In `cmd_run`, a pure-sync run with no `--task` is nobody's attempt

In the budgeted branch of `cmd_run`, after the budget-ticked-task resolution and before the refusal, when `--task` was not given, `sync = _pure_sync_head(root, change)`; when it is not `None`, `task = None`. `sync` is computed once per `cmd_run` for `unit` and `ci` (also under `--full`, and also when `--task` was given) and written on every row `cmd_run` writes for those gates: the run row, a precondition-failure row and a lock-busy row. `--task` keeps the run budgeted (budget-ticked-task D1: the caller named the task).

New ledger field `sync`: the incoming commit's full SHA on those rows, `None` on every other row. That is #370's "recorded as a sync": the row says what it was, instead of only saying what it wasn't (`task: null`).

`gates usage record` sets `sync` the same way (`_pure_sync_head` at the time of the call) and leaves its `task` attribution unchanged. The usage row a commit hook writes for the sync commit is therefore the "commit row that says sync" #370 asks for; there is no other per-commit row to put it on.

*Alternative considered:* also drop the usage row's task during a sync. Rejected: `loop.token-budget` is change-wide, so the task on a usage row moves no budget; it only decides which task `gates usage show` lists the tokens under, and changing it is outside both issues.

### D3. Run rows record their captured output (`logs`)

`_run_gate_captured` returns `(rc, log_rel)`: the captured log's path relative to the root (`None` under `--verbose`). `cmd_run` writes `logs: [log_rel]` on the single-run row; `_run_union` writes the list of every recipe's log, in run order. Rows with no capture (verbose, precondition failure, lock busy, gates other than `unit`/`ci`/`confirm`) carry `None`. Only `unit`, `ci` and `confirm` go through `_run_gate_captured` today; `confirm` rows get the field too, as the same function writes it.

**Rotation once per run (amended after the 0.16 audit).** Today `_run_gate_captured` calls `_rotate_out_logs(root, gate)` (keep 5 per gate) after every recipe, and `_run_union` calls it once per recipe. A union run of 6 or more distinct recipes therefore deletes its own first log before its row is written, and D4 check 5 would refuse every such sync. `_run_gate_captured` stops rotating. `_rotate_out_logs` gains `protect: set[str] = frozenset()` (root-relative paths): it unlinks the oldest logs beyond `keep`, counting and skipping every protected one, so it never unlinks a protected log. `cmd_run` calls it once per run, after the row is written (the single run, the union, and the lock-busy and precondition paths, which capture nothing and protect nothing), with `protect` set to that row's `logs`. A run's own logs therefore always survive it; a later run's rotation can still drop them, which D4 check 5 reports (Risks).

*Alternative considered:* the verb re-runs the commit gate itself and reads its own output. Rejected: a second full run of the slowest gate per known-red sync, and a second copy of `cmd_run`'s scope, lock and row logic. *Alternative considered:* find the newest `<gate>-*.log` by name. Rejected: the log's timestamp is taken at the start of the run and the row's at the end, and another worktree's run can land in between, so the join can be wrong.

### D4. `gates sync accept-red`

A new top-level subcommand group `sync` with one verb, `accept-red`: `--until N.M` (required), `--id <text>` (repeatable, at least one), `--reason <text>` (required, non-empty after strip), `--change` (as other verbs, resolved by `_resolve_change_name`). Checks, in this order, each refusing with exit 1 and no row, naming its remedy:

1. **Policy.** `loop.sync-red` is `agent`, or `cmd_agent_session(root)` reports no agent session (the same `discipline.agent-env` test the git hooks use). Refusal names the key and says a human records it.
2. **A pure sync.** `_pure_sync_head(root, change)` is not `None`.
3. **The task.** `N.M` is a task line in the staged `tasks.md` (`_blob_at(root, <staged tree>, tasks_rel)`), unchecked there and not in `_checked_task_ids` of `HEAD`'s.
4. **The red run.** Among the change's rows of gate `_commit_gate(m)` whose `tree`, ledger-blind (`_normalize_tree`), equals the staged tree's (`_write_tree`), the latest exists, has `exit` not in `(0, PRECONDITION_EXIT_CODE)`, and has `sync` equal to the head from step 2. A green latest row refuses with "commit it normally".
5. **The output.** That row's `logs` is a non-empty list and every file reads; each `--id` is a substring of their concatenation. Refusal lists the missing ids, or names re-running the commit gate when a log is gone.

The row: `gate: "sync-red"`, `exit: 0`, `task: None`, `tree`: the staged tree as `_write_tree` returned it, `sync`: the head, `detail`: the reason, and new field `known_red: {"ids": [...], "until": "N.M", "run_ts": <the red row's ts>}`. It prints the ids, the task and "stage `.gatedloop/runs/<change>.jsonl` with the sync and commit".

The commit gate is `_commit_gate(m)` so the verb works under `task` (a red `ci`) as well as under `ready` (a red `unit`).

### D5. What the record can and cannot prove

The shim does not parse test output: gatedloop knows no stack (`stack-agnostic-prompts`; the adopter binds the gate). So it cannot prove that the declared ids are the only failures. What it proves is narrower and checkable:

- the tree is exactly the staged tree the red run judged, and that tree is a pure sync (no change code rides along);
- each id appears in that run's output;
- the task that will make them green is named, unchecked, and becomes a READY precondition (D7).

Any other red hidden in the same run still cannot reach READY or the target: READY needs the head's full `ci` green, and the merge runs it again on the merged tree. The record and its tree are a ledger row a reviewer sees in the PR.

*Alternative considered:* a gate binding that prints failing test ids (say `gates.failing-tests`), so the shim could compare sets and refuse any unrecorded red. Deferred, not rejected: it is a new manifest gate with a new output contract, and the guarantee that matters here (nothing red reaches READY or the target) already holds without it. Recorded in `docs/candidates.md` with that reason.

### D6. The commit check accepts the record, on its tree only

In `_commit_grade_verdict`, after both marker rungs fail (under `task`: the `ci` rung; under `ready`: the `ci` then `unit` rungs), and only when the current branch names an active change: when `_pure_sync_head(root, branch)` is `H` and a `sync-red` row has `sync == H`, a `tree` equal ledger-blind to the checked `tree`, and its `known_red.until` unchecked in the staged `tasks.md`, allow with token `sync-red` and the line `gatedloop: known-red sync allowed — <tree> — ids <ids> stay red until task <N.M>; READY needs them green`. Otherwise the denial is today's, unchanged. `_check_commit_verdict` then applies the review condition to it as to any non-ledger token (a sync ticks no task, so it is a no-op).

`hooks/gate-commit.sh` treats `sync-red` like `unit`: echo the allow line, run `gates tests check` (which lets the started task's unstaged placed tests through on a pure sync, D11), record usage. `templates/git-hooks/pre-commit` needs no change (amended after the 0.16 audit): it already echoes every allow line and branches only on `ledger`, so a `sync-red` verdict takes the lock and records usage as `marker` and `unit` do. Leaving it untouched also spares every adopter a `git-hook-refresh` prompt that would change nothing.

The audit: `_GreenCiMatcher.__init__` also indexes `sync-red` rows (they are written with `exit: 0`) in both modes, so `rows_for` matches the sync commit, raw or ledger-blind, and `_classify_gated_commit` classifies it by the row's session. `has_unscoped` already filters on `gate == "ci"`, so a `sync-red` row never vouches. `_unrecorded_commits` uses the same matcher and needs nothing else.

*Alternative considered:* write a `unit` (or `ci`) marker for the red tree when the record is made. Rejected: a marker means green to every reader (the merge's marker check, `gates gate-marker check`, the stale-marker guard), and one written for a red tree would be a lie the next reader can't see through.

### D7. READY refuses while a record is open

In `record-ready`, before the ci-at check: read the change's `sync-red` rows; when any exists, refuse unless every row's `until` is in `_checked_task_ids(_blob_at(root, "HEAD", tasks_rel))` and `_ready_gates(m, root, change, head)["ci"] == "pass"`. The refusal names each open row's ids and task, and the remedy (finish the task; run `gates run ci` with nothing staged on the head). This applies under `task` too, where READY otherwise only reports `ci`: a project that recorded a known red has said a red was let through, so its READY must see the full `ci` green.

`gates merge` is unchanged: step 1 needs an unscoped `ci` marker on the head and step 3 runs `ci --full` on the merged tree, so a red never reaches the target. *Alternative considered:* also refuse the merge while a record's task is unchecked. Rejected as redundant: a full green `ci` on the head means the recorded ids pass, and an unfinished change is the READY report's and the orchestrator's to catch, not a new merge precondition.

### D8. `loop.sync-red: human | agent`, default `human`

Added to `LOOP_KEYS`, validated like `loop.ci-at` (any other value fails `gates validate` naming the key and both values), and to `schema/gates.schema.json`. Absent reads `human`. A new adoption catalog item `sync-red` (since 0.16.0, `manifest-key` detector and action) asks "Who may record a known red on a sync?" with three options: leave unset (`human`, recommended), set `human`, set `agent`.

**Enforcing `human` (amended after the 0.16 audit).** D4 check 1 reads the environment (`cmd_agent_session`), and the row's `session` comes from `CLAUDECODE`, so an agent running `CLAUDECODE= gates sync accept-red …` passes check 1 and records `session: human`. The default must hold against that, so a `PreToolUse` Bash hook denies the verb unless the key is `agent`:

- `hooks/_gate_match.py` gains the kind `sync-accept-red`: a simple command with consecutive tokens `sync` `accept-red` preceded, in the same simple command, by a token whose basename is `gates` (covers `gates`, `./bin/gates`, `${CLAUDE_PLUGIN_ROOT}/bin/gates`, `sh bin/gates`). The matcher already skips leading assignments and the `env`/`command`/`nohup`/`time` wrappers, so `CLAUDECODE= gates …` and `env -u CLAUDECODE gates …` match. Its fallback substring for an untokenizable command is `sync accept-red`. `_GIT_CWD_KINDS` gains the kind, so `gates hook git-cwd sync-accept-red` resolves the repository the command runs in.
- New `gates discipline check-sync-red`: exit 0 when the manifest's `loop.sync-red` is `agent`, else exit 1 printing `gatedloop: \`gates sync accept-red\` is human-only here (loop.sync-red: <value or "human (absent)">) — a human records it from a terminal; the lane halts`. It reads no environment.
- New `hooks/gate-sync-red.sh`, on the pattern of `hooks/gate-implement.sh` (match, resolve the repository, exit 2 on an unresolvable `cd`, run the check, exit 2 with its message and the repository on 1), registered in `hooks/hooks.json` under `PreToolUse` `Bash`.

A human in a terminal never fires the hook, so `human` keeps its meaning. D4 check 1 stays for hosts without the plugin's hooks. The residual is layer 1's known one (issue #2): a command that reaches the verb by indirection (a script, a subshell the matcher cannot see into) is not caught, and its row then says `session: human`. SETUP states it in those words.

*Alternative considered:* call the default advisory and say so. Rejected: the bypass named is a one-token prefix, the move an agent makes after a refusal (the #2 precedent), and the row it leaves claims a human recorded the red, which is false evidence in the PR. The hook costs one matcher kind and one script on an existing pattern.

*Alternative considered:* default `agent`, so an unattended lane never waits for a person. Rejected: the record lets a red tree onto the branch, and the conservative default matches `approval.plan` defaulting to `review`; a project that runs lanes unattended opts in. *Alternative considered:* an `off` value that disables the verb. Rejected: under `human` the verb only does what a human committing by hand already can, and records it.

### D9. The prompts

`skills/tdd-apply/SKILL.md`'s sync paragraph and `agents/tdd-implementer.md`'s sync rule gain:

- run the sync's commit gate with no `--task`: on a pure sync it is recorded as a sync and spends no task's budget;
- a sync is pure only with the started task's placed tests unedited and no other work in the working tree: sync before starting implementation edits, or after the task's commit;
- when the commit gate is red on the staged sync and every failing test is either one of the started task's placed tests (`--until` the started task) or one a later, unchecked task of this change makes green (its task line says so): run `gates sync accept-red --until <N.M> --id <each failing test id as printed> --reason "<why task N.M makes it green>"`, stage the ledger with the sync, commit;
- when the verb refuses because it is human-only, HALT `other` with detail `sync known-red: <ids> until <N.M> (loop.sync-red: human)`, leaving the merge open and staged; the top-level loop stops for the user instead;
- any other red on a sync is handled as today.

The implementer's "Halt situation | cause" table gains that row. No prompt names a stack tool.

### D10. Docs

- SETUP.md: the retry-budget paragraph ("A `gates run ci` or `unit` with no `--task` belongs to …") adds the pure-sync rule (the started task's unedited placed tests included), the `sync` field, and two limits in plain words: implementation edits made mid-attempt still charge the task, and a sync with a hand-resolved conflict stays charged to the task by design (#367 is fixed only for a sync git resolves); the sync paragraph in the lock section and the "A sync never commits past the gate" enforcement row add the known-red route; a new `### loop.sync-red` section after `loop.ci-at` with the verb, its refusals, the record, READY, the audit, the `PreToolUse` hook that holds `human` and its residual (D8); the captured-output paragraph says rotation runs once per run and never drops the run's own logs (D3); the command reference adds `gates sync accept-red` and `gates discipline check-sync-red`; the hook table adds `gate-sync-red.sh`.
- The release note: the 0.16.0 `CHANGELOG.md` entry `scripts/release cut` drafts for this change must say that #367 with a hand-resolved conflict stays charged to the task by design. The proposal's Impact carries the sentence for the release editor, since `cut` drafts only the first sentence of `## Why`.
- README.md: the stopping-rule bullet says a sync's own runs are not a task's attempts; the `ci-at` bullet's neighbour gains one sentence on the known-red sync.
- AUTOMATION.md: the budget row says sync runs are unbudgeted; a new row "A known-red sync commits only on its record" (`sync-attempt-charging` D4–D7).
- `docs/candidates.md`: the failing-tests binding (D5).
- SETUP.md's lock section also says that a pure sync commits with the started task's placed tests unstaged (D11), and that nothing else is exempt.

### D11. The lock lets a pure sync commit with the started task's placed tests unstaged (amended after the 2.3 halt)

D1 and `skills/tdd-apply/SKILL.md` have a lane leave the started task's placed tests unstaged through a sync, but the lock's condition 1 (`_lock_problems`, "every placed path is staged with exactly its placed blob") refuses any commit in that state with "task T's placed test is not staged — `git add <path>`", whatever the commit's verdict token: a plain green sync and a recorded known-red sync (D6) alike. Telling the lane to stage the tests instead would make the sync impure (D1 condition 4) and put T's tests into a commit that is not T's.

In `_lock_problems`, condition 1, staged mode only (`at is None`), in the branch that today appends "placed test is not staged" (`have is None or _file_blob(root, path) == blob`), the problem is skipped when all four hold:

1. `task` is the started task, `_current_task_after_handoff(rows)`;
2. `_pure_sync_head(root, change)` is not `None` (D1, computed at most once per call, and only when a candidate path reaches this branch);
3. the path is not staged: its index entry equals `HEAD`'s (`staged.get(path) == _tree_blobs(root, "HEAD").get(path)`, both absent counting as equal);
4. its working-tree blob equals the placed blob (`_file_blob(root, path) == blob`).

Nothing else changes. A placed path that is staged with any content other than its placed blob, or whose working-tree copy was edited, is refused with today's message; so is a placed path of any task other than the started one; so is every case with no open qualifying merge, or with anything in the working tree or index that is not the sync's own result (D1). Conditions 2 and 3 are untouched; the in-flight half already treats a pure sync as not implementing. The at-commit mode (`--ref`, the push check, the merge's head check, the forge status) is unchanged: it judges a head, and a change's head carries each finished task's tests, so a sync commit made mid-task is never the head those checks judge once the task commits.

This holds for any pure sync, green or recorded known-red: the exemption is about which paths a sync commit may leave out, not about why the commit gate allowed it.

*Alternative considered:* exempt only a commit whose verdict token is `sync-red`. Rejected: the same lane, the same placed tests and a green sync hit the same refusal, and the lock has no verdict token to read (the hooks call `gates tests check` separately). *Alternative considered:* stage the placed tests with the sync. Rejected: the sync stops being pure (D1 condition 4), so its gate runs are charged to T again, and T's tests land in a commit that is not T's (done ⟺ committed).

## Risks / Trade-offs

- [A sync left open becomes a free retry loop] → Only while the working tree holds nothing but the sync's own result (D1); the moment task code is staged, unstaged or untracked, runs are the task's again.
- [A recorded run hides another red] → It can't pass READY or the merge (D5, D7); the row is in the PR for review.
- [The 5-log rotation drops the red run's output before the verb runs] → A run never rotates away its own logs (D3), however many recipes it ran; only five later runs of the same gate can. Then the verb refuses and names re-running the commit gate; nothing is recorded on missing evidence.
- [An agent reaches `accept-red` by indirection under `human`] → Layer 1's known residual (D8); the row is in the PR, and READY and the merge still need the full `ci` green.
- [A mid-task sync halts under `human`] → By construction while the started task's tests are red (D1); the prompt says to sync before implementation edits or after the commit, and `agent` lets the lane record it.
- [D11 lets a commit through with an authored test missing from it] → Only the started task's, only unedited and unstaged, only on a pure sync; the task's own commit still needs it staged at its placed blob, and every head check still needs it committed.
- [Ids that are substrings of unrelated output lines] → The check is a sanity check, not proof (D5); a reviewer reads the ids.
- [`merge-tree` unavailable (git < 2.38)] → `_sync_own_paths` already drops that candidate and fails closed, so a sync needing it is not pure and stays the task's, as today.
- [`logs` on every `unit`/`ci`/`confirm` row grows the ledger] → One short path per run.

## Migration Plan

None. A ledger without `sync`, `known_red` or `logs` reads them as `None`. The git-layer template is unchanged, so no `git-hook-refresh` is offered; the new `PreToolUse` hook arrives with the plugin and takes effect in a new session. Rollback is a revert; `sync-red` rows already written are then ignored by the old shim, and the sync commits they allowed are classified by the old audit as ungated (tainted until the head's full `ci` clears them).
