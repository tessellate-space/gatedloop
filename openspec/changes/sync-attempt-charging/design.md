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

**Amended after the implementation review:** condition 4 is replaced by D13 (the staged tree is the merge's result, and the incoming commit is not already in `HEAD`), condition 2 reads untracked files against the committed `.gitignore` files only and an index entry may not hide an edit (D14), and a run's purity is judged again after the gate ran (D15).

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

The hook never judges a repository other than the one the verb runs in: a `GIT_*` assignment on the command is denied outright (D12).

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

### D12. The `sync-red` hook denies a command that names its repository through the environment (amended after the implementation review)

`_repo_root()` honours `GIT_DIR` and `GIT_WORK_TREE`, so the verb run as `GIT_DIR=<lane git dir> GIT_WORK_TREE=<lane> gates sync accept-red …` acts on the lane. `_git_dash_c_and_env_dir` reads those assignments only when the program is `git`, so for kind `sync-accept-red` `gates hook git-cwd` fell through to the hook's cwd, and `hooks/gate-sync-red.sh` judged the session's repository: from a repository declaring `loop.sync-red: agent`, the call passed and the lane gained a `sync-red` row under `human`.

The kind's resolution does not try to reproduce git's environment discovery. In `_resolve_command_cwd`, for kind `sync-accept-red` only: when any token of the simple commands up to and including the matched one is an assignment (`NAME=value`) whose name starts with `GIT_`, it raises `_UnresolvedEnv(name)`, which `_hook_git_cwd` reports as `gatedloop: \`<name>\` is set on this command — \`gates sync accept-red\` is judged in the repository its working directory names; drop the variable and \`cd\` to the repository instead` and exits `GIT_CWD_UNRESOLVED_EXIT` (3). `hooks/gate-sync-red.sh` already denies on 3 (exit 2), so it needs no change. That covers a leading assignment, `env NAME=… gates …`, and `export NAME=…` (or a bare assignment) in an earlier simple command of the same line. A literal `GIT_…=` token elsewhere in the line (a quoted commit message, say) also denies: deny-biased, and a human can run the verb from a terminal. Every other kind resolves exactly as before.

*Alternative considered:* resolve `GIT_WORK_TREE`/`GIT_DIR` for this kind as the `git` kinds do. Rejected: a linked worktree's `GIT_DIR` is `.git/worktrees/<lane>`, not a `.git`-suffixed path, so the resolution needs git's own discovery; and the verb has no reason to take its repository from the environment.

### D13. A pure sync's staged tree is the merge's result, and the merge brings something (amended after the implementation review)

D1 condition 4 judged each staged path alone (`_sync_own_paths`: the path equals `MERGE_HEAD`'s state or the merge-tree's). That passes three things a sync is not: a staged deletion of branch code (`git rm` of an earlier task's file: absent at `MERGE_HEAD`, so "equal" to its state), a dropped incoming file (a path missing from the staged diff is never checked), and a forged `MERGE_HEAD` on an up-to-date lane (`git rev-parse origin/main > "$(git rev-parse --git-path MERGE_HEAD)"`), which made every plain run unbudgeted and let a red two-parent commit through `sync-red`. In `_pure_sync_head`, condition 4 becomes, for `H = _qualifying_merge_head(root)`:

- **4a. The merge brings something.** `git merge-base --is-ancestor H HEAD` exits 1. Exit 0 (already contained) or any other exit is not pure.
- **4b. The merge's result.** `git merge-tree --write-tree --name-only HEAD H`: exit 0 or 1 with a non-empty first line gives the merged tree `M` (the first line); on exit 1 the conflicted paths `C` are the non-empty lines after the first, up to the first empty line. Any other exit, or no tree, is not pure (git older than 2.38 included, see Risks).
- **4c. Nothing else staged.** `git diff-index --cached --name-only -z M` (a non-zero exit is not pure) lists the paths where the index differs from `M`, deletions and missing paths included. Every path of that list and of `C` outside `STATE_PREFIXES` must be the change's `tasks.md` whose staged blob is the blob of the tick-rule text: `MERGE_HEAD`'s `tasks.md` with `HEAD`'s ticks applied, exactly as `_sync_own_paths` builds it. That text is factored into a helper `_sync_tasks_text(root, change, merge_head) -> str | None` (`None` when either side lacks the file or a `HEAD`-ticked id is missing at the target), used by both; `_sync_own_paths`' result does not change, and the lock (sync-merge-lock) keeps using it unchanged. A `None` tick text accepts nothing.

**A conflict.** D1 already kept a hand-resolved conflict the task's. With 4c, a conflicted path outside `STATE_PREFIXES` is pure only when it is the change's `tasks.md` resolved by the tick rule; taking one side of a conflict in any other file (`git checkout --theirs`) is a hand resolution too, since it drops the other side's lines, and keeps the run the task's. The ledger's conflict stays exempt (`STATE_PREFIXES`). This is narrower than `_sync_own_paths`, which still accepts a side's state per path for the lock's own purpose (not implementing), and deliberately so: purity spends no budget.

Conditions 1-3 (unstaged, untracked, unmerged) and the placed set are unchanged, apart from D14. Since the index has to equal `M`, a forged `MERGE_HEAD` passes only with the target's whole merged result staged, which is a real sync.

*Alternative considered:* keep the per-path rule and add a check for paths missing from the staged diff. Rejected: it still accepts a staged deletion and a one-sided resolution, and comparing the whole tree is one git call.

### D14. Nothing hides an edit from the purity check (amended after the implementation review)

D1 reads the working tree through `git diff` and `git ls-files --others --exclude-standard`. An index entry marked assume-unchanged or skip-worktree hides its working-tree edit from the first, and a path in `$GIT_DIR/info/exclude` (or a repository-local `core.excludesFile`) hides an untracked file from the second, so a gate run could judge an edit while the sync read as pure. `_pure_sync_head` is not pure when:

- **Flags.** `git ls-files -v -z` lists an entry outside `STATE_PREFIXES` whose tag is a lowercase letter (assume-unchanged) or `S` (skip-worktree). A non-zero exit is not pure.
- **Untracked.** Condition 2 lists untracked files with `git ls-files --others --exclude-per-directory=.gitignore` instead of `--exclude-standard`: only the `.gitignore` files in the tree count, never `info/exclude` or `core.excludesFile`. An untracked `.gitignore` is itself an untracked path and makes the sync impure, unless it ignores itself; so the sync is also not pure when `git ls-files --others --ignored --exclude-per-directory=.gitignore --directory` lists a path outside `STATE_PREFIXES` whose last component is `.gitignore`. (`--directory` lists an ignored directory once, so a tracked ignore rule's directory, such as a dependency tree, is not walked.)

Files ignored by a `.gitignore` the tree holds are not judged; that is what a committed ignore rule means. The cost: an untracked file ignored only by a global `core.excludesFile` (an editor's directory, `.DS_Store`) makes a sync impure, so its runs stay the task's, as in 0.15. The remedy is to commit the pattern to `.gitignore`; SETUP says so.

*Alternative considered:* honour a global `core.excludesFile` but not the repository's. Rejected: telling git's config scopes apart is more code, and a repository-local `core.excludesFile` is the same hole as `info/exclude`.

### D15. A run's purity is judged again after the gate ran (amended after the implementation review)

D2 computed `sync` once, before the run. A gate that edits project files (a formatter, a generator, a recipe writing into the tree) leaves the sync impure, but its row was already decided. In `cmd_run`, for `unit` and `ci`, after the gate ran (single run and union) and before the run row is written, when the pre-run `sync` was not `None`, `_pure_sync_head(root, change)` is computed again; when it is not the same head, the row records `sync: None`, and, when the run's task was dropped to `None` by D2's sync rule, the row records that task instead (the task the budget would have charged without the sync), so `_attempt_state` counts it. The budget refusal before the run is unchanged (the run was allowed on what the tree was), and precondition-failure and lock-busy rows, which ran nothing, keep the pre-run value. A run that was impure before and pure after stays the task's.


### D16. The `sync-red` hook denies every `GIT_` token and every directory change it does not follow (amended after the section 5 review)

D12 denied only a `NAME=value` assignment, so other ways of setting the same variables, and two ways of changing directory that the `cd` chain does not follow, still let the hook judge the session's repository while the verb acted on the lane: `export GIT_DIR GIT_WORK_TREE;` after an earlier assignment, `read -r GIT_DIR < f; export GIT_DIR;`, `printf -v GIT_DIR …`, `GIT_DIR+=…`, `env -C <dir>` / `env --chdir=<dir>`, and `pushd <dir> &&`. D12's message also differed from the text D12 gives.

In `_resolve_command_cwd`, for kind `sync-accept-red` only, D12's assignment check is replaced by two checks over the tokens of `commands[: idx + 1]` (every simple command up to and including the matched one):

- **Any `GIT_` token.** A token that starts with `GIT_` raises `_UnresolvedEnv(name)`, `name` being the token's longest prefix matching `GIT_[A-Za-z0-9_]*`. That covers an assignment, `+=`, `export`, `read`, `printf -v`, `declare`, `unset` and a quoted argument alike: deny-biased, as D12 already is for a quoted `GIT_…=`.
- **A directory change the hook does not follow.** A simple command whose first token's basename is `pushd` raises a new `_UnfollowedChdir("pushd")`; a simple command whose first non-assignment token's basename is `env` and that has, before its program, an option token starting `--chdir` or a single-dash cluster containing `C` (`-C`, `-C<dir>`, `-iC`) raises `_UnfollowedChdir("env -C")`. `env -u CLAUDECODE gates sync accept-red …` raises nothing and is judged as before (2.6).

`_hook_git_cwd` prints, for `_UnresolvedEnv`, D12's text exactly: ``gatedloop: `<name>` is set on this command — `gates sync accept-red` is judged in the repository its working directory names; drop the variable and `cd` to the repository instead``; for `_UnfollowedChdir`, ``gatedloop: `<word>` changes directory in a way the hook does not follow — `gates sync accept-red` is judged in the repository its working directory names; use `cd <dir> &&` instead``. Both exit `GIT_CWD_UNRESOLVED_EXIT` (3), which `hooks/gate-sync-red.sh` already turns into a denial. Every other kind resolves exactly as before.

What stays open is indirection the matcher cannot read statically (`eval`, a variable holding the variable's name, a script): layer 1's residual (D8), as before.

*Alternative considered:* follow `pushd` and `env -C` in the `cd` chain. Rejected: the verb has no reason to be reached that way, and a denial with a remedy is a line of code where following them is a second resolver.

### D17. The purity check reads every path, case-folds `.gitignore`, and runs on git's own view of the tree (amended after the section 5 review)

D14's checks had four gaps, each reproduced on the lane:

- **Quoted paths.** The ignored listing was read without `-z`, so git C-quoted a path with a non-ASCII byte or a `"` (`"caf\303\251/.gitignore"`) and its last component never equalled `.gitignore`: a self-ignoring `.gitignore` there left the sync pure. The listing is read with `-z`, split on NUL.
- **Case.** On a case-insensitive filesystem git reads `sub/.GITIGNORE` as `sub/.gitignore`, so a `*` in it hides `sub/hidden.txt`. The last component is compared case-folded (`.casefold() == ".gitignore"`). On a case-sensitive filesystem git never reads `.GITIGNORE`, so a file of that name is listed only if a real rule ignores it; deny-biased either way.
- **Repository-local git state.** Three settings make git skip a tracked file's edit: `core.fsmonitor` with entries marked `--fsmonitor-valid`, `core.trustctime=false` (or a `core.checkStat=minimal`) with a same-size edit whose mtime is restored, and a `filter=` attribute whose `clean` command prints `HEAD`'s blob. Every git call `_pure_sync_head` itself makes runs with `-c core.fsmonitor=false -c core.trustctime=true -c core.checkStat=default -c core.quotePath=true` (a module constant `_PURITY_GIT_CONFIG`; `core.quotePath=true` keeps the listings read without `-z` ASCII, so a local `core.quotePath=false` cannot make their text decode raise). And the sync is not pure when the file `git rev-parse --git-path info/attributes` prints exists and is non-empty, or when `git config --show-scope --get-regexp '^filter\.'` lists any key whose scope is neither `global` nor `system` (local, worktree and command scopes are the repository's or the command's, which a lane can write; exit 1, no key, is fine; any other non-zero exit is not pure). A filter in the user's or the system's config (a large-file filter, say) leaves the sync pure: it is the machine's, not the lane's.
- **Strict decoding.** `p.decode()` on `diff-index -z` output raised on a non-UTF-8 path, so `_pure_sync_head` died with a traceback, and in D15's re-judge after the run the red run's row was never written. Every `.decode()` of a git path in `_pure_sync_head`, `_sync_own_paths` and `_unmerged_paths` uses `errors="surrogateescape"`, which round-trips the bytes, so a non-UTF-8 staged path is judged like any other (not the merge's result: not pure).

**A gate's self-ignoring cache.** A test or lint runner that writes `<cache>/.gitignore` containing `*` makes the sync impure after its first run (D15 charges that run to the task) and every later run's too. Exempting a self-ignoring `.gitignore` that did not exist before the run was considered and rejected: the exemption would have to outlast the run that made the file (the next run's pre-run check sees it), and a directory exempted that way hides every untracked file later put in it, which is the hole D14 closed. The remedy is the project's and is documented in SETUP.md: a tracked ignore rule naming the directory (`<cache>/` in a committed `.gitignore`), after which `--directory` lists the directory once and its own `.gitignore` is never judged.

Nothing else in D13–D15 changes.

### D18. The hook reads `env`'s option arguments, and the purity check reads filter keys record by record (amended after the section 6 review)

Two defects in D16 and D17, each reproduced on the lane:

- **`env`'s option arguments.** D16's scan of `env`'s options stopped at the first word not starting with `-`, so the argument of an option that takes one ended the scan before a later `-C`: `env -u CLAUDECODE -C <lane> gates sync accept-red …` and `env -P /usr/bin -C <dir> …` passed, and the hook judged the session's repository while the verb acted on the lane. It also read any single-dash word containing `C` as a chdir, so `env -uCLAUDECODE gates sync accept-red …` (unset `CLAUDECODE`, attached) was refused.
- **A filter value with a blank line.** D17 read `git config --show-scope --get-regexp '^filter\.'` line by line and took each line's first field; a `filter.*` value in the user's config that spans lines (a `\n` in a quoted value) yields continuation lines, and a blank one raised `IndexError` in `_pure_sync_head`, an uncaught traceback in a gate the commit hook runs. A continuation line that is not blank was read as a scope other than `global` or `system`, so the same global filter made every sync impure.

**`env`'s options, parsed.** `_unfollowed_chdir_word` walks the words after `env` (the simple command's first non-assignment word, as in D16) as both `env`s parse them, stopping at the first word that is not an option (`env` stops option parsing there on both): a lone `-` is `-i` and the walk goes on; `--` ends the options. The option set covered is the union of GNU coreutils `env` (`-0 -i -v`, `-u`/`--unset`, `-C`/`--chdir`, `-S`/`--split-string`, `-a`/`--argv0`, the `--…-signal` options, whose argument is only ever attached with `=`) and BSD/macOS `env` (`-0 -i -v`, `-u`, `-C`, `-P`, `-S`, and FreeBSD's `-L`/`-U`). The options that take an argument are `a C L P S U u`:

- A single-dash cluster is read letter by letter. `C` raises `_UnfollowedChdir("env -C")`; `S` raises `_UnfollowedChdir("env -S")`; any other of `a L P U u` takes the rest of the cluster as its argument (`-uNAME`, `-P/usr/bin`), or, when it ends the cluster, the next word (`-u NAME`, `-iu NAME`), which the walk skips; `0 i v` take none. So `-uCLAUDECODE` is an unset, and `-iC<dir>` is a chdir.
- A long option is matched by its name before any `=` as a non-empty prefix, as GNU's `getopt_long` accepts an unambiguous abbreviation: a prefix of `chdir` (`--chdir`, `--chdir=<dir>`, `--ch=<dir>`) raises `env -C`; a prefix of `split-string` raises `env -S`; a prefix of `unset` or `argv0` without `=` takes the next word, which the walk skips; any other long option takes none.
- `-S` is refused wherever it appears among the options, without reading its string: it re-splits a command line (`env -S '-C <lane> gates …'`), which the matcher cannot follow statically. Its message is the `_UnfollowedChdir` message D16 gives, with the word `env -S`.

A letter neither `env` knows makes both exit with an error before running the program, so the walk treats it as taking no argument. Treating a letter as argument-taking when one platform's `env` does not (`-a`, `-L`, `-U`, `-P` on GNU) can only skip a word the other platform reads as the program, after which the walk stops anyway: deny-biased at worst. A nested `env` (`env -u X env -C <dir> …`) is not followed, as D16 already does not follow a wrapper before `env`; that is the indirection residual D16 names.

**Filter keys, read by record.** `_pure_sync_head` runs `git config -z --show-scope --get-regexp '^filter\.'` (git 2.53, checked: each record is `<scope>\0<key>\n<value>\0`, or `<scope>\0<key>\0` for a key with no value; a value may hold newlines, never a NUL). The output is split on NUL; it must end with a NUL and hold an even number of fields, each scope field non-empty with no newline and each key field starting `filter.`, or the sync is not pure (`None`). Otherwise the sync is not pure exactly when a record's scope is neither `global` nor `system`, as D17 says. Exit 1 (no key) is still pure and any other non-zero exit still not. A record that cannot be read never raises: the check returns `None`, and the run is the task's.

Nothing else in D16 and D17 changes.

## Risks / Trade-offs

- [A sync left open becomes a free retry loop] → Only while the working tree holds nothing but the sync's own result (D1); the moment task code is staged, unstaged or untracked, runs are the task's again.
- [A recorded run hides another red] → It can't pass READY or the merge (D5, D7); the row is in the PR for review.
- [The 5-log rotation drops the red run's output before the verb runs] → A run never rotates away its own logs (D3), however many recipes it ran; only five later runs of the same gate can. Then the verb refuses and names re-running the commit gate; nothing is recorded on missing evidence.
- [An agent reaches `accept-red` by indirection under `human`] → Layer 1's known residual (D8); the row is in the PR, and READY and the merge still need the full `ci` green.
- [A mid-task sync halts under `human`] → By construction while the started task's tests are red (D1); the prompt says to sync before implementation edits or after the commit, and `agent` lets the lane record it.
- [D11 lets a commit through with an authored test missing from it] → Only the started task's, only unedited and unstaged, only on a pure sync; the task's own commit still needs it staged at its placed blob, and every head check still needs it committed.
- [Ids that are substrings of unrelated output lines] → The check is a sanity check, not proof (D5); a reviewer reads the ids.
- [`merge-tree` unavailable (git < 2.38)] → D13 needs `git merge-tree --write-tree`, so on older git no sync is pure and every sync run stays the task's, as in 0.15 (fail closed).
- [A global ignore file makes syncs impure (D14)] → Runs stay the task's, as in 0.15; committing the pattern to `.gitignore` restores the exemption.
- [A `GIT_…=` token in an unrelated part of the command line denies the verb (D12)] → Deny-biased; the agent drops it, or a human runs the verb from a terminal.
- [A one-sided conflict resolution is no longer pure (D13)] → It drops lines, which is the task's judgement; such a sync's runs stay the task's, as D1 already said of a hand resolution.
- [A background process patches and reverts a file between the checks (D15)] → The sync is judged before and after the run, not during it; a process the gate's tool starts that edits a tracked file after the pre-run check and restores it before the post-run check makes one run judge an edit while its row stays a sync's. Closing that needs a filesystem watch for the whole run, which the shim does not own; the row is in the PR, and READY and the merge still need the full `ci` green.
- [A gate's tool writes a self-ignoring cache directory (D17)] → The sync is impure from that run on, so its runs stay the task's, as in 0.15; a committed ignore rule naming the directory restores the exemption (SETUP.md).
- [A filter defined in the repository's own config, such as a large-file filter installed with a local scope (D17)] → Every sync is impure, so its runs stay the task's; defining the filter in the user's config restores the exemption.
- [Submodules (D14, D17)] → Not tested. A submodule's own working tree is not read: a submodule whose checked-out commit differs from the index shows in `git diff --name-only` and makes the sync impure, but `diff.ignoreSubmodules` or `submodule.<name>.ignore` set to `all` in the repository's config would hide that; edits inside a submodule never charge or spare a task of the superproject. Fail-open in that one case, deliberately not covered here.
- [An `env` option only one platform knows is read as taking an argument (D18)] → It can only skip a word after which the walk stops; at worst a command is denied that would have been judged, and the agent drops the option or uses `cd <dir> &&`.
- [`logs` on every `unit`/`ci`/`confirm` row grows the ledger] → One short path per run.

## Migration Plan

None. A ledger without `sync`, `known_red` or `logs` reads them as `None`. The git-layer template is unchanged, so no `git-hook-refresh` is offered; the new `PreToolUse` hook arrives with the plugin and takes effect in a new session. Rollback is a revert; `sync-red` rows already written are then ignored by the old shim, and the sync commits they allowed are classified by the old audit as ungated (tainted until the head's full `ci` clears them).
