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

#### Scenario: Pointing git at another repository does not get past `human`

- **WHEN** the lane's `loop.sync-red` is `human`, and from a repository declaring
  `agent` an agent's Bash tool call runs `GIT_DIR=<lane git dir> GIT_WORK_TREE=<lane>
  gates sync accept-red …`, `env GIT_WORK_TREE=<lane> gates sync accept-red …`, or
  `export GIT_DIR=<lane git dir>; gates sync accept-red …`
- **THEN** the `PreToolUse` hook denies the call before it runs, naming the variable

#### Scenario: Other ways of setting git's variables or changing directory are denied

- **WHEN** `loop.sync-red` is `agent` in the hook's working directory and an agent's
  Bash tool call reaches `gates sync accept-red …` after `export GIT_DIR GIT_WORK_TREE;`,
  `read -r GIT_DIR < f; export GIT_DIR;`, `printf -v GIT_DIR …`, `GIT_DIR+=…`,
  `env -C <dir>`, `env --chdir=<dir>` or `pushd <dir> &&`
- **THEN** the `PreToolUse` hook denies the call before it runs, naming the variable or
  the directory change, and `env -u CLAUDECODE gates sync accept-red …` is still judged
  by `loop.sync-red`

#### Scenario: An `env` option's argument does not hide its directory change

- **WHEN** `loop.sync-red` is `agent` in the hook's working directory and an agent's
  Bash tool call reaches `gates sync accept-red …` through `env -u CLAUDECODE -C <dir>`,
  `env -P /usr/bin -C <dir>`, `env -u CLAUDECODE --chdir=<dir>`, `env --ch=<dir>`,
  `env -iC<dir>` or `env -S '<string>'`
- **THEN** the `PreToolUse` hook denies the call before it runs, naming `env -C` or
  `env -S`, and `env -uCLAUDECODE gates sync accept-red …` and
  `env -u CLAUDECODE -i gates sync accept-red …` are still judged by `loop.sync-red`

#### Scenario: A forged merge head records nothing

- **WHEN** the lane already contains the target's head, that head's SHA is written to
  the lane's `MERGE_HEAD` file, and a commit-gate run on the staged tree is red
- **THEN** `gates sync accept-red` refuses as not a pure sync and writes no row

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
- **THEN** the commit is denied with the same kind of denial as the unrecorded sync
  got before the row was made: a non-zero exit, no `sync-red` token, no known-red allow
  line, and the same closing line naming the gate the commit needs; the lines that name
  the staged tree or files differ, since the tree did

### Requirement: The authored-test lock lets a pure sync commit with the started task's placed tests unstaged

While a pure sync is open, `gates tests check` SHALL NOT refuse a path of the started
task's in-force placement only because it is not staged, when its index entry equals
`HEAD`'s and its working-tree copy equals the placed blob. Every other lock condition,
every other task's placed paths, a placed path staged with other content, a placed path
edited in the working tree, a commit with no pure sync open, and the lock evaluated at a
commit (`--ref`) SHALL be judged exactly as before.

#### Scenario: A recorded known-red sync commits with the placed tests unstaged

- **WHEN** task 1.2 is started, its placed tests are in the working tree unedited and
  unstaged, the target is merged and its result staged, and a `sync-red` row records the
  staged tree and the incoming commit
- **THEN** `gates tests check` exits 0, and `git commit` through the tool hook succeeds
  with the known-red allow line, leaving the placed tests unstaged

#### Scenario: The lock does not depend on the record

- **WHEN** the same pure sync is staged with the placed tests unstaged and no `sync-red`
  row exists
- **THEN** `gates tests check` exits 0: the lock reads the sync, not the commit's
  verdict, so a sync the commit gate allows green passes it the same way

#### Scenario: An edited placed test is still refused

- **WHEN** a placed test of the started task is edited in the working tree and left
  unstaged during the same sync
- **THEN** `gates tests check` exits 1 naming that path, as it does today

#### Scenario: A placed test staged with other content is still refused

- **WHEN** a placed test of the started task is staged with content other than its
  placed blob during the same sync
- **THEN** `gates tests check` exits 1 naming that path, as it does today

#### Scenario: Outside a pure sync the placed tests must be staged

- **WHEN** the started task's placed tests are unstaged and either no merge is open, or
  an untracked project file sits beside the open sync
- **THEN** `gates tests check` exits 1 with "placed test is not staged" for each, as it
  does today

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
