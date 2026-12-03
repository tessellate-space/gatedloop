# Proposal

## Why

The test author's boundary ("never read a function body of the code under change, never read an existing test except a declared rewrite") is a stated guarantee that only its prompt enforces (#227). The implementer's side of the split is hook-enforced; the author's side has no hook, no record, and therefore no data on whether it holds. Before deciding whether to refuse reads, we need to see what the author actually reads.

## What Changes

- A new opt-in manifest key, `loop.author-reads: record | skip` (default `skip`). Under `skip` nothing is written and the new hook exits before starting Python for every call that is not the test author's.
- A new hook script, `hooks/record-author-reads.sh`, registered for `PreToolUse` on `Read|Grep|Glob|Bash` and for `SubagentStop` on the test-author agent. For the test-author subagent only, it pipes the host's payload to a new internal subcommand, `gates tests reads`, and always exits 0. It never blocks a tool call.
- `gates tests reads` keeps a per-agent scratch log of each call while the author runs (in the ignored `.gatedloop/out/`), and closes it into one `author-reads` ledger row per dispatch in the change's ledger. It closes when the author runs `gates tests handoff` (real or `--dry-run`) and again when the subagent stops. The row classifies every path the author touched against the brief's allowed set: `brief`, `interface`, `test`, `other` or `list`.
- `gates tests show` (and `--preflight`, and `--json`) prints an advisory per dispatch: counts by class and every path outside the brief. `gates merge` step 1 prints one advisory line when any dispatch read outside it. Neither refuses anything.
- `/gatedloop:upgrade` offers the key. README, SETUP and AUTOMATION describe it, and `agents/test-author.md` says its reads may be recorded.
- **Deferred, on purpose:** a `PreToolUse` refusal of reads outside the brief. This change gathers the data that decides whether a refusal is worth its false positives, and records the calls at exactly the point where a refusal would sit.

Rejection test: this makes a stated guarantee (the author stays blind) observable, the first step towards making it enforceable. It authors no artifact and names no stack command.

## Capabilities

### New Capabilities

- `test-author-reads`: recording which paths the test-author subagent reads, classifying them against its brief, and reporting reads outside the brief as an advisory.

### Modified Capabilities

None. `test-discipline` keeps its requirements. The author's boundary is unchanged; only its observation is new.

## Impact

- `bin/gates`: a new `tests reads` subcommand, an `author-reads` ledger event (in `NON_GATE_EVENTS`), two new `LEDGER_ROW_FIELDS` (`reads`, `preflight`) appended after `adopted` and before `v`, a new `loop.author-reads` key, an advisory in `_tests_show`/`_preflight_show`, and one advisory line in `_merge_prove_head`.
- `hooks/record-author-reads.sh` (new) and `hooks/hooks.json` (two new entries). `hooks/_gate_match.py` is imported for its tokenizer, never edited.
- `schema/gates.schema.json`, `adoption/catalog.json`, `agents/test-author.md`, README.md, SETUP.md and AUTOMATION.md.
- `tests/contract.json` and `tests/parser-structure.json` are regenerated. The canonical ledger field set, `tests/_ledger_fields.py`, is rewritten.
