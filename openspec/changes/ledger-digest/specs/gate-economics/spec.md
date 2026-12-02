## ADDED Requirements

### Requirement: `gates stats --digest` summarizes one change's ledger

`gates stats --digest [--change <name>] [--json]` SHALL read the change's durable ledger with the scope resolution, fail-loud refusal on a missing ledger and tolerance of other-era rows that `gates stats` has, and report, in file order and never by timestamp: per task, each red streak of a gate as `{gate, attempts, resolved}` (a streak starts at a non-zero `exit` and ends at the next zero `exit` of the same task and gate; `attempts` counts the runs in it including the resolving green run); each halt as `{cause, detail, resolved}` (`resolved` when a `task-start` row follows it); each test defect as `{kind, cites, detail}`, each test defence as `{cites, detail}`, and the number of fresh restarts; each convention review as `{task, verdict, via, scope, attempt}`; and the plan loop's `loops`, `rounds`, `stalls`, `resumes`, send-backs as `{by, class}` and returns by checker. It SHALL write no ledger row, delete nothing and read no gate output, SHALL cut each `detail` to 200 characters followed by `…`, and SHALL NOT copy a send-back's `words` or `ref`.

#### Scenario: A gate that went red and then green

- **WHEN** a ledger holds, for task 1.1 and gate `unit`, runs with exit 1, 1 and 0, and for gate `ci` a single run with exit 0
- **THEN** the digest's task `1.1` has one `red_green` entry `{gate: unit, attempts: 3, resolved: true}` and none for `ci`

#### Scenario: A red streak that never resolved

- **WHEN** a task's last two `ci` runs are exit 1 and exit 1, with no later green `ci` run
- **THEN** its `red_green` entry is `{gate: ci, attempts: 2, resolved: false}`

#### Scenario: Two streaks of one gate

- **WHEN** a task's `ci` runs are exit 1, 0, 1, 0
- **THEN** it has two entries for `ci`, each `{attempts: 2, resolved: true}`, in that order

#### Scenario: A halt resolved by a later task start

- **WHEN** a ledger holds a `halt` row (cause `stalled`, task 2.1) followed by a `task-start` row
- **THEN** the halt is reported with `cause: stalled` and `resolved: true`, and with no following `task-start` row `resolved: false`

#### Scenario: Defects, defences and restarts

- **WHEN** a task has a `test-defect` row of kind `setup` citing `tests/a.py`, a `test-defence` row citing `specs/x`, and two `restart` rows
- **THEN** its entry lists the defect with `cites: ["tests/a.py"]`, the defence with `cites: ["specs/x"]`, and `restarts: 2`

#### Scenario: Reviews carry how they ran

- **WHEN** a ledger holds a `review` row with `exit` 1 and `via: inline` and a later one with `exit` 0 and `via: subagent`
- **THEN** `reviews` lists them in that order with verdicts `findings` and `clean` and those `via` values, and a review row without `via` reports `via: null`

#### Scenario: The plan loop

- **WHEN** a ledger holds `plan-round` rows with outcomes `open`, `open`, `stalled`, `resume`, `open`, a `plan-returned` row (`by: human`, `cause: scope`) and a `plan-review` row with verdict `findings` from `lens:gatedloop.implementability`
- **THEN** `plan` reports `loops: 2`, `rounds: 3`, `stalls: 1`, `resumes: 1`, `returns: [{by: human, class: scope}]` and `checker_returns: {lens:gatedloop.implementability: 1}`

#### Scenario: Free text is bounded and words are not copied

- **WHEN** a `halt` row's `detail` is 300 characters long and a `plan-returned` row has `words` and a `ref`
- **THEN** the digest's halt `detail` is its first 200 characters followed by `…`, and the words and ref appear nowhere in the output

#### Scenario: A change with only the loop's gate rows

- **WHEN** every gate row of a ledger is green
- **THEN** each task has empty lists and `restarts: 0`, `plan.loops` is 0, `reviews` is empty, and the command exits 0

#### Scenario: A malformed or old row is tolerated

- **WHEN** the ledger holds an unparseable line, a `review` row with no `via`, and a gate row with no `task`
- **THEN** the command exits 0, `data_quality.skipped_lines` and `data_quality.gate_rows_without_task` are 1 each, and the review reports `via: null`

#### Scenario: A gate that was not run is not a red run

- **WHEN** a task's ledger holds a `ci` row with `outcome: precondition-failed` and `exit` 75, then a `ci` row with exit 0
- **THEN** the task has no `red_green` entry for `ci` and `data_quality.precondition_refusals` is 1

#### Scenario: The human report

- **WHEN** `gates stats --digest --change <name>` runs, without `--json`, on a ledger with a `unit` streak (exit 1, 0) for task 1.1, a resolved `halt` (cause `stalled`) at task 2.1, a `review` row (`exit` 0, `via: subagent`), a `plan-round` `open` row and one unparseable line
- **THEN** the output holds the header `=== <name> (digest) ===`, a `task 1.1` line followed by an indented `red-green: unit x2 resolved` line, a `task 2.1` line followed by an indented `halt: stalled resolved - <detail>` line, `reviews: 1 (clean 1, findings 0; subagent 1, inline 0)`, `plan: loops 1, rounds 1, stalls 0, resumes 0, send-backs 0`, and `skipped lines 1, gate rows without a task 0, precondition refusals 0`

#### Scenario: Read-only

- **WHEN** `gates stats --digest` runs on a change
- **THEN** the ledger file is byte-identical afterwards and no other file under `.gatedloop/` is created

### Requirement: The digest has one stable JSON document

Under `--json` the digest SHALL print exactly one JSON document with sorted keys and nothing else on stdout: `change`, `data_quality` (exactly `gate_rows_without_task`, `precondition_refusals` and `skipped_lines`), `plan`, `reviews`, `schema` (the integer 1) and `tasks`, where `tasks` maps each task id found on a gate row that the red-streak rule counts, or on a halt, defect, defence, restart or `task-start` row, to an object with exactly `defects`, `defences`, `halts`, `red_green` and `restarts`. A halt, defect, defence or restart row with no task reports under the key `(none)`; a gate row with no task is counted in `data_quality.gate_rows_without_task`. The shape SHALL be documented in SETUP.md.

#### Scenario: The document's keys

- **WHEN** `gates stats --digest --json --change <name>` runs
- **THEN** stdout parses as one JSON object whose keys are exactly `change`, `data_quality`, `plan`, `reviews`, `schema` and `tasks`, each task's keys are exactly the five named, and the keys are in sorted order at every level

#### Scenario: A row without a task

- **WHEN** a `halt` row has no task
- **THEN** it appears under `tasks["(none)"].halts`

### Requirement: The digest is a view of its own and changes no other output

`--digest` SHALL be refused with exit 1, reading nothing, when combined with `--all`, `--epic`, `--outcomes`, `--plans` or `--cost`, and SHALL ignore `--idle-gap`. Without it, `gates stats` in every form SHALL print what it printed before, and the default `gates stats --json` SHALL keep its top-level keys.

#### Scenario: Conflicting views are refused

- **WHEN** `gates stats --digest --plans` runs
- **THEN** it exits 1 saying the two views cannot be combined

#### Scenario: Existing views are unchanged

- **WHEN** a ledger with halt, defect, review and plan rows is read by `gates stats --json`, `--outcomes --json` and `--plans --json`
- **THEN** each prints the same output as it did before the `--digest` flag existed
