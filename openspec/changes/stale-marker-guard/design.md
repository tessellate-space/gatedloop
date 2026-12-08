# Design

## Context

See proposal.md for why. The relevant mechanics today:

- Both commit hooks (`hooks/gate-commit.sh`, `templates/git-hooks/pre-commit`) run `gates discipline check-commit <tree>`. `cmd_discipline` calls `_check_commit_verdict`, which allows a ledger-grade commit (only `.gatedloop/runs/**` staged), a planning-grade commit (every other staged path under `openspec/**` or the rules doc) or a commit whose staged tree has a `ci` marker (or a `unit` one under `loop.ci-at: ready`), and writes a one-token verdict file the hooks branch on.
- Evidence is bound to the ledger-normalized tree (`_normalize_tree`, `.gatedloop/runs/**` stripped). `gates run live-check` writes a `live-check` marker for the head's tree (a `verdict: skip` marker when no probe applies). `gates run verify` writes no marker; its green ledger row names the tree, and `gates merge` step 1 (`_merge_prove_head`) finds it by comparing normalized trees. The `ci` marker is keyed on the staged tree.
- So a `tasks.md` commit after the final gates is planning-grade and allowed, moves the normalized tree, and leaves the head with none of the evidence step 1 requires. The audit (`gates audit`) also records the new commit as tainted, or vouched once an unscoped `ci` passes on the new head.

## Goals / Non-Goals

**Goals:**
- Name the stale-making commit at the moment it is made, with the evidence it stales, the re-runs and the ordering rule.
- Let a project choose to refuse it, with an acknowledgement that leaves a durable record.
- Keep both commit hooks consistent with no hook change.

**Non-Goals:**
- Changing `gates merge`: step 1 still refuses a head without its evidence, with its present message.
- Acceptance rows. An `acceptance` row is also bound to the tree, but it is a human's verdict recorded later; this change is about the gates the loop runs.
- Re-running anything automatically, or changing the audit's taint and vouching rules.
- Default-on refusal (D3).

## Decisions

### D1. The check runs in `cmd_discipline`, after an allow

After `_check_commit_verdict` returns exit 0 with a token other than `ledger`, `cmd_discipline`'s `check-commit` branch runs one new helper, `_stale_evidence_check(m, root, tree)`, before writing the verdict token. It returns the exit code: 0 (nothing to report, an advisory, or an acknowledged commit) or 1 (a refusal, no token written). A denial from `_check_commit_verdict` is returned unchanged, so a commit with no `ci` marker is refused as before and the new report never hides it.

