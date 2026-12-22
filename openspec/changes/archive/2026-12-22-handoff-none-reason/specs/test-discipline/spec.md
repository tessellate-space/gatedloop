## ADDED Requirements

### Requirement: A full handoff carries every open none or preserve task's reason

`gates tests handoff <change>` without `--task`, and its `--dry-run`, SHALL refuse, recording nothing, when an unchecked task tagged `none` or `preserve` holds neither tests nor a `NO-TESTS` reason. The refusal SHALL name every such task in the commit check's sentence, `task <N.M>: the handoff has neither tests nor a NO-TESTS reason for it`, and where its reason is written.

#### Scenario: A full handoff omits a none task's reason

- **WHEN** task 2.1 is tagged `[oracle: none]` and unchecked, and a full handoff holds tests for 1.1 and nothing under `2.1/`
- **THEN** it exits 1 with `task 2.1: the handoff has neither tests nor a NO-TESTS reason for it` and the path `<holding area>/2.1/NO-TESTS`, and no ledger row is written

#### Scenario: A preserve task is held to its reason alike

- **WHEN** task 3.1 is tagged `[oracle: unit preserve]` and unchecked, and a full handoff holds nothing under `3.1/`
- **THEN** it exits 1 naming task 3.1 in the same sentence

#### Scenario: Every uncovered task is named at once

- **WHEN** tasks 2.1 (`none`) and 3.1 (`unit preserve`) are both unchecked and both hold nothing
- **THEN** the one refusal names 2.1 and 3.1

#### Scenario: The dry run refuses alike

- **WHEN** the preflight store holds tests for 1.1 and nothing under `2.1/`, task 2.1 tagged `[oracle: none]`
- **THEN** `gates tests handoff <change> --dry-run` exits 1 with the same sentence, naming the store's path, and writes no digests

#### Scenario: A completed none task is not required

- **WHEN** task 2.1 is tagged `[oracle: none]` and checked in `tasks.md`, and a full handoff holds nothing under `2.1/`
- **THEN** this requirement does not refuse the handoff

#### Scenario: A per-task handoff of another task

- **WHEN** task 2.1 is tagged `[oracle: none]` and holds nothing, and `gates tests handoff <change> --task 1.1` is run with 1.1's tests held
- **THEN** this requirement does not refuse it

#### Scenario: The commit check keeps its sentence

- **WHEN** an unplaced task in flight has neither tests nor a reason in the recorded handoff and its implementation is staged
- **THEN** the commit check still refuses with `task <N.M>: the handoff has neither tests nor a NO-TESTS reason for it`, followed by its own route (re-dispatch the author, then a `--task` handoff)
