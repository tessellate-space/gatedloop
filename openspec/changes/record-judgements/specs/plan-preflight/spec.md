## ADDED Requirements

### Requirement: A plan-review row records what its checker found

`gates plan record` SHALL carry `finding_count` and `findings` on the `plan-review` row it writes, read from the report it stores. For a `lens:<lens-id>` checker, a finding SHALL be a report line that, after leading whitespace, list markers (`-`, `*`), emphasis characters (`*`, `_`, `` ` ``) and an optional `question:` prefix are trimmed, begins with a built-in lens id followed by ` #<n>`. `finding_count` SHALL be the number of such lines, and `findings` at most 20 entries in report order, each `{rule: "<lens-id> #<n>", path: null, statement: null}`, the first citation on the line. For the `authored-review` checker, findings SHALL be read from the report's finding lines exactly as the `review-provenance` capability reads a reviewer's reply. For every other checker, and for a record with no report, both SHALL be null. The report itself SHALL stay where it is stored today, and no other text of it SHALL enter the row. No refusal, verdict or exit code of `gates plan record` SHALL change.

#### Scenario: A lens's findings are counted and cited
- **WHEN** a round is open and `gates plan record <change> --checker lens:gatedloop.implementability --verdict findings --report r.md` runs, where `r.md` holds two lines beginning `` `gatedloop.implementability #2` `` and `gatedloop.implementability #4`
- **THEN** the `plan-review` row carries `finding_count: 2` and `findings` citing `gatedloop.implementability #2` and `gatedloop.implementability #4`, with null paths and statements

#### Scenario: A question is a finding too
- **WHEN** the report holds the line `question: gatedloop.zero-decision #1 — task 2.1 — retention period — 30 or 90 days`
- **THEN** the row counts it and cites `gatedloop.zero-decision #1`

#### Scenario: A clean lens report
- **WHEN** `gates plan record <change> --checker lens:gatedloop.implementability --verdict clean --report r.md` runs and `r.md` is the one line `clean`
- **THEN** the row carries `finding_count: 0` and `findings: []`

#### Scenario: The authored-set review's finding lines
- **WHEN** `gates plan record <change> --checker authored-review --verdict findings --report r.md` runs and `r.md` holds one finding line citing `gatedloop.test-quality #13`
- **THEN** the row carries `finding_count: 1` and that finding with its path and statement

#### Scenario: A checker with no finding form
- **WHEN** `gates plan record <change> --checker test-author --verdict findings --report r.md` runs, or `gates plan record <change> --checker dry-run` runs
- **THEN** the row carries `finding_count: null` and `findings: null`

### Requirement: Every plan loop's ending is a row

`gates plan submit <change>` SHALL, when the change's ledger holds a `plan-round` row and no `plan-end` row follows the last `plan-round` or `plan-review` row, append one `plan-end` row before anything else it writes. The row SHALL carry the current loop, `round` (the number of rounds the loop opened), the latest round's tier, the plan's current `plan_sha` and `tasks_sha`, and `outcome`, computed by the shim from the rows and the manifest, from a closed set, first match wins: `question` when a checker of the loop recorded a question; `green` when every checker of the loop's latest round recorded `clean`; `stalled` when the loop holds a `stalled` row; `spent` when the loop opened as many rounds as its latest round's tier allows; and `stopped` otherwise. With no `plan-round` row in the ledger, it SHALL append no `plan-end` row.

#### Scenario: A green loop's end
- **WHEN** every checker of loop 1's round 2 recorded `clean` and `gates plan submit <change>` runs
- **THEN** one `plan-end` row is appended with `loop: 1`, `round: 2` and `outcome: green`

#### Scenario: A light loop whose lens had findings
- **WHEN** a light-tier loop's single round recorded `findings` for its lens, the planner amended the plan, and `gates plan submit <change>` runs
- **THEN** the `plan-end` row carries `outcome: spent` and `round: 1`

#### Scenario: A full loop that used its budget without a stall row
- **WHEN** under the default budget a full-tier loop opened five rounds, the fifth recorded `findings`, no `gates plan round` ran after it, and `gates plan submit <change>` runs
- **THEN** the `plan-end` row carries `outcome: spent` and `round: 5`

#### Scenario: A loop stopped before its budget was used
- **WHEN** a full-tier loop opened two rounds, the second recorded `findings`, and `gates plan submit <change>` runs
- **THEN** the `plan-end` row carries `outcome: stopped` and `round: 2`

#### Scenario: A stalled loop
- **WHEN** the loop's last `plan-round` row has outcome `stalled` and `gates plan submit <change>` runs
- **THEN** the `plan-end` row carries `outcome: stalled`

#### Scenario: A loop stopped on a question
- **WHEN** a lens recorded `question` in the loop's latest round and `gates plan submit <change>` runs
- **THEN** the `plan-end` row carries `outcome: question`

#### Scenario: An ended loop is not ended twice
- **WHEN** `gates plan submit <change>` runs twice with no plan-loop row between the two runs
- **THEN** the ledger holds one `plan-end` row for the loop

#### Scenario: A resumed loop gets its own end
- **WHEN** loop 1 has a `plan-end` row, the planner runs `gates plan resume`, opens and records a green round of loop 2, and runs `gates plan submit <change>`
- **THEN** a second `plan-end` row is appended with `loop: 2` and `outcome: green`

#### Scenario: No loop ran
- **WHEN** `loop.plan-preflight` is `skip` and the ledger holds no `plan-round` row
- **THEN** `gates plan submit <change>` appends no `plan-end` row

### Requirement: A plan's submission for approval is a row

`gates plan submit <change> [--prompted-by <event>@<ts>]` SHALL append one `plan-submitted` row carrying the plan's current `plan_sha` and `tasks_sha`, `sha` (the digest `gates approval sha <change>` prints for the working tree), the current loop, and `outcome`: `opened` when the change's ledger holds no earlier `plan-submitted` row, else `amended`. `--prompted-by` SHALL name the row that prompted an amendment as `<event>@<ts>`, where `<event>` is one of `halt`, `refusal`, `plan-returned`, `test-defect` or `intervention` and `<ts>` parses as an ISO 8601 timestamp; the value SHALL be recorded in the row's `ref` exactly as given. The shim SHALL check its form only, never that such a row exists in this ledger. A malformed `--prompted-by` or an unknown change SHALL exit 1 and write nothing, the `plan-end` row included. The propose path SHALL run `gates plan submit <change>` before it commits a plan for a new plan PR and before it commits an update to an open one, and SHALL stage the ledger with the plan.

#### Scenario: The first submission
- **WHEN** the ledger holds no `plan-submitted` row and `gates plan submit <change>` runs
- **THEN** one `plan-submitted` row is appended with `outcome: opened`, the plan's `plan_sha` and `tasks_sha`, and `sha` equal to what `gates approval sha <change>` prints

#### Scenario: An amendment names what prompted it
- **WHEN** the ledger holds a `plan-submitted` row and `gates plan submit <change> --prompted-by halt@2026-12-20T10:15:00+00:00` runs
- **THEN** the new row carries `outcome: amended` and `ref: "halt@2026-12-20T10:15:00+00:00"`

#### Scenario: A malformed reference is refused
- **WHEN** `gates plan submit <change> --prompted-by "the halt on Tuesday"` runs
- **THEN** it exits 1 naming the accepted form and events, and appends no row

#### Scenario: The propose path submits before it commits
- **WHEN** `/gatedloop:propose` commits a plan for a new plan PR
- **THEN** it ran `gates plan submit <change>` first, and the plan commit holds the `plan-submitted` row

### Requirement: The end and submission rows decide nothing

No approval, handoff, merge, implementation check, round count, `gates plan record` refusal or `gates plan status` output SHALL read `plan-end` or `plan-submitted` rows, or the `findings` and `finding_count` fields of a `plan-review` row.

#### Scenario: The loop reads the same with or without them
- **WHEN** a change's ledger gains a `plan-end` and a `plan-submitted` row after a green round
- **THEN** `gates plan status <change> --json` prints what it printed before, and `gates plan round <change>` counts the same rounds
