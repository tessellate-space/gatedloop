## ADDED Requirements

### Requirement: A shipped subagent's spend is recorded with its role

When a shipped subagent stops (`convention-review`, `test-author` or `plan-review`, with or without the `gatedloop:` prefix), a plugin hook SHALL pass the host's `SubagentStop` payload to the shim, which SHALL append one `subagent-usage` row carrying `role` (`reviewer`, `test-author` or `plan-reviewer`), the counts read from the subagent's own transcript at `agent_transcript_path` with the same reader and the same row fields (`tokens`, `window`, `messages`, `source`, `detail`) a `usage` row uses, the window open at its start and closed at the stop. The repository SHALL be resolved from the payload's `cwd`. On a change branch the row SHALL carry the change and the task in flight. On a `plan/<change>` branch whose change directory exists it SHALL carry that change, no task, and the plan loop's current `loop` and `round`. Anywhere else, and for any other subagent, nothing SHALL be written. A payload that is not a shipped subagent's stop SHALL exit 1 and write nothing, and the hook SHALL exit 0 whatever the shim does, reporting a failure on stderr. The row SHALL store counts only, never transcript text.

#### Scenario: A review's spend on a change branch
- **WHEN** on the change branch `x`, task 1.2 in flight, the `convention-review` subagent stops with a transcript holding three assistant messages
- **THEN** one `subagent-usage` row is appended with `role: "reviewer"`, `task: "1.2"`, `messages: 3` and the per-model counts of those messages

#### Scenario: A plan reviewer's spend in a plan round
- **WHEN** on `plan/x`, loop 1's round 2 open, the `plan-review` subagent stops
- **THEN** the row carries `change: "x"`, `role: "plan-reviewer"`, no task, `loop: 1` and `round: 2`

#### Scenario: Another subagent records nothing
- **WHEN** the `merge-runner` or `tdd-implementer` subagent stops
- **THEN** no `subagent-usage` row is written

#### Scenario: An unreadable subagent transcript
- **WHEN** the shipped subagent's transcript cannot be parsed
- **THEN** the row records null counts with the `unreadable-transcript` source, and the hook exits 0

### Requirement: Role rows never count toward the change's spend

A `subagent-usage` row SHALL be a breakdown of spend that `usage` rows may already include, never an addition to it. No token budget refusal, `usage` window start, `gates usage show` total, `gates stats` token figure, `gates stats --cost` amount or `--epic` roll-up SHALL read `subagent-usage` rows.

#### Scenario: The budget ignores role rows
- **WHEN** `loop.token-budget` is 2000000, the change's `usage` rows sum to 1900000 tokens and its `subagent-usage` rows to 400000
- **THEN** `gates run unit --task 1.3` runs the gate

#### Scenario: The economics report is unchanged
- **WHEN** `subagent-usage` rows are appended to a ledger
- **THEN** `gates stats --json` and `gates stats --cost --json` print exactly what they printed before

#### Scenario: A usage window does not start at a role row
- **WHEN** task 1.2's latest counted `usage` row ends at `10:00`, a `subagent-usage` row for task 1.2 is written at `10:20`, and the commit hook records usage at `10:30`
- **THEN** the new `usage` row's window starts at `10:00`
