## ADDED Requirements

### Requirement: A task may declare that it preserves behaviour

A task line in `tasks.md` MAY end with `[oracle: <gate> preserve]`, where `<gate>` obeys the same rules as any oracle gate. `gates validate` SHALL fail, naming the change, the task and the tag, when `preserve` is combined with `characterization`, with a `rewrites:` clause or with `none`. It SHALL warn, without failing, when a preserve task's text names a test path.

#### Scenario: A refactor task

- **WHEN** task 2.1 ends with `[oracle: unit preserve]` and `unit` is declared
- **THEN** `gates validate` passes, and 2.1's oracle is `unit`, preserving every test

#### Scenario: The accepted forms, as validate prints them

- **WHEN** a task's oracle tag is malformed
- **THEN** `gates validate`'s message lists `[oracle: <gate> preserve]` among the accepted forms, and says that a preserve tag takes no `rewrites:` clause

#### Scenario: Preserve with characterization

- **WHEN** a task ends with `[oracle: unit characterization preserve]`
- **THEN** `gates validate` fails, naming the change, the task and the tag

#### Scenario: Preserve with a rewrite

- **WHEN** a task ends with `[oracle: unit preserve rewrites: tests/a.test.ts]`
- **THEN** `gates validate` fails, saying a task that preserves every test rewrites none

#### Scenario: Preserve on none

- **WHEN** a task ends with `[oracle: none preserve]`
- **THEN** `gates validate` fails, naming the tag as malformed

#### Scenario: A preserve task that names a test file

- **WHEN** task 2.1 is tagged `[oracle: unit preserve]` and its text names `tests/test_parser.py`
- **THEN** `gates validate` passes with a warning naming the change, 2.1 and the path

### Requirement: The approval covers the preserve modifier

The approval sha and the tag-drift check SHALL cover the `preserve` modifier. A tag without it SHALL hash as it did before the modifier existed.

#### Scenario: Upgrading with no preserve tag

- **WHEN** an approved plan carries tags and none of them says `preserve`
- **THEN** its approval sha is the same under this version as under the one before it

#### Scenario: A preserve tag added on the target after approval

- **WHEN** an approved plan's tag for 2.1 is edited on the target to `[oracle: unit preserve]`
- **THEN** `check-implement` refuses until the change is re-attested

#### Scenario: A preserve tag added on the change branch

- **WHEN** the target's `tasks.md` tags 2.1 `[oracle: unit]` and the change branch tags it `[oracle: unit preserve]`
- **THEN** the handoff and the commit are refused, naming 2.1 and both tags

### Requirement: The test author places nothing for a preserve task

`gates tests brief` SHALL tell the author that a preserve task needs no tests: only its `NO-TESTS` reason, with the gate the task must stay green on. `gates tests handoff` SHALL refuse tests or `CHARACTERIZATION` for a preserve task and SHALL accept its `NO-TESTS`, naming the task, the tag and what the plan requires. `gates tests place` for a preserve task SHALL place nothing, and SHALL say that no test path may change and that a green run of the gate on the task's tree is required.

#### Scenario: A brief for a preserve task

- **WHEN** the plan tags 2.1 `[oracle: unit preserve]`
- **THEN** the brief lists 2.1 as preserve on `unit`, needing only a `NO-TESTS` reason

#### Scenario: Tests held for a preserve task

- **WHEN** task 2.1 is tagged `[oracle: unit preserve]` and the holding area has tests for it
- **THEN** the handoff is refused, naming 2.1, and nothing is recorded

#### Scenario: A preserve task's reason

- **WHEN** task 2.1 is tagged `[oracle: unit preserve]` and its holding area holds only `NO-TESTS`
- **THEN** the handoff is recorded

#### Scenario: Placing a preserve task

- **WHEN** `gates tests place 2.1` runs for a preserve task
- **THEN** nothing is placed, no red run is required, and the output names the gate and the test-path rule

### Requirement: What counts as a test path

A path SHALL count as a test path when the brief's heuristic classes it as a test, when the change's ledger records it as handed off or placed, or when it matches the manifest's `acceptance.match`, which the lock SHALL read only where a preserve task's test-path condition is judged. A path under gatedloop's state directory or under `openspec/` SHALL never count.

#### Scenario: A path the change handed off

- **WHEN** a handoff row of the change names `src/checks/ParserCheck.java`
- **THEN** it counts as a test path, whatever its name

#### Scenario: gatedloop's own state

- **WHEN** a path lies under `.gatedloop/`
- **THEN** it does not count as a test path

#### Scenario: A plan artifact

- **WHEN** a path lies under `openspec/specs/`
- **THEN** it does not count as a test path

#### Scenario: A malformed acceptance block with no preserve task

- **WHEN** `.gates.yaml` has an `acceptance` block whose `match` the lock could not parse, and the change has no preserve task
- **THEN** `gates tests check`, staged and under `--ref`, behaves exactly as on 0.13.0, because the block is not read

#### Scenario: A malformed acceptance block on a preserve plan

