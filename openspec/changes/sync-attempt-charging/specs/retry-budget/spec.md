## MODIFIED Requirements

### Requirement: The attempt cap is enforced

Once a task's failed-attempt count reaches `loop.attempts`, `gates run unit` and `gates
run ci` for the task SHALL refuse without running the gate, exiting 1 with a message
naming the budget, the count and the remaining way forward. A run with no task SHALL
never be budgeted. A run given no `--task` SHALL belong to the latest task started after
the handoff, unless that task is checked in the change's `tasks.md` at `HEAD`, or the run
is on a pure sync of the merge target; then the run SHALL belong to no task, and its
ledger row SHALL record no task. A pure sync is an open merge of one commit the merge
target contains and `HEAD` does not, whose staged tree outside the state directory is
exactly git's merge of `HEAD` and that commit (`git merge-tree --write-tree`), except
that the change's `tasks.md` may instead be the target's with `HEAD`'s ticks; with no
conflicted path of that merge outside the state directory other than that `tasks.md`;
with no index entry outside the state directory marked assume-unchanged or
skip-worktree; and with nothing unstaged and nothing untracked outside the state
directory except the started task's placed tests whose content is the content their
placement recorded, untracked files being judged against the tree's `.gitignore` files
only; with no untracked `.gitignore` outside the state directory that ignores itself,
whatever the case of its name or the bytes of its path; with no non-empty
`info/attributes` file and no `filter.*` key in the repository's or the command's git
configuration, those keys being read record by record whatever their values hold and a
listing that cannot be read making the sync not pure; and judged with git's filesystem
monitor off and its full stat checks on.
A path git cannot decode as UTF-8 SHALL be judged like any other, never end the check.
A run SHALL be a sync's run only if the sync is still pure, on the same incoming
commit, after the gate ran; otherwise its row SHALL record the task the run would have
belonged to without the sync, and no `sync`. Every other `unit` or `ci` row written on a
pure sync SHALL record the incoming commit as its `sync`. A run given `--task` SHALL belong to that task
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

#### Scenario: A sync that deletes branch code stays the task's

- **WHEN** a sync of the target is open with its result staged, and a file an earlier,
  committed task added is removed with `git rm`
- **THEN** a plain `gates run unit` belongs to the started task, is budgeted, and its
  row records no `sync`

#### Scenario: A sync that drops an incoming file stays the task's

- **WHEN** a sync of the target is open and a file the incoming commit adds is removed
  from the index and the working tree
- **THEN** a plain `gates run unit` belongs to the started task and its row records no
  `sync`

#### Scenario: A forged merge head is no sync

- **WHEN** the lane already contains the target's head, and that head's SHA is written to
  the lane's `MERGE_HEAD` file with nothing staged
- **THEN** a plain `gates run unit` belongs to the started task, is budgeted, and its row
  records no `sync`

#### Scenario: A conflict resolved by taking one side stays the task's

- **WHEN** a sync conflicts on a project file and the conflict is resolved by staging one
  side's version of it
- **THEN** a plain `gates run unit` belongs to the started task and its row records no
  `sync`

#### Scenario: A tick conflict resolved by the tick rule stays pure

- **WHEN** a sync's only conflict outside the state directory is the change's `tasks.md`,
  resolved as the target's text with `HEAD`'s ticks
- **THEN** a plain `gates run unit` records no task and the incoming commit as `sync`

#### Scenario: A hidden edit keeps the run the task's

- **WHEN** a pure sync is open and a tracked project file is edited while marked
  assume-unchanged or skip-worktree, or an untracked project file is ignored only through
  the repository's `info/exclude`, or an untracked `.gitignore` ignores itself
- **THEN** a plain `gates run unit` belongs to the started task and its row records no
  `sync`

#### Scenario: A quoted or differently cased self-ignoring `.gitignore` keeps the run the task's

- **WHEN** a pure sync is open and an untracked `café/.gitignore`, `a"b/.gitignore` or
  `sub/.GITIGNORE` containing `*` sits beside an untracked file in its directory
- **THEN** a plain `gates run unit` belongs to the started task and its row records no
  `sync` (`sub/.GITIGNORE` on a case-insensitive filesystem and a case-sensitive one alike)

#### Scenario: Repository-local git state does not hide an edit

- **WHEN** a pure sync is open and a tracked project file is edited while the lane's
  config sets `core.fsmonitor` and the entry is marked fsmonitor-valid, or while
  `core.trustctime` is `false` and the edit keeps the size and restores the mtime, or the
  lane has a non-empty `info/attributes`, or a `filter.*` key in its local config
- **THEN** a plain `gates run unit` belongs to the started task and its row records no
  `sync`; a `filter.*` key only in the user's global config leaves the sync pure

#### Scenario: A filter value spanning lines is read, not fatal

- **WHEN** a pure sync is open and the user's global config holds a `filter.*` value
  containing a blank line
- **THEN** a plain `gates run unit` runs, exits with the gate's status, and its row
  records no task and the incoming commit as its `sync`; the same value in the lane's
  local config makes the row record the started task and no `sync`

#### Scenario: A non-UTF-8 staged path is judged, not fatal

- **WHEN** a pure sync is open and a project file whose path is not valid UTF-8 is staged
- **THEN** a plain `gates run unit` runs, exits with the gate's status, and its row
  records the started task and no `sync`

#### Scenario: A gate's cache under a committed ignore rule leaves the sync pure

- **WHEN** a pure sync brings a `.gitignore` naming `cache/`, and the `unit` gate's run
  writes `cache/.gitignore` containing `*` and a file beside it
- **THEN** that run and the next plain `gates run unit` record no task and the incoming
  commit as `sync`

#### Scenario: A file a tree's ignore rule covers leaves the sync pure

- **WHEN** a pure sync brings a `.gitignore` ignoring `*.log`, and an untracked `x.log`
  exists
- **THEN** a plain `gates run unit` records no task and the incoming commit as `sync`

#### Scenario: A gate that edits the tree charges its own run

- **WHEN** a pure sync is open and the `unit` gate's run writes to a tracked project file
- **THEN** that run's row records the started task and no `sync`, and the task's
  failed-attempt count includes it
