## MODIFIED Requirements

### Requirement: The round budget is counted by the shim

`gates plan round <change>` SHALL count the rounds of the current loop from the change's `plan-round` rows. The budget SHALL be `loop.plan-preflight.rounds` (default 5) under the full tier and 1 under the light tier. When the budget is spent, it SHALL append a `plan-round` row with outcome `stalled`, exit 1 and say so. A round SHALL open only on a plan that passes `gates plan check`, and a refused open SHALL count no round.

#### Scenario: A stalled loop

- **WHEN** a full-tier loop under a manifest that does not set `rounds` has had five rounds and the planner runs `gates plan round` again
- **THEN** it exits 1 saying the loop stalled, and `gates plan status` reports `stalled`

#### Scenario: An explicit budget is kept

- **WHEN** the manifest sets `loop.plan-preflight.rounds: 3` and a full-tier loop has had three rounds
- **THEN** the next `gates plan round` exits 1 saying the loop stalled

#### Scenario: Static findings cost no round

- **WHEN** `gates plan round` finds an untagged task under `loop.task-oracle: required`
- **THEN** it exits 1 naming the task, and appends no `plan-round` row