- **WHEN** `.gates.yaml`'s `acceptance` block is malformed and preserve task 2.1 is in flight
- **THEN** `gates tests check` fails, naming 2.1 and repeating the message `gates validate` gives for that block, while a commit for a task that is not tagged `preserve`, in the same plan, is not affected

### Requirement: A preserve task changes no test path

While a preserve task is in flight, `gates tests check` SHALL fail for each test path the task changed, naming the path, the task and whether it was modified, deleted or added. The task's changes SHALL be those of the commits after the last commit that ticks another task, each against its first parent, and of the staged tree against `HEAD`, leaving out the own paths of a sync of the target (design D4). A rename SHALL be refused as a deletion and an addition.

#### Scenario: An existing test edited during a refactor

- **WHEN** task 2.1 is tagged `[oracle: unit preserve]` and `tests/test_parser.py` differs between the last commit that ticks another task and the staged tree, by 2.1's own staged edit or an earlier commit of 2.1
- **THEN** the commit is denied, naming the path, 2.1 and that a preserve task changes no test

#### Scenario: A test deleted during a refactor

- **WHEN** a preserve task's staged tree deletes a test path
- **THEN** the commit is denied, naming the path as deleted

#### Scenario: A test added during a refactor

- **WHEN** a preserve task's staged tree adds `tests/test_new.py`
- **THEN** the commit is denied, naming the path as added and saying that a characterization test belongs in an earlier characterization task

#### Scenario: A source-only refactor

- **WHEN** a preserve task's staged tree changes only paths that are not test paths, with its green run recorded
- **THEN** both conditions hold for the task

#### Scenario: Checking a preserve task that never started

- **WHEN** `gates tests check --task 2.1` runs for preserve task 2.1 and no `task-start` row exists for 2.1
- **THEN** the check fails, saying that `gates task start 2.1` was never recorded

#### Scenario: A sync merge during a refactor

- **WHEN** a merge of the target, committed after preserve task 2.1's `task-start`, changes `tests/test_api.py`, and 2.1 itself changes no test path
- **THEN** the merge commit is not denied, and the preserve conditions hold for 2.1 at its own commit

#### Scenario: A conflict resolved in a test during a refactor

- **WHEN** that merge resolves a conflict in `tests/test_api.py` to content that matches neither parent
- **THEN** the commit that ticks 2.1 is denied, naming the path, 2.1 and the merge commit

#### Scenario: A test both sides changed, merged by git

- **WHEN** an earlier task changed `tests/test_api.py`, the target changed other lines of it, and a sync merge during preserve task 2.1 takes git's automatic merge of the two
- **THEN** the path is not charged to 2.1

#### Scenario: A side branch merged during a refactor

- **WHEN** a merge, committed during preserve task 2.1, brings a branch that is not in the merge target and that changes `tests/test_api.py`
- **THEN** the commit that ticks 2.1 is denied, naming the path, 2.1 and the merge commit

#### Scenario: A tree that cannot be read

- **WHEN** git cannot list a tree the check must read for preserve task 2.1
- **THEN** the check fails, naming 2.1 and the commit

#### Scenario: A walk that cannot run during a refactor

- **WHEN** preserve task 2.1 is in flight and the branch's walk cannot run, because no merge target resolves or a shallow clone lacks the merge-base
- **THEN** the commit is denied, naming 2.1 and `HEAD`, and a commit for a task that is not tagged `preserve` is not affected

#### Scenario: A refactor as the change's first task

- **WHEN** preserve task 1.1 is the change's first task and the lane has no commit past the merge-base
- **THEN** the walk counts as run, 1.1 is judged on its staged changes alone, and its commit is allowed once its green run is recorded

#### Scenario: An acceptance file

- **WHEN** `acceptance.match` is `features/**/*.feature` and a preserve task's staged tree changes `features/login.feature`
- **THEN** the commit is denied, naming the path

#### Scenario: A braced acceptance glob

- **WHEN** `acceptance.match` is `{features,acceptance}/**/*.feature` and a preserve task's staged tree changes `acceptance/login.feature`
- **THEN** the commit is denied, naming the path

### Requirement: A preserve task's gate is green on its own tree

For a preserve task in flight, `gates tests check` SHALL fail unless a run of the task's declared gate for that task, recorded after its latest `task-start`, exited 0 on a tree equal to the staged tree with the ledger left out. A precondition failure SHALL NOT count as a run. No red run SHALL be required.

#### Scenario: Green on the staged tree

- **WHEN** task 2.1 is tagged `[oracle: unit preserve]` and `gates run unit --task 2.1` passed on the staged tree after 2.1's `task-start`
- **THEN** the green-run condition holds for 2.1

#### Scenario: Green before the last edit

- **WHEN** the only passing `unit` run for 2.1 was recorded on a tree that differs from the staged tree by a source edit
- **THEN** the commit is denied, naming `gates run unit --task 2.1` with the task's changes staged

#### Scenario: A green run on another gate

