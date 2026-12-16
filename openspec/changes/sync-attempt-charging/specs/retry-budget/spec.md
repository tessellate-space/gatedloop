## MODIFIED Requirements

### Requirement: The attempt cap is enforced

Once a task's failed-attempt count reaches `loop.attempts`, `gates run unit` and `gates
run ci` for the task SHALL refuse without running the gate, exiting 1 with a message
naming the budget, the count and the remaining way forward. A run with no task SHALL
never be budgeted. A run given no `--task` SHALL belong to the latest task started after
the handoff, unless that task is checked in the change's `tasks.md` at `HEAD`, or the run
is on a pure sync of the merge target; then the run SHALL belong to no task, and its
ledger row SHALL record no task. A pure sync is an open merge of one commit the merge
target contains, with nothing unstaged and nothing untracked outside the state
directory except the started task's placed tests whose content is the content their
placement recorded, and every staged path outside the state directory one the sync's own result
accounts for (the target's content, git's automatic merge, or the change's `tasks.md` as
the target's with `HEAD`'s ticks). Every `unit` or `ci` row written on a pure sync SHALL
record the incoming commit as its `sync`. A run given `--task` SHALL belong to that task
whether or not it is checked, and whether or not a sync is open.

#### Scenario: The budget is used

- **WHEN** task 1.2 has had its RED run and then two red `unit` runs, and
  `loop.attempts` is 2
- **THEN** `gates run unit --task 1.2 --attempt 4` refuses with exit 1 without running
  the gate, and names `gates attempt restart 1.2` when a restart remains

#### Scenario: The caller's attempt number buys nothing

- **WHEN** the budget for task 1.2 is used and the caller passes `--attempt 1`
- **THEN** the run is still refused

#### Scenario: A run outside the loop

- **WHEN** `gates run ci` runs with no task given and no task started
- **THEN** no budget applies and the gate runs

#### Scenario: A red ci on a fully ticked change

- **WHEN** every task of the change is checked at `HEAD`, task 2.2 was the last started
  and has used its attempts and its restart, and a red `ci` has been recorded since
- **THEN** a plain `gates run ci` runs the gate, and its ledger row records no task

#### Scenario: An explicit task stays budgeted

- **WHEN** task 2.2 is checked at `HEAD` and its budget is used
- **THEN** `gates run ci --task 2.2` refuses with exit 1 without running the gate

#### Scenario: A tick not yet committed buys nothing

- **WHEN** the task in flight has used its budget and is checked in the working tree's
  `tasks.md` but not at `HEAD`
- **THEN** a plain `gates run ci` is refused as that task's attempt

#### Scenario: A red run on a pure sync is nobody's attempt

- **WHEN** task 1.3 is started, unchecked, has its RED run and one more red `unit` run,
  `loop.attempts` is 2, and the target is merged with `git merge --no-commit` with its
  result staged and nothing else changed
- **THEN** a plain `gates run ci` that is red records no task and the target's incoming
  commit as `sync`, and a following plain `gates run unit` on the same staged sync runs
  the gate instead of refusing

#### Scenario: A sync with the started task's placed tests is still pure

- **WHEN** task 1.2 is started, its held tests are placed (in the working tree, unstaged)
  and red, it has its RED run and one more red `unit` run, `loop.attempts` is 2, and the
  target is merged with `git merge --no-commit` with its result staged and nothing else
  changed
- **THEN** a plain `gates run ci` that is red records no task and the incoming commit as
  `sync`, and a following plain `gates run unit` on the same staged sync runs the gate
  instead of refusing

#### Scenario: An edited placed test or an implementation edit keeps the run the task's

- **WHEN** a sync is open with task 1.2's placed tests in the working tree, and either a
  placed test was edited since placement or a project file the placement did not write
  is changed
- **THEN** a plain `gates run unit` belongs to task 1.2, is budgeted as today, and its row
  records no `sync`

#### Scenario: A sync run leaves the task's count alone

- **WHEN** red plain runs were recorded on a pure sync, the sync was committed, and task
  1.3 then has one more red `unit` run
- **THEN** task 1.3's failed-attempt count is 2, as if the sync runs had not happened

#### Scenario: A sync carrying other work stays the task's

- **WHEN** a sync of the target is open and a project file outside the sync's own result
  is staged, edited unstaged, or untracked
- **THEN** a plain `gates run unit` belongs to the started task, is budgeted as today, and
  its row records no `sync`

#### Scenario: An explicit task during a sync stays budgeted

- **WHEN** a pure sync is open and task 1.3's budget is used
- **THEN** `gates run unit --task 1.3` refuses with exit 1 without running the gate

#### Scenario: A merge of a ref the target does not contain is no sync

- **WHEN** the open merge's one incoming commit is not contained in the merge target
- **THEN** a plain `gates run unit` belongs to the started task and its row records no
  `sync`