The helper applies only when all of these hold, and otherwise prints nothing:
- the current branch names an active change (`_current_branch`, `_is_active_change`), so the merge target, `plan/*` branches and the detached HEAD `gates merge` commits on are untouched, and so are the shim's own commits (`_merge_commit`, the record and approval commits of `gates record-merged`, which run on the target or detached);
- the head resolves (`_head_tree`), and `_normalize_tree(staged) != _normalize_tree(head)` (a ledger-only diff never gets here, and nor does any diff that normalizes to the head's tree);
- the head's normalized tree carries completion evidence (D2).

Why here and not inside `_check_commit_verdict`: the verdict function decides which grade allows the commit; this is a condition on top of any allow, and keeping it separate leaves that function's grades untouched. `preserve-oracle-gaps` (PR #329) adds its review condition inside `_check_commit_verdict`; the two compose (theirs refuses first, then this runs), and only a textual rebase is expected wherever both land.

Alternatives: a new hook script (rejected: two hooks would need it, and the git layer would drift from the tool layer); a check in `gates merge` only (that is today's behaviour, and the problem).

### D2. Completion evidence is a green `verify` row or a `live-check` marker on the head's tree

- `live-check`: `_read_marker(root, "live-check", normalized_head)` is not `None`, pass or `skip`. The commit runs in the worktree holding the branch, so this worktree's store is the one that ran it.
- `verify`: the change's working ledger (`_read_ledger_rows(root, change)`) holds a row with `gate: verify`, `exit: 0` and a `tree` whose normalized form equals the head's, the same comparison `_merge_prove_head` uses.
- `ci`: an unscoped (`full`) `ci` marker for the head's tree is **named** in the report when present, because the commit stales it too, but it is never a trigger: every task commit's head carries the previous task's `ci` marker, and the report must stay silent through the task loop.

The report lists the present evidence in the order `ci`, `verify`, `live-check`, and the re-runs in the same order: `gates run ci` (with nothing staged), `gates run verify`, `gates run live-check`.

### D3. Opt-in refusal: `loop.stale-markers: allow | refuse`, default `allow`

New adopter-facing refusals ship opt-in unless the plan says otherwise. Under `allow` (or the key absent) the report is printed and the commit allowed, so upgrading refuses nothing that was allowed. Under `refuse` the commit is denied unless acknowledged (D4). The key's description in `schema/gates.schema.json` says what each value does; `gates validate` rejects any other value, naming `allow` and `refuse`, as `loop.review` does. `adoption/catalog.json` gains a `stale-markers` item (`since: 0.15.0`, detector and action `manifest-key` on `loop.stale-markers`, `applies_when: null`) shaped like `review`, with declining (Recommended, `allow` applies), `allow` and `refuse` as options. Its question states both values, as the upgrade-adoption spec requires; task 4.1 gives the question and the three labels verbatim.

Whether 1.0 should flip the default to `refuse` is the maintainer's call; this change does not take it.

Where the advisory is seen: `gates discipline check-commit` prints it on stdout with the allow; the git-layer hook echoes the check's output, so the agent reads it in `git commit`'s output; the Bash `PreToolUse` hook prints nothing on an allow, as it does today. Under `refuse` both hooks show the denial, which is where the issue's cost is saved.

### D4. The acknowledgement is a ledger row the shim writes, keyed on the head and the staged tree

`gates ledger ack-stale --reason "<why>"` (public; the `discipline` group is internal per `tests/contract.json`, and `ledger record-ready` is the public precedent for a row an operator records):

1. Refuses (exit 1, no row), checking in this order and printing exactly one line on stderr:
   - a blank or missing reason: `gatedloop: ack-stale needs a non-blank --reason saying why this commit must land after the final gates.`
   - the current branch names no active change (a detached HEAD reads as `HEAD`): `gatedloop: nothing to acknowledge: the branch '<branch>' names no active change.`
   - the staged tree normalizes to the head's: `gatedloop: nothing to acknowledge: the staged diff changes only ledger rows.`
   - the head carries no completion evidence (D2): `gatedloop: nothing to acknowledge: the head's tree has no green verify and no live-check.`
2. Appends `{gate: "stale-ack", exit: null, change, tree: <normalized staged tree>, sha: <head sha>, detail: <reason>}` through `_append_ledger_row` (no new field), and adds `stale-ack` to `NON_GATE_EVENTS`.
3. Stages the change's ledger file (`git add -- <ledger>`), so the row lands in the commit it acknowledges. Staging it changes the raw staged tree but not the normalized one, so the row still matches.
4. Prints the D5 report's first two lines and `gatedloop: acknowledged — commit, then re-run the gates above.`

`_stale_evidence_check` allows under `refuse` when a `stale-ack` row in the working ledger has `sha` equal to the head commit and `tree` equal to the normalized staged tree. Keying on both makes it single-use by construction: the commit moves the head, so the row can never cover a second commit, and staging anything more after it changes the tree. A repeat `ack-stale` for the same head and staged tree is not refused: it appends another row, and the check's acknowledged line names the `detail` of the latest matching row in ledger order, so a corrected reason replaces the earlier one in the report while both stay on record.

Alternatives:
- **A commit-message trailer** (the issue's suggestion). Rejected: the git `pre-commit` hook runs before the message exists, so the git layer could not see it and the two layers would disagree; the tool layer would have to parse `-m`, `-F` and heredoc messages out of a command string; and the squash merge drops branch commit messages, so the record would not survive.
- **An environment variable on the commit command.** Rejected: invisible in history, and the `PreToolUse` hook would have to parse it from the command string.

### D5. The report's text

Lines, each prefixed `gatedloop: `:

1. `this commit changes the tree the final gates passed on; it stales: <ci, verify, live-check>.` (the present ones, D2)
2. `re-run after it: <gates run ci (nothing staged), gates run verify, gates run live-check>.` (matching line 1)
3. `record task outputs before the final gates; a commit that stages only ledger rows (.gatedloop/runs/**) is safe.`
4. One of:
   - under `allow`: `loop.stale-markers: allow — committing anyway; set refuse to require gates ledger ack-stale.`
   - under `refuse`, acknowledged: `acknowledged (stale-ack: <reason>) — committing.`
   - under `refuse`, unacknowledged (stderr, exit 1): `commit denied — loop.stale-markers: refuse. If this commit must land now (a fix after a red verify or live-check), run gates ledger ack-stale --reason "<why>" with it staged, then commit again.`

On an allow, lines 1–4 go to stdout after the grade's own allow line; on the denial, all four go to stderr. The hooks add their usual denial line after it.

### D6. Prompts and docs

- `skills/tdd-apply/SKILL.md` §7.5 gains one paragraph before step 0: record every task output (task notes, eval results, walkthrough notes in `tasks.md`) and commit it before the final gates; a commit after them that changes more than ledger rows stales their evidence, and the merge refuses until they re-run; a commit that stages only ledger rows is safe; under `loop.stale-markers: refuse` a commit that must land after them (a fix after a red `verify` or `live-check`) needs `gates ledger ack-stale --reason "<why>"` first, and the gates it names re-run after it. Any other commit the check refuses is the user's call: the skill asks before acknowledging it.
- `agents/tdd-implementer.md` gains the ordering rule as one bullet in §5 ("Gates still block — never force"), with the acknowledgement rule the maintainer decided (2026-12-08, option (c) of the plan loop's question). The implementer cannot ask, so the rule leaves it nothing to decide:
  - **It may acknowledge only its own fix after a red change-level gate.** It runs `gates ledger ack-stale` only when the refused commit is its fix for a `gates run verify` or `gates run live-check` that it ran itself, in this run, on the current head, and that exited non-zero. The `--reason` names that gate and what failed. Each such fix counts toward that gate's two focused fix attempts (§5), so `refuse` costs it one command per fix and never more fixes.
  - **Any other refused commit halts.** A record commit (task outputs, walkthrough notes, eval results) or anything else the check refuses is never acknowledged by the agent: such content belongs before the final gates. It discards the staged change (§3) and HALTs with cause `other`, detail `stale-markers: <staged paths> stale <evidence>; record them before the final gates or a human runs gates ledger ack-stale`. The halt-cause table gains that row.
  - **An acknowledgement never replaces the re-runs** before READY: after the acknowledged commit it re-runs every gate the refusal named.
  Why not let it acknowledge anything (option (a)): `refuse` would then slow the agent but never stop it. Why not never (option (b)): the fix after a red `live-check` is the one commit that must land after the gates, and halting on it would make `refuse` cost every red probe a human round-trip.
- SETUP.md documents the key, the subcommand and the `stale-ack` row; AUTOMATION.md's commit-check text says what the check reports and when it refuses; README.md's completion step names the ordering rule. These touch `skills/tdd-apply/SKILL.md` §7.5 and a new implementer bullet, not the 5f review bullet that `preserve-oracle-gaps` and `review-verdict-binding` edit.

### D7. Public contract

`tests/contract.json` gains `ledger ack-stale` (public, options `["--reason"]`, no positionals), regenerated with `python3 tests/test_contract.py --write`. No ledger field, exit code, status context or top-level manifest key changes. Several 0.15 plans regenerate the same file; whichever lands later regenerates it after rebasing.

Task 2.1 also regenerates `tests/parser-structure.json` (`python3 tests/test_parser_characterization.py --write`). Neither snapshot is an authored test, so task 2.1 declares no `rewrites:` for them: both are generated by the shim's own `--write` from the parser, the test author never writes them, and the authored-test lock holds only the paths a change places (and every test path only during a `preserve` task, which 2.1 is not). The implementer regenerates both as part of 2.1 and commits them with it; hand-authoring them through `rewrites:` would make the author reproduce a generated dump.

## Risks / Trade-offs

- [Under `allow`, an agent using only the Bash hook never sees the advisory] → the prompts carry the ordering rule; `refuse` is one key away; the git-layer hook shows it.
- [A legitimate fix after a red `live-check` meets a refusal under `refuse`] → the refusal names the acknowledgement and when it is legitimate; it costs one command and leaves the reason in the ledger.
- [The extra normalize calls add cost to every commit on a change branch] → two `_normalize_tree` calls (plumbing on a scratch index) and one ledger read, run only after an allow; no gate runs.
- [A worktree whose `live-check` ran elsewhere] → the commit is made where the branch is checked out, which is where its gates run; evidence held only in another worktree's store is not seen, and the check then reports nothing, which is today's behaviour.

## Migration Plan

Additive. With the key absent, the only visible change is the advisory on a commit that stales completion evidence. Rollback is a revert; a `stale-ack` row left in a ledger is a non-gate event to this shim; an earlier shim's `gates stats` would count it as a run of a gate named `stale-ack`, and nothing else reads it (task 2.1 checks the 0.14.0 shim on such a ledger).
