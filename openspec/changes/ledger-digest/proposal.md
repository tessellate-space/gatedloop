# Proposal

## Why

A change's run ledger (`.gatedloop/runs/<change>.jsonl`) is the only record of how the change went: which gates went red and how each was fixed, which halts and test defects occurred and why, how the reviews ran, how the plan loop went. When the change is merged and archived, its worktree, gate output and scratch space are removed, and the ledger is left as raw rows that nobody reads. A team that wants to learn from its changes (the same flake, the same halt cause, the same workaround recurring) has to write its own reader for the rows (issue #239).

The reader already half exists. `gates stats` aggregates the same ledger for time and tokens, `--outcomes` for autonomy and `--plans` for send-backs. What is missing is the per-task story: red-to-green pairs, halts with causes, defects and defences, restarts, review verdicts and how they ran, and the plan loop's rounds. This adds it as one more view of `gates stats`, not a new command.

It passes the rejection test as "gets a team running faster": it authors no artifact and names no stack command, and it turns what the ledger already records into something a person or a roll-up script can read in one call, so repeats become visible and fixable.

## What Changes

- **`gates stats --digest [--change <name>] [--json]`**, a view of its own beside `--outcomes` and `--plans`, for one change (the current change branch when `--change` is omitted). It reports:
  - per task: each red streak of a gate as a red-to-green pair (`gate`, `attempts`, `resolved`); its halts with `cause`, a truncated `detail` and whether a later task start resolved them; its test defects (`kind`, `cites`, truncated `detail`) and test defences (`cites`, truncated `detail`); its fresh restarts;
  - the convention reviews, each with its verdict, `via` (`subagent` or `inline`), `scope` and attempt;
  - the plan loop: loops, rounds, stalls and resumes, the send-backs by sender and class, and the checkers that returned findings or a question.
- **One JSON document under `--json`**, with a schema number, sorted keys and nothing else on stdout, documented in SETUP.md so a project-level roll-up can aggregate it.
- **Read-only.** No ledger row is written, nothing is deleted, no gate log is read. Free text is limited to the ledger's own `detail` fields, cut to 200 characters; a send-back's `words` are never copied.
- **The existing views are unchanged.** `gates stats`, `--outcomes`, `--plans`, `--cost`, `--epic` and `gates stats --json`'s top-level keys print exactly what they printed before.
- **Not combined** with `--all`, `--epic`, `--outcomes`, `--plans` or `--cost`: refused with exit 1, nothing read. Deletion and cleanup stay with the project, and a cross-change roll-up is the project's, from the JSON.
- Opt-in by construction: nothing runs unless `--digest` is passed; no manifest key.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `gate-economics`: adds the `gates stats --digest` view and its JSON document.

## Impact

- `bin/gates`: a pure `digest_from_rows`, a report and a formatter, the `--digest` flag, and the refusals in `cmd_stats`. No new ledger field or event.
- `tests/contract.json` and `tests/parser-structure.json` (the new flag), regenerated with their `--write`.
- README.md ("What each task cost" and the `gates` shim row) and SETUP.md (the stats section and command list, with the JSON shape).
- Overlaps with in-flight changes: none in `bin/gates` beyond `cmd_stats` and its parser entry. `author-read-provenance` adds a ledger event, which this view ignores until it is listed here deliberately.
