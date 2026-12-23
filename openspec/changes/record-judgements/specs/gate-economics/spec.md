## ADDED Requirements

### Requirement: `gates stats --judgements` reports the judged parts of the loop

`gates stats --judgements` SHALL read the same durable ledger as `gates stats`, with its scope resolution, `--all`, fail-loud refusal on a missing ledger and tolerance of other-era rows, and report per change, computed from ledger rows alone and deterministically:

- **reviews**: the `review` rows by verdict and by `via`; the findings recorded on them, in total (the sum of `finding_count`) and by rule-id from their listed entries, with entries beyond a row's listed twenty counted as `unlisted`; the uncited ones (a `findings` review whose `finding_count` is 0, and each listed entry whose rule is null); and, for each rule-id, what followed its findings: `cleared` when the review that carried it is followed by a clean `review` row for the same task and scope before any `halt` row for that task, `halted` when such a halt comes first, and `open` otherwise.
- **lenses**: per plan-loop checker, its `plan-review` rows (`runs`), those with verdict `findings` or `question`, the sum of their `finding_count`, the count of each `<lens-id> #<n>` cited, and the same runs and returns by round number.
- **loops**: the `plan-end` rows by outcome, every outcome of the closed set listed with zeros; the count of ended loops by the number of rounds they used; and the loops that have `plan-round` rows and no `plan-end` row.
- **refusals**: the `refusal` rows by `checker`, each with how many `halt` rows carry that checker.
- **waits on a human**, by kind: `ask` (the `ask` interventions, how many an `ask-answered` row closed, and the total and median of their `duration_ms`); `approval` (the `plan-submitted` rows, the approval rows (`approval-local`, which `gates approval attest --local` and `--merged` write) each preceded in file order by one, the total and median time from that latest submission's `ts` to the approval's, and how many approvals carry a `sha` other than that submission's); and `halt` (the `halt` rows, how many a later `task-start` row resolved, and the total and median time to it).
- **tokens by role**: per `role` of the `subagent-usage` rows, the dispatches, messages and tokens; the tokens of the change's counted `usage` rows as `session`; and the tokens of role rows by plan loop and round. The report SHALL say that role figures may already be inside `session` and are never added to it.

With `--all` it SHALL add an aggregate summing every per-change figure, with medians taken over the pooled values.

#### Scenario: A rule's findings and what followed them
- **WHEN** a change's ledger holds, for task 1.1, a `review` row with verdict `findings` and one finding citing `fail-loud-gates`, then a clean `review` row for task 1.1, and for task 2.1 a `findings` review citing `fail-loud-gates`, then a `halt` row for task 2.1
- **THEN** `gates stats --judgements --change <name>` reports `fail-loud-gates` with 2 findings, `cleared: 1`, `halted: 1` and `open: 0`

#### Scenario: An uncited review
- **WHEN** a ledger holds a `review` row with verdict `findings`, `via: subagent` and `finding_count: 0`
- **THEN** the reviews section counts one uncited review

#### Scenario: Lens yield by round
- **WHEN** a ledger holds `plan-review` rows for `lens:gatedloop.implementability`: round 1 with `findings` and `finding_count: 2` citing `#2` twice, and round 2 `clean`
- **THEN** the lenses section reports that checker with 2 runs, 1 return, 2 findings, `gatedloop.implementability #2: 2`, and round 1 with one return and round 2 with none

#### Scenario: How loops ended
- **WHEN** a ledger holds two `plan-end` rows, `green` after 2 rounds and `spent` after 5, and a third loop with `plan-round` rows and no `plan-end` row
- **THEN** the loops section lists `green: 1`, `spent: 1`, every other outcome as `0`, rounds `2: 1` and `5: 1`, and one unended loop

#### Scenario: Refusals and the halts that followed them
- **WHEN** a ledger holds three `refusal` rows with `checker: "discipline:check-commit"` and one with `checker: "budget:tokens"` followed by a halt carrying that checker
- **THEN** the refusals section lists `discipline:check-commit` with 3 and 0 halted, and `budget:tokens` with 1 and 1 halted

#### Scenario: Waits on a human
- **WHEN** a ledger holds an `ask` row closed by an `ask-answered` row with `duration_ms: 240000`, an unanswered `ask` row, a `plan-submitted` row at `09:00` followed by an approval row at `15:00` with the same `sha`
- **THEN** the waits report `ask` with 2 asks, 1 answered and a total of 240000 ms, and `approval` with 1 submission, 1 approval, a total of 21600000 ms and 0 changed after submission

#### Scenario: Tokens by role
- **WHEN** a ledger holds two `subagent-usage` rows with `role: "reviewer"` of 1000 and 3000 tokens, and `usage` rows totalling 50000 tokens
- **THEN** the report lists `reviewer` with 2 dispatches and 4000 tokens, `session` 50000, and says the role figures are not added to the session figure

### Requirement: The judgements view has a stable JSON shape

`gates stats --judgements --json` SHALL emit exactly one JSON document with sorted keys and nothing else on stdout, always carrying `schema` (the integer 1), `changes` (per-change objects with `change`, `reviews`, `lenses`, `loops`, `refusals`, `waits` and `roles`), `aggregate` (the same five sections and `roles`, summed) and `data_quality`, whatever the scope. The shape SHALL be documented in SETUP.md.

#### Scenario: JSON mode is machine-consumable
- **WHEN** `gates stats --judgements --json --change <name>` runs
- **THEN** stdout parses as one JSON object whose top-level keys are exactly `aggregate`, `changes`, `data_quality` and `schema`, with keys sorted at every level

### Requirement: The judgements view discloses what it could not use

`data_quality` SHALL count unparseable lines, rows without a usable timestamp, `review` rows with no findings record (`finding_count` null: an inline review or a row from before the field), loops with no `plan-end` row, `ask` rows with no `ask-answered` row, rows of the new kinds whose closed-set value is missing or outside its set (a `plan-end` outcome, a `refusal` without a `checker`, a `subagent-usage` role), and intervals that would be negative. A malformed row SHALL be counted and skipped, never a crash. The human report SHALL print the same disclosures and end by stating what the ledger cannot answer: the rows of a lane whose ledger never reached the checkout being read, a refusal made off the change's own branch, the findings of an inline review, a question not asked through the question tool, an approval attested from a review (`--pr`), which writes no ledger row, and a subagent whose stop was recorded in another checkout's ledger.

#### Scenario: A review row from before findings were recorded
- **WHEN** a ledger holds a `review` row with no `finding_count` key
- **THEN** the report prints normally, and `data_quality` counts one review with no findings record

#### Scenario: A malformed loop end
- **WHEN** a ledger holds a `plan-end` row whose outcome is `abandoned`
- **THEN** the loops section excludes it, and `data_quality` counts it

#### Scenario: The human report ends with what the ledger cannot see
- **WHEN** `gates stats --judgements` runs without `--json`
- **THEN** the report prints the data-quality line and ends with the closing statement of what the ledger cannot answer

### Requirement: The judgements view is a view of its own

`--judgements` SHALL be refused with exit 1, reading nothing, when combined with `--outcomes`, `--plans`, `--digest`, `--cost` or `--epic`, and SHALL ignore `--idle-gap`.

#### Scenario: Conflicting views are refused
- **WHEN** `gates stats --judgements --outcomes` runs
- **THEN** it exits 1 saying the two views cannot be combined, and reads no ledger

#### Scenario: The idle gap is ignored
- **WHEN** `gates stats --judgements --idle-gap 5` runs
- **THEN** it exits 0 and prints exactly what `gates stats --judgements` prints

### Requirement: The existing views ignore the new rows and fields

`gates stats` (with or without `--cost` or `--epic`), `gates stats --outcomes`, `gates stats --plans` and `gates stats --digest` SHALL produce byte-identical output with or without `refusal`, `plan-end`, `plan-submitted`, `ask-answered` and `subagent-usage` rows in the ledger, and with or without `findings`, `finding_count` and `role` on any row. None of those rows SHALL read as a gate run, an intervention, a halt, token spend or a change's first activity.

#### Scenario: Every existing view is unchanged
- **WHEN** a ledger with gate, halt, review and plan rows gains one row of each new kind and findings on its review rows
- **THEN** `gates stats --json`, `--outcomes --json`, `--plans --json` and `--digest --json` print exactly what they printed before
