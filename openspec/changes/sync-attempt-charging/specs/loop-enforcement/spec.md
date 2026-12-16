## ADDED Requirements

### Requirement: A known red on a pure sync is recorded before the sync commits on it

`gates sync accept-red` SHALL append one `sync-red` row (the staged tree, the incoming
commit, the ids, the `--until` task and the reason; no task) only when a pure sync is
open, the latest run of the commit gate on exactly the staged tree is red and names that
sync, each id appears in that run's captured output, and the `--until` task is unchecked.
Otherwise it SHALL refuse with exit 1, name the remedy and write no row.

#### Scenario: A known red is recorded

- **WHEN** a pure sync is staged, `gates run unit` on it is red with output naming
  `test_eval_cases_copied`, task 2.3 is unchecked, and `loop.sync-red` is `agent`
- **THEN** `gates sync accept-red --until 2.3 --id test_eval_cases_copied --reason "2.3
  copies the cases"` exits 0 and appends a `sync-red` row with that tree, the incoming
  commit, the id, `2.3` and the reason

#### Scenario: An id the run did not print

- **WHEN** a given id does not appear in the red run's captured output
- **THEN** the verb refuses, names the id, and writes no row

#### Scenario: No red run on this tree

- **WHEN** the latest commit-gate run on the staged tree is green, or none names it, or the
  staged tree changed since the red run
- **THEN** the verb refuses, names the remedy, and writes no row

#### Scenario: The run's output is gone

- **WHEN** the red run was made with `--verbose`, or its captured output was rotated away
- **THEN** the verb refuses, names running the commit gate again, and writes no row

#### Scenario: A wide union run keeps its own output

- **WHEN** the red commit-gate run on the staged sync was a union of six distinct recipes
  and only the first recipe's output names the given id
- **THEN** every log the run's row names still exists, and the verb records the row

#### Scenario: The task is already done

- **WHEN** `--until` names a task checked at `HEAD` or in the staged `tasks.md`, or no
  task of the change
- **THEN** the verb refuses and writes no row

#### Scenario: Not a pure sync

- **WHEN** no qualifying merge is open, or anything outside the sync's own result is in
  the working tree
- **THEN** the verb refuses and writes no row

#### Scenario: Human-only by default

- **WHEN** `loop.sync-red` is absent or `human` and an agent session is active
- **THEN** the verb refuses, naming `loop.sync-red`, and writes no row; with no agent
  session active it records the row

#### Scenario: Clearing the session variable does not get past `human`

- **WHEN** `loop.sync-red` is absent or `human` and an agent's Bash tool call runs
  `CLAUDECODE= gates sync accept-red …` or `env -u CLAUDECODE gates sync accept-red …`
- **THEN** the `PreToolUse` hook denies the call before it runs, naming `loop.sync-red`;
  under `agent` it lets the call through, and a command that only mentions the phrase in
  a quoted argument is not denied

### Requirement: A recorded known-red sync commits on its record, and only that tree

On an active change branch, when no marker allows a commit, the commit check SHALL allow
it with the token `sync-red` when a `sync-red` row names the open pure sync's incoming
commit and the staged tree, and its `until` task is unchecked in the staged `tasks.md`.
Anything else SHALL be denied as before. Both hooks SHALL run the authored-test lock on
it and print its allow line. The usage row recorded during a pure sync SHALL name the
incoming commit as its `sync`.

#### Scenario: The recorded sync commits

- **WHEN** a `sync-red` row records the staged tree and the open sync's incoming commit
- **THEN** `gates discipline check-commit <tree>` exits 0 with the token `sync-red`, and
  `git commit` through either hook succeeds, and the usage row it records names the
  incoming commit as `sync`

#### Scenario: Another tree is refused

- **WHEN** a `sync-red` row exists and one more project file is then staged
- **THEN** the commit is denied as it is today

### Requirement: The audit accepts a known-red record as the sync commit's evidence

The audit SHALL accept a `sync-red` row as the gating evidence of the commit whose tree it
names, classified by the row's session like a green row. A `sync-red` row SHALL never
vouch for an ancestor or count as an unscoped `ci`.

#### Scenario: The audit does not taint the sync commit

- **WHEN** the sync commit was allowed on its `sync-red` row and the `Stop` hook audits
  the branch
- **THEN** the commit is neither tainted nor vouched, and the merge's read-only check
  for a branch no worktree holds does not report it

### Requirement: READY refuses while a recorded known red is open

`gates ledger record-ready` SHALL refuse, exit 1 and write no row, under either
`loop.ci-at` value, while the change's ledger holds a `sync-red` row whose `until` task is
unchecked in `HEAD`'s `tasks.md`, or holds any `sync-red` row and no green unscoped `ci`
row names the head's tree. The refusal SHALL name the ids and the task. `gates merge`
SHALL keep requiring an unscoped `ci` marker on the head and a full `ci` on the merged
tree, so a recorded known red never reaches the target.

#### Scenario: The task is still open

- **WHEN** a `sync-red` row names task 2.3, 2.3 is unchecked at `HEAD`, and a green
  unscoped `ci` names the head's tree
- **THEN** `record-ready` refuses, names 2.3 and the ids, and writes no row

#### Scenario: The full ci is not green

- **WHEN** a `sync-red` row's task is checked at `HEAD` and `loop.ci-at` is `task`, but no
  green unscoped `ci` row names the head's tree
- **THEN** `record-ready` refuses and writes no row

#### Scenario: Resolved

- **WHEN** every `sync-red` row's task is checked at `HEAD` and a green unscoped `ci` row
  names the head's tree
- **THEN** `record-ready` appends its row as before

### Requirement: The manifest declares who may record a known red

`loop.sync-red` SHALL accept `human` or `agent`; absent SHALL read as `human`. Any other
value SHALL fail `gates validate`, naming the key. An adoption item SHALL ask a project to
choose.

#### Scenario: A bad value

- **WHEN** `.gates.yaml` declares `loop.sync-red: always`
- **THEN** `gates validate` exits 1 naming `loop.sync-red` and its allowed values
