# Spec Delta

## ADDED Requirements

### Requirement: A commit that stales the head's completion evidence is reported at the commit

On a branch naming an active change, when the commit check allows a commit whose staged tree differs from the head's once both are ledger-normalized, and the head's tree carries completion evidence (a green `verify` row or a `live-check` marker, pass or skip), the check SHALL report the evidence the commit stales, the gates to re-run and the ordering rule. Under `loop.stale-markers: allow` or with the key absent, the commit SHALL be allowed.

#### Scenario: A tasks.md record after the final gates, under the default

- **WHEN** the manifest does not declare `loop.stale-markers`, `gates run verify` and `gates run live-check` passed on the head of a change branch, and a commit staging only that change's `tasks.md` is checked
- **THEN** `gates discipline check-commit` exits 0, and its output names `verify` and `live-check` as stale, names `gates run verify` and `gates run live-check` as the re-runs, says that task outputs are recorded before the final gates and that a commit staging only ledger rows is safe, and names `loop.stale-markers: refuse`

#### Scenario: The head's full ci marker is named with the evidence it stales

- **WHEN** an unscoped `ci` marker and a `live-check` marker both match the head's tree, and a commit staging a source change is checked
- **THEN** the report names `ci` among the stale evidence and an unscoped `gates run ci` among the re-runs

#### Scenario: A ci marker alone is not completion evidence

- **WHEN** only a `ci` marker matches the head's tree, with no green `verify` row and no `live-check` marker for it, and the next task's commit is checked
- **THEN** the check's output says nothing about stale evidence

#### Scenario: A ledger-only commit is safe

- **WHEN** the head carries a `live-check` marker and the staged diff holds only `.gatedloop/runs/**` paths
- **THEN** the check allows the commit and reports nothing about stale evidence

#### Scenario: Off a change branch nothing is reported

- **WHEN** the same staged change is checked on the merge target, on a `plan/*` branch, or on a detached HEAD (as during `gates merge`), with completion evidence on the head's tree
- **THEN** the check's verdict and output are what they were before this requirement

#### Scenario: A commit the check denies is denied as before

- **WHEN** the head carries completion evidence and a staged source change has no `ci` marker
- **THEN** the check denies the commit with its existing `ci` refusal

### Requirement: Under refuse, a commit that stales completion evidence needs an acknowledgement

Under `loop.stale-markers: refuse`, a commit the previous requirement reports SHALL be denied, by both commit hooks, unless the change's working ledger holds a `stale-ack` row whose `sha` is the head commit and whose `tree` is the staged tree, ledger-normalized. The denial SHALL name the stale evidence, the re-runs, the ordering rule and `gates ledger ack-stale --reason "<why>"`. An acknowledged commit SHALL be allowed with the report printed.

#### Scenario: Refused without an acknowledgement

- **WHEN** `loop.stale-markers: refuse` is declared, the head carries a green `verify` row, and a commit staging `tasks.md` is checked
- **THEN** `gates discipline check-commit` exits 1 naming `verify`, `gates run verify`, the ordering rule and `gates ledger ack-stale`

#### Scenario: Both hooks deny it

- **WHEN** the same commit is attempted through the Bash `PreToolUse` commit hook, and through `git commit` with the git-layer pre-commit hook installed in an agent session
- **THEN** each hook denies it and shows the check's message

#### Scenario: Allowed once acknowledged

- **WHEN** `gates ledger ack-stale --reason "fix after a red live-check"` was run with that tree staged, and the commit is checked
- **THEN** the check exits 0 and its output names the stale evidence, the re-runs and the reason `fix after a red live-check`

#### Scenario: A repeated acknowledgement

- **WHEN** `gates ledger ack-stale` ran twice for the same head and staged tree, first with `--reason "fix after a red live-check"` and then with `--reason "corrected reason"`, and the commit is checked
- **THEN** both `stale-ack` rows are in the ledger, the check exits 0, and its output names `corrected reason` and not `fix after a red live-check`

#### Scenario: An acknowledgement covers only the tree it named

- **WHEN** a further non-ledger path is staged after the acknowledgement
- **THEN** the check denies the commit

#### Scenario: An acknowledgement covers only the head it named

- **WHEN** an acknowledgement was recorded at an earlier head, and the head has since moved to a commit whose tree carries completion evidence
- **THEN** a commit staging the acknowledged tree is denied

### Requirement: An acknowledgement is recorded by the shim with its reason

`gates ledger ack-stale --reason "<why>"` SHALL, on a branch naming an active change whose head carries completion evidence and whose staged tree differs from the head's once normalized, append a `stale-ack` row (`sha` the head commit, `tree` the normalized staged tree, `detail` the reason), stage the change's ledger file and print the stale evidence and re-runs. Otherwise it SHALL exit 1 naming why and write no row. `gates stats` SHALL NOT count the row as a gate run.

#### Scenario: Recorded and staged

- **WHEN** the head carries a `live-check` marker and `tasks.md` is staged, and `gates ledger ack-stale --reason "record walkthrough notes"` runs
- **THEN** it exits 0, the change's ledger holds one `stale-ack` row with the head's sha, the normalized staged tree and `record walkthrough notes` as its `detail`, and the ledger file is staged

#### Scenario: Nothing to acknowledge

- **WHEN** it runs off a change branch, or with a staged diff of only ledger rows, or with no completion evidence on the head's tree
- **THEN** it exits 1 naming which, and the ledger is unchanged

#### Scenario: A reason is required

- **WHEN** it runs with an empty or blank `--reason`
- **THEN** it exits 1 and writes no row

#### Scenario: Not a gate run

- **WHEN** a change's ledger holds a `stale-ack` row
- **THEN** `gates stats` counts no gate run for it

### Requirement: The manifest declares how a stale-making commit is treated

`gates validate` SHALL accept `loop.stale-markers` with the values `allow` and `refuse`, SHALL treat an absent key as `allow`, and SHALL reject any other value naming both accepted values.

#### Scenario: An unknown value

- **WHEN** the manifest declares `loop.stale-markers: warn`
- **THEN** `gates validate` exits 1 naming `allow` and `refuse`

### Requirement: The loop's prompts acknowledge a stale-making commit only for a fix after a red change-level gate

Under `loop.stale-markers: refuse`, the autonomous implementer SHALL run `gates ledger ack-stale` only when the refused commit is its fix for a `gates run verify` or `gates run live-check` that it ran itself, in the same run, on the current head, and that exited non-zero, with a reason naming that gate. For any other refused commit it SHALL NOT acknowledge, and SHALL discard the staged change and HALT with cause `other`. The interactive skill SHALL ask the user before acknowledging any refused commit other than such a fix. Both SHALL re-run every gate the report names after an acknowledged commit, before READY.

#### Scenario: The implementer's fix after its own red live-check

- **WHEN** the implementer's `gates run live-check` exits non-zero on a head carrying a green `verify`, and the commit check refuses its fix under `refuse`
- **THEN** it runs `gates ledger ack-stale` with a reason naming `live-check`, commits the fix, and re-runs `gates run verify` and `gates run live-check` before READY

#### Scenario: The implementer's record commit after the final gates

- **WHEN** the commit check refuses the implementer's commit of task outputs in `tasks.md` after the final gates, under `refuse`
- **THEN** it does not run `gates ledger ack-stale`, discards the staged change, and records a halt with cause `other` naming `stale-markers`

#### Scenario: The interactive skill asks first

- **WHEN** the commit check refuses a commit under `refuse` that is not a fix after a red `verify` or `live-check`, during the interactive skill
- **THEN** the skill asks the user before running `gates ledger ack-stale`
