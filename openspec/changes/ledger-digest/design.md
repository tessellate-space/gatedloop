# Design

## Context

`gates stats` is a family of pure aggregations over `_read_ledger_rows_and_skipped`: `stats_from_rows` (time, byte-stable), `outcomes_from_rows` and `plans_from_rows`, each a separate function because adding keys to an existing document changes every `--json` consumer's output. `cmd_stats` resolves scope, refuses conflicting views before reading, and delegates. `tests/contract.json` records the flag set and the top-level keys of the default `gates stats --json`.

## Goals / Non-Goals

**Goals:**
- One call that tells the story of one finished (or running) change from its ledger alone.
- A stable, sorted-key JSON document a roll-up script can aggregate.
- Read-only, stack-agnostic, bounded free text.

**Non-Goals:**
- A cross-change roll-up (`--all`): the JSON is what a project aggregates.
- Reading `.gatedloop/out/` reports, retries and timeouts: the ledger records neither as a row, so the digest does not invent them.
- Deleting anything, or writing the digest to disk: the project redirects stdout where it wants.

## Decisions

### D1: A `--digest` view of `gates stats`, not `gates digest`

A new command adds a surface to learn for something `gates stats` already is: a read of the durable ledger. The existing views are flags (`--outcomes`, `--plans`), so `--digest` follows them. The alternative of always printing it in the default view was rejected: it would change `gates stats --json` for every consumer. The change name is resolved as the other views do (`--change`, else the current change branch), and a missing ledger exits 1 with the same message.

### D2: A pure `digest_from_rows(rows)` over parsed rows

Parsed rows in, a document out, no I/O or clock, in file order (never by `ts`, so clock skew cannot reorder it). Rows whose `ts` is unusable are still read, since the digest uses order, not time. Other-era rows with missing fields are tolerated: a field that is absent reads as null, never an error. `skipped_lines` is the reader's count, reported as `data_quality.skipped_lines`.

### D3: Red-to-green pairs

Gate rows are those `stats_from_rows` counts: a `gate` not in `NON_GATE_EVENTS`, with an integer `exit` and a non-blank `task`. For each `(task, gate)` in file order, a streak starts at the first non-zero `exit` and ends at the next zero `exit`. Each streak is one entry `{"gate", "attempts", "resolved"}`: `attempts` is the runs in the streak including the resolving green run, or the reds so far when unresolved, and `resolved` says whether a green ended it. A gate that was green on its first run has no entry. Entries are in the order their streaks began. A row with `outcome: precondition-failed` records a gate that was not run (exit 75, `requires` unmet), so it joins no streak and is counted in `data_quality.precondition_refusals`. Gate rows with no task are not attributed; they are counted in `data_quality.gate_rows_without_task`.

### D4: Escalation, defect and restart rows per task

- A `halt` row gives `{"cause", "detail", "resolved"}`; `resolved` is true when a `task-start` row follows it in file order, the same reading `_outstanding_halt` uses.
- A `test-defect` row gives `{"kind", "cites", "detail"}` (`cites` is the list, `[]` when absent), a `test-defence` row `{"cites", "detail"}`.
- A `restart` row adds one to the task's `restarts`.
- A row whose task is absent or blank is reported under the task key `(none)`.

`detail` is cut to its first 200 characters with `…` appended when it was longer; null stays null.

### D5: Reviews and the plan loop

- Each `review` row gives `{"task", "verdict", "via", "scope", "attempt"}` in file order: `verdict` is `clean` for `exit` 0, else `findings`; the other fields are the row's own, null when absent (a row before `review-provenance` has no `via`).
- The plan section is `{"loops", "rounds", "stalls", "resumes", "returns", "checker_returns"}`: `resumes` counts `plan-round` rows with outcome `resume`, `loops` is 0 with no `plan-round` row and `1 + resumes` otherwise, `rounds` counts outcome `open`, `stalls` outcome `stalled`; `returns` lists each `plan-returned` row as `{"by", "class"}` in file order, never its `words` or `ref`; `checker_returns` counts `plan-review` rows with verdict `findings` or `question` by checker, like `--plans`.

### D6: The document and the human report

```json
{"change": "<name>", "data_quality": {"gate_rows_without_task": 0, "precondition_refusals": 0, "skipped_lines": 0},
 "plan": {...D5}, "reviews": [...D5], "schema": 1,
 "tasks": {"<id>": {"defects": [], "defences": [], "halts": [], "red_green": [], "restarts": 0}}}
```

Printed with `sort_keys`, one document, nothing else on stdout. `tasks` has one key per task id found on a gate row that D3 counts, or on a halt, defect, defence, restart or `task-start` row, plus `(none)` when a halt, defect, defence or restart row has no task (a gate row with no task is counted in `data_quality` instead; review rows are listed under `reviews`), and each task always carries all five keys. A field added later bumps `schema` only if an existing field changes meaning; additions leave it.

The human report, `--digest` without `--json`, prints per change a header `=== <change> (digest) ===`, then per task in natural order `task <id>` followed by indented lines `red-green: <gate> x<attempts> resolved|unresolved`, `halt: <cause> resolved|outstanding - <detail>`, `defect: <kind> cites=<a,b> - <detail>`, `defence: cites=<a,b> - <detail>`, `restarts: <n>` (only the lines the task has); a `reviews:` line `reviews: <n> (clean <c>, findings <f>; subagent <s>, inline <i>)`; a `plan:` line `plan: loops <l>, rounds <r>, stalls <s>, resumes <u>, send-backs <n>`; one `  checker returns: <checker> <n>, ...` line when any; and a data-quality line `skipped lines <n>, gate rows without a task <m>, precondition refusals <p>`. Column cosmetics are not the contract.

### D7: Refusals

`--digest` with `--all`, `--epic`, `--outcomes`, `--plans` or `--cost` exits 1 naming the clash, before anything is read. `--idle-gap` is accepted and ignored. This extends the refusal block `--plans` already has.

### D8: Contract files

The flag changes the public surface, so `tests/contract.json` and `tests/parser-structure.json` are regenerated with their `--write` by the task that adds the flag, task 1.1 (a flag with a stale snapshot fails `ci`, so the two cannot be separate commits). The default `gates stats --json` top-level keys are unchanged, and a test pins that: task 1.3 asserts each existing view's exact top-level keys (`--json`, `--cost --json`, `--outcomes --json`, `--plans --json`). The regenerated `tests/contract.json` cannot be that oracle, since task 1.1 rewrites it in the same commit that could leak a key.

## Risks / Trade-offs

- A digest reads only what the ledger holds, so a change whose ledger was never committed or was removed has none. That is the same limit the other views state.
- `detail` text is the implementer's own and may name project files. It is already in the committed ledger, and is cut to 200 characters; the digest adds no new disclosure.
- Interactions: none with the other parallel plans. `author-read-provenance` adds a ledger event; the digest ignores events it does not list.
