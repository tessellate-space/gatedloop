## ADDED Requirements

### Requirement: The lock gives one verdict on one commit wherever it runs

For a committed lane state with a clean tree, `gates tests check` in the lane,
`gates tests check --ref <head>` in the lane, and `gates tests check --ref <head>
--change <c>` in a clone of full history detached at the head with no `origin/HEAD` and
no local `main` SHALL give the same exit code, and on a refusal the same first problem;
or the clone SHALL refuse naming why it cannot judge.

#### Scenario: A halt at a completed task, checked at the forge

- **WHEN** a completed task's placement is followed by a committed `halt` row for it,
  and the head is checked in a detached clone with no `origin/HEAD` and no local `main`
- **THEN** the check passes, as it does in the lane, and does not report the task's
  placed test as having no placement in force

#### Scenario: A reopened task's first red run, checked at the forge

- **WHEN** a completed task took a `test-defect`, was re-handed off and placed again with
  no new red run, and the head is checked in that detached clone
- **THEN** the check passes, as it does in the lane, accepting the red run recorded after
  the task's first placement

#### Scenario: A locked test edited past the hooks, everywhere

- **WHEN** a commit changed a placed test's content with no defect voiding the placement
- **THEN** all three readers refuse with the same first problem, naming the path

### Requirement: --task keeps the red-run condition for every task

`gates tests check --task <N.M>` SHALL apply the red-after-placement condition to every
task in force, as `--ref` does. `--task` SHALL scope only the placed-path, tag-drift and
in-flight checks to the named task.

#### Scenario: --task checks every task's red run

- **WHEN** task 1.1 is placed with no red run after placement, task 1.2 is in flight, and
  `gates tests check --task 1.2` runs
- **THEN** it refuses, naming task 1.1's missing red run

### Requirement: The completion walk refuses when it cannot run

When the lock needs to know whether a task was completed at a row (a `halt` or
`test-defect` row names a task) and no merge target resolves, or the head and the target
share no merge-base, the lock SHALL refuse, naming the cause and that the full history
or `origin/HEAD` is needed. It SHALL NOT read every task as uncompleted. When no such
row exists, the check SHALL be unchanged.

#### Scenario: A shallow checkout with a halt at a completed task

- **WHEN** `gates tests check --ref <head>` runs in a depth-1 clone of every branch,
  detached at the head with `origin/HEAD` deleted, whose change ledger holds a `halt`
  row for a completed task
- **THEN** it refuses, naming the missing merge-base and the remedy, and does not report
  a voided placement

#### Scenario: A detached checkout with no merge target

- **WHEN** `gates tests check --ref <head>` runs in a clone detached at the head with no
  `origin/HEAD`, no local `main` or `master` and no `origin/main` or `origin/master`,
  whose change ledger holds a `halt` row for a completed task
- **THEN** it refuses, naming that no merge target resolves and the remedy, and does not
  report a voided placement

#### Scenario: A per-task handoff with no merge target

- **WHEN** the change's ledger holds a `halt` at a completed task, no merge target
  resolves, and `gates tests handoff <change> --task <N.M>` runs for any task, an
  unrelated one, a changed re-handoff or a `--dry-run` included
- **THEN** it refuses with the cause, writes no row and removes no holding file

#### Scenario: A full handoff with no merge target

- **WHEN** the same ledger and repository, and `gates tests handoff <change>` runs with no
  `--task`, a `--dry-run` included
- **THEN** it refuses with the cause and writes no row

#### Scenario: A behaviour-free restore with no merge target

- **WHEN** the same ledger and repository, and `gates tests handoff <change> --task <N.M>`
  runs for a behaviour-free task whose holding directory is empty
- **THEN** it refuses with the cause, writes no `NO-TESTS` file and no row

#### Scenario: gates tests show with no merge target

- **WHEN** the same ledger and repository, and `gates tests show <change>` runs
- **THEN** it exits 1 with the cause, and prints no placement as void or in force

#### Scenario: A shallow checkout with nothing to walk

- **WHEN** the same shallow check runs on a change whose ledger holds no `halt` or
  `test-defect` row naming a task
- **THEN** its verdict is as before

### Requirement: A byte-identical re-handoff keeps a reopened task's placement

When a `test-defect` at a completed task voided its placement, a later per-task
re-handoff holding the same paths with the same content, and no behaviour-free or
characterization declaration, SHALL put that placement back in force, with or without
`--defend`. Its paths SHALL stay pinned, no holding file SHALL be expected, and the red
run after the first placement SHALL remain its record. Any other re-handoff, or one after
a defect recorded in flight, SHALL leave the placement void.

#### Scenario: The author finds the placed test already right

- **WHEN** completed task 2.1 takes a `setup` defect, and the author re-hands it off
  byte-identical with `--defend`
- **THEN** the handoff removes 2.1's holding files and says the placement stays in force,
  and once that removal and the ledger are committed, `gates tests check` and
  `gates tests check --ref HEAD` pass without a new `gates tests place 2.1` or red run

#### Scenario: A changed re-handoff still needs placing

- **WHEN** the re-handoff of the reopened task changes one placed file's content
- **THEN** the placement stays void and the task is placed again, as before

#### Scenario: A defect in flight

- **WHEN** a defect voids the task in flight, and its tests are re-handed off
  byte-identical
- **THEN** the placement stays void and the task is placed again, as before

### Requirement: A handoff that keeps a placement clears its holding files

A real `gates tests handoff --task <N.M>` that keeps a reopened task's placement SHALL
remove that task's holding files and print that the placement stays in force, naming the
paths to stage. A `--dry-run` handoff SHALL remove nothing.

#### Scenario: The dry run leaves the preflight store alone

- **WHEN** `gates tests handoff <change> --dry-run` runs
- **THEN** no holding file is removed

### Requirement: A sync names the route for a placed test both sides changed

During a sync of the merge target, `gates tests check` SHALL keep refusing a placed path
whose staged content differs from its placed content. When the incoming commit changed
that path since the merge-base, the refusal SHALL say the target changed the task's
placed test and name the route: commit uncommitted ledger rows, `git merge --abort`, record a `setup`
defect citing the path, re-hand off the task against the target's content, place it
again, and sync again.

#### Scenario: Both sides changed a placed test

- **WHEN** completed task 1.2's placed test was also changed on the target, the lane runs
  `git merge --no-commit` of the target, and git's automatic merge of the test is staged
- **THEN** `gates tests check` refuses, naming the path, task 1.2, that the target changed
  it, and the abort-defect-re-handoff-place-sync route, not the "never edits an authored
  test" text

### Requirement: A sync after a fresh restart carries only the merge

In the same merge state, when the current task's latest `restart` row follows its voided
placement, a sync that stages only the merge's result SHALL pass. When staged paths that
are not the sync's own are that task's placed paths at its last placed content, the
in-flight refusal SHALL name them as the restarted attempt's leftovers and say to unstage
them.

#### Scenario: A sync after a fresh restart, only the merge staged

- **WHEN** task 1.2 halted in flight and was restarted, its holding file is unchanged in
  the index, and the lane stages only the merge's result of a sync
- **THEN** `gates tests check` passes, and the merge commit is allowed once its commit gate
  is green

#### Scenario: A sync after a fresh restart with the leftovers staged

- **WHEN** the same lane also stages the restarted attempt's placed test
- **THEN** `gates tests check` refuses, naming that path as the restarted attempt's
  leftover and `git restore --staged` for it