- **WHEN** task 2.1 is tagged `[oracle: integration preserve]` and only a passing `unit` run is recorded
- **THEN** the commit is denied, naming `gates run integration --task 2.1`

### Requirement: The preserve conditions hold at any commit

`gates tests check --ref <commit>` SHALL judge, from commits only, each preserve task checked at that commit at the commit C that ticks it. The test-path condition SHALL judge the task's commits up to C as staged mode does, with test paths from C's ledger. The green-run condition SHALL accept a passing run of the task's gate for that task, recorded after its latest `task-start` and carried by C's ledger, without comparing trees.

#### Scenario: A test edited past the commit hooks

- **WHEN** the commit that ticks preserve task 2.1 changed a test path from the last earlier commit that ticks another task
- **THEN** `gates tests check --ref <head>` fails, naming the path, 2.1 and that commit

#### Scenario: A sync merge before the ticking commit

- **WHEN** a sync merge between the last earlier ticking commit and C brings a target edit to `tests/test_api.py`, and preserve task 2.1 changes no test path
- **THEN** `gates tests check --ref <head>` holds for 2.1

#### Scenario: A walk that cannot run

- **WHEN** preserve task 2.1 is checked at the ref and the branch's walk cannot run, as in a shallow clone that lacks the merge-base
- **THEN** `gates tests check --ref <head>` fails, naming 2.1 and the ref, instead of skipping 2.1, and with no preserve task checked at the ref it judges no preserve condition


#### Scenario: A preserve task checked before the branch

- **WHEN** preserve task 2.1 is already checked at the walk's seed
- **THEN** `gates tests check --ref <head>` judges no preserve condition for 2.1

#### Scenario: A clean refactor at the head

- **WHEN** every preserve task's ticking commit changed no test path and carries a passing row of the task's gate after its `task-start`
- **THEN** the check passes for those tasks

#### Scenario: A later task changes the same test

- **WHEN** preserve task 2.1's ticking commit changed no test path, and the later task 3.1 placed new content at a test path 2.1 kept
- **THEN** `gates tests check --ref <head>` holds for 2.1, because each preserve task is judged at its own ticking commit

#### Scenario: A green run at the forge

- **WHEN** a fresh clone holds only the branch's commits, and C carries a passing `unit` row for preserve task 2.1 after 2.1's `task-start`
- **THEN** the green-run condition holds for 2.1 under `--ref`, although no recorded tree can be read there

#### Scenario: No green run at the ticking commit

- **WHEN** C carries no passing `unit` row for preserve task 2.1 after 2.1's `task-start`
- **THEN** `gates tests check --ref <head>` fails, naming `unit`, 2.1 and C

#### Scenario: A change with no preserve task

- **WHEN** a change's `tasks.md` has no preserve task at the commit
- **THEN** `gates tests check --ref <commit>` writes the same bytes to stdout and stderr, and exits with the same code, as 0.13.0 does on the same commit, so step 1 of `gates merge` is unchanged for that change

#### Scenario: A preserve task not yet ticked

- **WHEN** preserve task 2.2 is not checked at the commit
- **THEN** the `--ref` check applies no preserve condition to 2.2

### Requirement: Every reader of the lock at a commit applies the preserve conditions

Every reader that evaluates the lock at a commit (step 1 of `gates merge`, the push check and the `gatedloop/tests` status) SHALL apply the same preserve conditions as `gates tests check --ref <commit>`.

#### Scenario: Every reader of the lock at a commit

- **WHEN** the commit C that ticks preserve task 2.1 changed `features/login.feature`, and `.gates.yaml`'s `acceptance.match` is `features/**/*.feature`
- **THEN** `gates tests check --ref <head>`, step 1 of `gates merge`, the push check and the `gatedloop/tests` status each refuse, naming the path, 2.1 and C

### Requirement: Each oracle-tag adoption item carries only its own clause

From 0.14.0, the `preserve-oracle` adoption item SHALL be listed for a project that declares `loop.task-oracle`, and its confirm detail SHALL carry only the preserve clause of the oracle-tag line. The `test-rewrites` item's detail SHALL carry no preserve clause, so that confirming one item never opts the adopter into the other's rule text.

#### Scenario: A tagging project upgrades to 0.14.0

- **WHEN** a project declaring `loop.task-oracle` upgrades from 0.13.0 to 0.14.0
- **THEN** `gates adoption` lists `preserve-oracle` as decision-only, and a project that never tags, or one still before 0.14.0, does not see it

#### Scenario: Confirming the preserve item

- **WHEN** the adopter reads `preserve-oracle`'s confirm detail
- **THEN** it names the preserve clause as the template words it and no `rewrites:` text, says that `preserve` is a second-word modifier like `characterization` for tooling that classes tags as red-first or relaxed, and says not to tag `preserve` until every session has restarted on 0.14.0

#### Scenario: Confirming the rewrites item

- **WHEN** the adopter reads `test-rewrites`' confirm detail on 0.14.0
- **THEN** it names the `rewrites: <path>` clause and does not contain `preserve`
