# test-discipline Specification

## Purpose
The tests the loop writes must fail for a real regression, at the lowest layer that can
observe it, and must follow the project's own architecture and test conventions. The
loop names each test's regression before writing it, names an existing test when it
adds none, and a built-in review rule flags the patterns that cannot fail for a real
reason.

## Requirements

### Requirement: gatedloop ships a built-in test-quality rule that review always applies

gatedloop SHALL ship a stack-agnostic `gatedloop.test-quality` rule inside the plugin.
`gates rules` SHALL list it for every diff, together with its source path, whatever
surfaces are hot. The convention review SHALL apply it to every test the diff adds or
changes. Each finding SHALL cite the rule-id and the numbered item it violates. The
rule text SHALL NOT name any project-specific tool, framework or library.

#### Scenario: A diff touches no declared surface

- **WHEN** `gates rules` runs on a diff that makes no surface hot
- **THEN** it still lists `gatedloop.test-quality` and the path of the file that
  defines it

#### Scenario: The rule source resolves from an installed plugin

- **WHEN** `gates rules` runs from the plugin's installed cache location
- **THEN** the path it prints for the built-in rule exists and contains the rule's
  section, resolved relative to the plugin, never to the project

#### Scenario: A test asserts a declared default

- **WHEN** a diff adds a test whose only assertion is that a newly declared field
  holds its declared default
- **THEN** the review reports it as a `gatedloop.test-quality` finding citing the item
  for tests that execute no application behaviour

#### Scenario: The rule names no stack

- **WHEN** the shipped rule file is checked for project-specific tool, framework or
  library names
- **THEN** none appear

### Requirement: The RED step names the regression before writing a test

Before writing a failing test, the loop SHALL establish, in order: which real
regression would make the test fail; whether an existing test one layer down already
covers the behaviour; and whether the code under test is domain logic or I/O. A test
that no named regression would fail SHALL NOT be written.

#### Scenario: The behaviour is already covered one layer down

- **WHEN** an existing test at a lower layer already fails for the regression the task
  guards against
- **THEN** the loop names that test and adds no new one for that behaviour

#### Scenario: Domain logic under test

- **WHEN** the code under test is domain logic, with no database, network, filesystem
  or third-party client in its path
- **THEN** its test calls it directly, with no fakes

#### Scenario: An I/O adapter under test

- **WHEN** the code under test is an adapter to an external system
- **THEN** it gets a contract test against the real system at the integration gate,
  and no unit-level fake of that system

#### Scenario: The test would need a fake of a type the project does not own

- **WHEN** writing the test would require faking a type the project does not own
- **THEN** the loop extracts the domain logic behind an interface the project owns and
  tests that instead, and when the extraction falls outside the current task it halts
  with cause `weak-spec` rather than writing the fake

#### Scenario: The project's rules are read before the questions are answered

- **WHEN** the RED step begins for a task
- **THEN** the loop resolves the project's rules for the paths the task touches from
  the same rules-doc convention review uses, and reads them with the change's design
  before classifying the code or choosing a seam

#### Scenario: The project defines its layers

- **WHEN** the project's rules define what counts as domain and I/O, or where
  interfaces and their fakes live
- **THEN** the classification and any extraction follow those rules, and a project
  rule outranks any built-in test-quality item it contradicts

#### Scenario: No rule or design defines the seam

- **WHEN** an extraction is needed and neither the project's rules nor the change's
  design define where the seam belongs
- **THEN** the loop halts with cause `weak-spec` rather than designing the seam
  itself

#### Scenario: A scaffolding red test is superseded

- **WHEN** a test written only to make the loop go red is superseded by a behaviour
  test that fails for the same regression
- **THEN** the scaffolding test is deleted in the same task

### Requirement: Every task names its oracle

Every implementation task SHALL have an oracle: either a test the task adds, or an
existing test the task names. A task that adds no test SHALL name the covering test in
its commit message. Coverage SHALL NOT be assumed without a named test.

#### Scenario: A task adds no test

- **WHEN** a task's behaviour is already fully covered by an existing test
- **THEN** its commit message names that test, and the task is not required to add one

#### Scenario: A task adds no test and names none

- **WHEN** a task commits behaviour change with no added test and no named covering
  test
- **THEN** the review reports it as a `gatedloop.test-quality` finding

### Requirement: Higher-layer tests carry a reason no lower layer suffices

A test added at the integration or acceptance layer SHALL cover a scenario that crosses
a layer boundary or that no lower-layer test can observe. A verdict that depends on a
model's output SHALL NOT be bound to a blocking gate. An undefined acceptance step
SHALL count as a failure, never as a skip.

#### Scenario: A scenario already covered by a unit test

- **WHEN** the loop derives integration cases from a change's spec scenarios and a
  scenario's rule is already covered by a named lower-layer test with no layer boundary
  involved
- **THEN** no integration case is derived for it, and the covering test is named

#### Scenario: A verdict depends on a model's reply

- **WHEN** a scenario's pass or fail depends on what a model replies
- **THEN** it is routed to the advisory `eval` gate, never to `verify`, `live-check`
  or `ci`

#### Scenario: A step definition is missing

- **WHEN** an acceptance scenario has a step with no definition
- **THEN** the loop treats the scenario as failing and writes the definition, and it
  never counts a skipped scenario as passing

### Requirement: Adopters are told what a blocking gate's runner must refuse

The setup documentation and onboarding SHALL state that a command bound to a blocking
gate must exit non-zero when a test is undefined or skipped for a missing
implementation, and must not retry a failing test until it passes. gatedloop SHALL NOT
claim to enforce this, because only the adopter's runner configuration can.

#### Scenario: Onboarding binds an acceptance gate

- **WHEN** `gates-init` binds `verify` or `live-check`
- **THEN** it tells the adopter that the bound command must fail on undefined steps
  and must not pass on retry

### Requirement: A change's failing tests are authored before implementation, by an agent that does not implement it

Unless the project declares `loop.test-author: inline`, a change SHALL pass through an
authoring phase before its first task. In that phase a test-author agent writes the
failing tests for every task of the change. Its inputs are the task list, the
change's spec scenarios and design, the public interfaces of the code involved, and
the project's test conventions. It SHALL NOT read function bodies of the code under
change or the contents of existing test files, with one exception: the content of an
existing test file that a task's oracle tag declares under `rewrites:`, as the brief
prints it. It SHALL NOT read any other existing test file. It SHALL NOT write anything
outside the change's holding area. The authoring phase SHALL be dispatched by whoever
dispatches the implementation, never by the implementer.

#### Scenario: An approved change under the default

- **WHEN** implementation of an approved change is requested in a project that
  declares no `loop.test-author`, or declares `separate`
- **THEN** the test author writes every task's tests into the holding area, and they
  are handed off, reviewed and committed before the first task starts

#### Scenario: The implementer is started without authored tests

- **WHEN** the implementer starts a change under `separate` and no handoff exists for
  it
- **THEN** it writes no tests and halts with cause `missing-oracle`, naming the
  test-author dispatch as the missing step

#### Scenario: The plan leaves blocking questions

- **WHEN** the author cannot write some task's tests without deciding something the
  specs and design do not decide, and the choice is not low-stakes
- **THEN** nothing is handed off, and every such question for the whole change is
  returned together with cause `weak-spec`

#### Scenario: The author reports what each test guards

- **WHEN** the authoring phase completes
- **THEN** the report names, for each task, every test with the regression that makes
  it fail, or the reason the task changes no behaviour, together with the interface
  decisions the author took

#### Scenario: An orchestrator runs lanes

- **WHEN** implementation runs as a lane dispatched by an orchestrator or another
  session
- **THEN** that dispatcher runs the authoring phase first, as a sibling of the lane,
  so no agent needs to dispatch a subagent

#### Scenario: A bugfix change's reproduction

- **WHEN** a change on the regression-first route is authored
- **THEN** the test author turns the recorded reproduction into that unit's test,
  and the implementer writes only the fix

#### Scenario: A declared rewrite

- **WHEN** task 2.1 is tagged `[oracle: unit rewrites: tests/toolbar.test.ts]`
- **THEN** the author reads that file's content from the brief, hands off its full
  content after 2.1, and reads no other existing test file

#### Scenario: An existing test that must change but is not declared

- **WHEN** the author finds that a task needs an existing test file changed, and no
  task's tag declares it under `rewrites:`
- **THEN** the author does not read it, and returns it as a blocking question naming
  the task and the path, so the plan can declare it

### Requirement: The test author works from the project's own test conventions

The test author SHALL start from `gates tests brief`. The brief SHALL be generated by
the shim from the change, the adopter's manifest and the rules-doc, and SHALL NOT be
written by an agent. It SHALL name:

- the project's rules tagged `Applies to: tests`;
- each task's hot-surface rules;
- the built-in test rule;
- the command the `unit` gate is bound to, printed and never run;
- existing test paths near each task's code;
- the project's shared fixtures and helpers.

Where a project test rule and a built-in item disagree, the project rule SHALL win.
Onboarding SHALL capture the project's test conventions as `Applies to: tests` rules.

#### Scenario: A project with test conventions

- **WHEN** the rules-doc has rules tagged `Applies to: tests`
- **THEN** the brief lists them for every task, whatever the hot surfaces, and the
  author's report shows that it applied them

#### Scenario: A project without test conventions

- **WHEN** no rule is tagged `Applies to: tests`
- **THEN** the brief says so and names the onboarding step that captures them

#### Scenario: Existing tests near the code

- **WHEN** existing test files share a directory or file stem with a task's code
- **THEN** the brief lists up to five of their paths, and the author follows their
  location and naming and uses the shared fixtures, without reading their contents

#### Scenario: The tests target is not an artifact

- **WHEN** `gates conventions sync` runs over a rules-doc with `Applies to: tests`
  rules
- **THEN** it emits none of them into the OpenSpec config, and `gates validate`
  accepts the target

#### Scenario: Onboarding captures test conventions

- **WHEN** `gates-init` runs its conventions capture
- **THEN** it drafts test-convention candidates from the project's existing material
  and confirms each with the adopter before writing it as an `Applies to: tests` rule

### Requirement: The authored set is reviewed before implementation begins

Before the authoring commit, the convention review SHALL review the whole authored
set against `gatedloop.test-quality` and the project's `tests` rules, and SHALL record
its verdict with the `authored` scope. Findings SHALL go back to the author. After two
rounds with findings still open, the loop SHALL halt with cause `oracle-conflict`.

The review SHALL judge oracle coverage across the whole set. A behaviour SHALL be reported as lacking an oracle only when no task of the change holds a test for it. A `NO-TESTS` reason on a task whose work is writing a test that another task of the change holds SHALL NOT be reported as a missing oracle.

#### Scenario: The authored set draws a finding

- **WHEN** the authored-set review reports a test that asserts only a declared default
- **THEN** the author revises it before any implementation begins, and the review
  runs again

#### Scenario: The test is held by the behaviour's task

- **WHEN** an untagged plan has task 1.1 "write the self-test" recorded `NO-TESTS` and task 2.1 "implement the behaviour" holding that test
- **THEN** the review reports no missing oracle for 1.1 or 2.1

#### Scenario: No task holds a test for a behaviour

- **WHEN** a task changes behaviour, records no `NO-TESTS` reason a reviewer accepts, and no task of the change holds a test for that behaviour
- **THEN** the review reports it as a `gatedloop.test-quality` finding

### Requirement: Authored tests are held undiscoverable, placed per task, and locked

Authored tests SHALL be committed in a holding area whose file names no test runner
discovers. `gates tests place <task>` SHALL move a task's tests onto their real paths
at the start of that task. It SHALL refuse when a real path has changed since
authoring other than by an earlier placement. `gates tests check` SHALL fail unless:

- every placed path is staged with exactly its handed-off content;
- every unplaced holding file matches the handoff;
- for a task with tests, a `unit` run recorded after placement failed for a reason
  other than a precondition. For a task reopened after completion, a red run recorded
  after its first placement satisfies this condition.

The commit gates SHALL run that check wherever they check the `ci` marker.

#### Scenario: The authoring commit

- **WHEN** the authored set is committed before the first task
- **THEN** the `ci` gate is unaffected by the held tests, and the commit is allowed

#### Scenario: The implementer edits a placed test

- **WHEN** a commit is attempted whose staged content changes a placed test
- **THEN** the commit is denied, naming the path and directing the implementer to
  record a test defect

#### Scenario: The implementer skips the red run

- **WHEN** a task commit is attempted with no failing `unit` run recorded after that
  task's tests were placed
- **THEN** the commit is denied, because red before green is required

#### Scenario: Two tasks extend one test file

- **WHEN** a later task's authored copy of a test file already placed by an earlier
  task is placed
- **THEN** it replaces the earlier content, and the lock applies to the new content

#### Scenario: A held test is edited by hand

- **WHEN** a holding-area file differs from the latest handoff at commit time
- **THEN** the commit is denied until the change goes through a re-handoff

#### Scenario: The commit bypasses the tool hook

- **WHEN** a commit is created by a path the tool-level hook does not see
- **THEN** the git-layer commit hook applies the same check

### Requirement: A wrong test goes back to its author, and a persistent disagreement halts

The implementer SHALL NOT correct an authored test. It SHALL record `gates tests defect
<task> --kind setup|assertion|green --detail <why>`, and the author SHALL be
re-dispatched for the task. `green` records that the placed tests passed before any
implementation, without claiming they are wrong. A task SHALL take at most two
`assertion` defects, then halt with cause `oracle-conflict`, at most three `setup`
defects, then halt with cause `weak-spec`, and at most one `green` defect, then halt
with cause `oracle-conflict`. A defect without a kind SHALL be refused.

#### Scenario: The implementer finds a defective test

- **WHEN** the implementer judges a placed test wrong
- **THEN** it records a test defect with its kind and reason, the author revises or
  defends that task's tests, and implementation resumes against the new handoff

#### Scenario: Placed tests are already green

- **WHEN** a task's placed tests pass on their first run and the task is not
  declared `characterization`
- **THEN** the implementer records a `green` defect instead of implementing against
  them, and the author either re-declares the task or rewrites its tests

#### Scenario: Fixture mistakes do not spend the behaviour cap

- **WHEN** a task has two `setup` defects and no `assertion` defect
- **THEN** a first `assertion` defect is still accepted

#### Scenario: A green defect spends neither other cap

- **WHEN** a task has one `green` defect and no other defect
- **THEN** a first `setup` and a first `assertion` defect are still accepted

#### Scenario: Tests still green after the author's answer

- **WHEN** a task already has one `green` defect and its re-placed tests pass on their
  first run again, with no declaration
- **THEN** a second `green` defect is refused, and the loop halts with cause
  `oracle-conflict`

#### Scenario: Author and implementer keep disagreeing

- **WHEN** two `assertion` defects have been recorded for a task
- **THEN** a third `assertion` defect is refused, and the loop halts with cause
  `oracle-conflict`, carrying both positions

### Requirement: Only the author may declare a task free of behaviour

A task that changes no behaviour SHALL be marked by the author with its reason. It
then needs no tests and no red run. The implementer SHALL NOT make that declaration.
The authored-set review SHALL judge every such claim.

#### Scenario: A docs-only task

- **WHEN** the author marks a documentation-only task as changing no behaviour
- **THEN** placement does nothing for it, the task commits without a red run, and the
  reason is recorded in the handoff

#### Scenario: A false claim

- **WHEN** a task marked as changing no behaviour plainly changes behaviour
- **THEN** the authored-set review reports it as a `gatedloop.test-quality` finding

### Requirement: Inline authorship is declared, and bound by the same lock

When the project declares `loop.test-author: inline`, the implementer SHALL run the
authoring phase itself, before its first task, into the same holding area, and SHALL
record the handoff as inline. Placement, the red run, the lock and defects SHALL apply
unchanged. An unknown `loop.test-author` value SHALL fail validation.

#### Scenario: The project opts out

- **WHEN** `.gates.yaml` declares `loop.test-author: inline`
- **THEN** no test-author agent is dispatched, the implementer authors every test
  before implementing, and the handoff is recorded as inline

#### Scenario: An unknown authorship value

- **WHEN** `.gates.yaml` declares `loop.test-author` with any value other than
  `separate` or `inline`
- **THEN** `gates validate` fails naming the key and the allowed values

### Requirement: A characterization task's tests must pass before implementation

The author MAY declare a task `characterization`, with a reason, when its tests pin
behaviour the tree already has. For such a task, the commit check SHALL require a
green `unit` run for the task after placement instead of a red one. A red run there
SHALL be a defect. The implementer SHALL NOT make the declaration, and the
authored-set review SHALL judge it.

#### Scenario: A refactor guarded by characterization tests

- **WHEN** task 2.1 is declared `characterization` and its placed tests pass on the
  base tree
- **THEN** the green run satisfies the check, and the task commits under the usual
  lock and `ci`

#### Scenario: A characterization test that fails on the base tree

- **WHEN** a characterization task's run after placement is red
- **THEN** the commit is refused and the implementer records a test defect

#### Scenario: Declared both ways

- **WHEN** a task carries both `CHARACTERIZATION` and `NO-TESTS`
- **THEN** the handoff is refused, naming the task

### Requirement: The lock is verifiable at any commit

`gates tests check --ref <commit>` SHALL evaluate the lock's conditions against that commit's tree and the change's ledger as of that commit, for every task of the change, reading nothing from the working tree or the index. A change with no handoff at that commit SHALL pass and say so. A change whose implementation the merge target already holds as of that commit SHALL pass and say so, as "The lock ends where the change reaches the merge target" requires.

#### Scenario: The conditions at a commit

- **WHEN** the check runs against a commit
- **THEN** it requires each placed path to hold its placed content (or its base content where a defect or halt at an uncompleted task voided the placement), the holding area to match the latest handoff, and every placed task with tests to have the red `unit` run its opening requires

#### Scenario: A locked test edited past the commit hooks

- **WHEN** a commit on the change branch changed a placed test's content and no defect voided that placement
- **THEN** `gates tests check --ref <that commit>` fails, naming the path, the task and the commit

#### Scenario: A clean head

- **WHEN** every placed path at the head matches its placed content and every placed task has its red run recorded
- **THEN** the check passes and lists the tasks it verified

#### Scenario: No authored tests

- **WHEN** the change's ledger at the commit holds no handoff
- **THEN** the check passes and reports that there are no authored tests to verify

#### Scenario: A voided placement

- **WHEN** a defect row voided a task's placement and the path holds its base content at the commit
- **THEN** the check passes for that path

#### Scenario: A halt and a reopen after completion

- **WHEN** the head carries a halt at a completed `NO-TESTS` task and a reopened task whose re-placed tests went green against its committed code
- **THEN** the check passes for both, and the merge's head proof is not stopped by either

### Requirement: A task is completed once its tick is committed

For the lock, a task SHALL be completed at a ledger row when the commit that checked
the task in `tasks.md` precedes the first commit carrying that row. A row not yet
committed SHALL be judged against the checked state at `HEAD`. A tick staged in the
same commit as the row SHALL NOT make the task completed at that row.
The commits SHALL be read along the change branch's own first-parent line, starting at
the first parent of the branch's first commit after its merge-base with the target, so a
target's copy of the ledger is never compared with the branch's. A ledger that shrinks
along that line SHALL be refused, naming the commit.

#### Scenario: A halt committed after the task's commit

- **WHEN** task 0.3's `[x]` was committed and a later commit carries a halt row for 0.3
- **THEN** task 0.3 is completed at that halt

#### Scenario: A tick staged with the halt

- **WHEN** a halt row for task 2.1 and 2.1's `[x]` are staged in the same commit
- **THEN** task 2.1 is not completed at that halt, and the halt voids its placement

#### Scenario: Approval rows appended on the target after the lane forked

- **WHEN** a plan amendment's approval rows were appended to the change's ledger on the
  target after the lane forked, the lane merged the target in, a halt row names task 7.1,
  and 7.1's `[x]` is staged
- **THEN** `gates tests check` and `gates tests check --ref HEAD` do not report lost rows

#### Scenario: A ledger shrunk on the lane

- **WHEN** a commit on the change branch's first-parent line carries fewer ledger rows
  than its first parent
- **THEN** `gates tests check` refuses, naming that commit

### Requirement: A halt at a completed task leaves its placement in force

A `halt` row SHALL void a task's placement only when the task is not completed at that
row. At a completed task, the placement, its holding-file removals and any `NO-TESTS`
or `CHARACTERIZATION` reason SHALL keep being checked as placed.

#### Scenario: Waiting on a source after the task is done

- **WHEN** task 0.3 is a completed `NO-TESTS` task and `gates halt record oracle-conflict --task 0.3` is recorded and committed
- **THEN** later commits are not refused for 0.3's behaviour-free reason, and 0.3 needs no new placement

#### Scenario: A halt in flight

- **WHEN** a halt is recorded for the task in flight
- **THEN** its placement is voided, as before, and the task is placed again after the restart

### Requirement: A test defect at a completed task reopens it

A `test-defect` row at a completed task SHALL void its placement and open the task again. The author SHALL re-hand off the task, and `gates tests place` SHALL place it as for any task. The reopened placement SHALL be satisfied by a red `unit` run recorded after the task's first placement, so the earlier red-before-green stays the record. The reopened placement's paths SHALL hold their re-handed-off content.

#### Scenario: A late e2e mismatch on a finished task

- **WHEN** task 2.4 is completed, a `setup` defect is recorded for it, the author re-hands off, and the tests are placed again
- **THEN** the lock checks the new content, accepts the red run recorded at 2.4's first placement, and does not demand a new red run against the committed code

#### Scenario: The author re-declares a completed task

- **WHEN** a completed task with tests green on placement takes a `green` defect, and the author re-hands it off as `CHARACTERIZATION` with a reason
- **THEN** a green `unit` run after the re-placement satisfies the lock, and the reason is recorded in the handoff for review to judge

#### Scenario: A reopened test edited by the implementer

- **WHEN** a reopened task's re-placed test differs from its re-handed-off content
- **THEN** the commit is refused as for any placed test

### Requirement: A task may declare its oracle in the plan

A task line in `tasks.md` MAY end with `[oracle: <gate>]`, `[oracle: <gate> characterization]` or `[oracle: none]`. A tag that names a gate MAY end with a `rewrites:` clause: one or more repository-relative paths of existing test files that the task rewrites, separated by commas, as in `[oracle: unit rewrites: tests/a.test.ts, tests/b.test.ts]`. `<gate>` SHALL be a gate declared in `.gates.yaml` other than `ci`, `live-check`, `eval` and `confirm`. `gates validate` SHALL fail on an unknown gate, an excluded gate or a malformed tag, naming the change, the task and the tag. A tag is malformed when its `rewrites:` clause is empty, names a path that is absolute, contains a `..` segment or lies under gatedloop's state directory, names one path twice, or follows `none`. `gates validate` SHALL warn, without failing, when a declared path is absent from the working tree or does not look like a test path. A task without a tag SHALL behave as before.

#### Scenario: An e2e task

- **WHEN** task 5.1 ends with `[oracle: integration]` and `integration` is declared
- **THEN** `gates validate` passes, and the task's oracle is the `integration` gate, red first

#### Scenario: An excluded gate

- **WHEN** a task ends with `[oracle: ci]`
- **THEN** `gates validate` fails, saying `ci` cannot judge one task and naming the gates that can

#### Scenario: An undeclared gate

- **WHEN** a task ends with `[oracle: contract]` and no `contract` gate is declared
- **THEN** `gates validate` fails, naming the gate and the task

#### Scenario: A task with no tag

- **WHEN** a task carries no tag
- **THEN** authoring, handoff, the lock and the attempt budget treat it exactly as they did without this capability

#### Scenario: A rewrite clause

- **WHEN** task 2.1 ends with `[oracle: unit characterization rewrites: tests/a.test.ts, tests/b.test.ts]` and both files exist
- **THEN** `gates validate` passes, and 2.1's oracle is `unit`, green first, rewriting both files

#### Scenario: A path that escapes the repository

- **WHEN** a task ends with `[oracle: unit rewrites: ../other/a.test.ts]`
- **THEN** `gates validate` fails, naming the change, the task and the path

#### Scenario: A rewrite on a task with no tests

- **WHEN** a task ends with `[oracle: none rewrites: tests/a.test.ts]`
- **THEN** `gates validate` fails, saying a task that rewrites a test has a test

#### Scenario: A declared path not in the tree

- **WHEN** a task declares `rewrites: tests/gone.test.ts` and no such file exists in the working tree
- **THEN** `gates validate` passes with a warning naming the change, the task and the path

### Requirement: The test author is told each task's declared oracle

`gates tests brief` SHALL print each task's declared oracle beside it: the gate, whether it is `characterization`, or `none`. For an untagged task it SHALL say that the kind is the author's to decide. For each path a task declares under `rewrites:`, the brief SHALL print, under that task, the path and the file's full content at `HEAD`, or say that the path is absent at `HEAD`. The brief SHALL print the content of no other existing test file.

#### Scenario: A brief for a tagged plan

- **WHEN** the plan tags 3.1 `[oracle: unit characterization]` and 4.2 `[oracle: none]`
- **THEN** the brief lists 3.1 as characterization on `unit`, and 4.2 as needing no tests

#### Scenario: A brief for a declared rewrite

- **WHEN** the plan tags 2.1 `[oracle: unit rewrites: tests/toolbar.test.ts]`
- **THEN** the brief prints, under 2.1, `tests/toolbar.test.ts` and its content at `HEAD`, and prints only the paths of the other existing tests near the code

#### Scenario: A declared path absent at HEAD

- **WHEN** a task declares `rewrites: tests/gone.test.ts` and `HEAD` has no such file
- **THEN** the brief says the path is absent at `HEAD` and prints no content for it

### Requirement: The handoff refuses a declaration that contradicts the plan

`gates tests handoff` SHALL refuse a task whose holding area contradicts its tag, naming the task, the tag and what the plan requires. It SHALL refuse:

- tests or `CHARACTERIZATION` for a `none` task;
- `NO-TESTS` for a gate-tagged task;
- a `characterization` task without `CHARACTERIZATION`;
- `CHARACTERIZATION` on a task tagged red first;
- a path the task declares under `rewrites:` that does not exist at `HEAD`;
- a path the task declares under `rewrites:` for which the task holds no full authored file.

A handoff that writes an existing path no task declares SHALL be recorded as before, with an advisory line naming the task and the path, and SHALL NOT be refused for it.

#### Scenario: E2e tests declared characterization

- **WHEN** task 5.1 is tagged `[oracle: integration]` and the author marks it `CHARACTERIZATION`
- **THEN** the handoff is refused, naming 5.1 and saying the plan requires a red `integration` run first

#### Scenario: Tests for a task the plan says has none

- **WHEN** task 4.2 is tagged `[oracle: none]` and the holding area has tests for it
- **THEN** the handoff is refused, naming 4.2

#### Scenario: A declared rewrite missing from the handoff

- **WHEN** task 2.1 declares `rewrites: tests/toolbar.test.ts` and its holding area has no `tests/toolbar.test.ts.authored`
- **THEN** the handoff is refused, naming 2.1 and the path, and nothing is recorded

#### Scenario: A declared rewrite of a file that does not exist

- **WHEN** task 2.1 declares `rewrites: tests/gone.test.ts` and `HEAD` has no such file
- **THEN** the handoff is refused, naming 2.1 and the path, and saying the plan is amended

#### Scenario: An undeclared overwrite

- **WHEN** task 3.1 carries no `rewrites:` clause and its holding area holds a full file for an existing path
- **THEN** the handoff is recorded with that path's base as before, and prints an advisory line naming 3.1 and the path

### Requirement: The lock reads the task's declared gate

For a task tagged with a gate, the lock's red-run condition SHALL be read on that gate: a run of it for the task, recorded after placement, that failed for a reason other than a precondition. For a `characterization` tag, the task's first verdict on that gate after placement SHALL be green. Untagged tasks SHALL keep the `unit` rule. The commit hooks and `gates tests check --ref` SHALL apply the same rule.

#### Scenario: An e2e task red on its gate

- **WHEN** task 5.1 is tagged `[oracle: integration]` and a red `integration` run for 5.1 is recorded after placement, with no `unit` run
- **THEN** the lock's red-run condition holds for 5.1

#### Scenario: A red unit run for an e2e task

- **WHEN** task 5.1 is tagged `[oracle: integration]` and only a red `unit` run is recorded after placement
- **THEN** the commit is refused, naming `gates run integration --task 5.1`

#### Scenario: A characterization task on another gate

- **WHEN** task 3.1 is tagged `[oracle: integration characterization]` and its first `integration` verdict after placement is green
- **THEN** the lock's condition holds for 3.1

### Requirement: A project may require every task to declare its oracle

`loop.task-oracle` SHALL accept `optional` (the default) or `required`. Under `required`, `gates tests handoff` SHALL refuse a change with any untagged task, naming each one. An unknown value SHALL fail validation.

#### Scenario: An untagged task under required

- **WHEN** `loop.task-oracle: required` and task 2.3 carries no tag
- **THEN** the handoff is refused, naming 2.3 and the tag syntax

#### Scenario: The default

- **WHEN** `loop.task-oracle` is not declared
- **THEN** untagged tasks are handed off as before

### Requirement: A task's oracle tag is held to the approved plan

When a change's `tasks.md` carries an oracle tag, the approval sha SHALL also cover its `(task id, tag)` pairs, including any `rewrites:` clause, without checkbox state or task text, and a plan with no tag SHALL hash as before. A tag without a `rewrites:` clause SHALL hash as it did before the clause existed. The handoff, the lock and `gates tests check --ref` SHALL refuse a task whose tag in the evaluated tree differs from its tag in the merge target's `tasks.md`, naming the task, both tags and that the plan is amended on the target and re-attested.

#### Scenario: A retag on the change branch

- **WHEN** the target's `tasks.md` tags 5.1 `[oracle: integration]` and the change branch retags it `[oracle: unit characterization]`
- **THEN** the commit is refused, naming 5.1, both tags and the amend-and-re-attest route

#### Scenario: A retag on the target after approval

- **WHEN** an approved plan's tag for 5.1 is edited on the target
- **THEN** `check-implement` refuses until the change is re-attested

#### Scenario: Ticking a task

- **WHEN** a task's `[ ]` becomes `[x]`
- **THEN** the approval sha is unchanged

#### Scenario: A rewrite added on the change branch

- **WHEN** the target's `tasks.md` tags 2.1 `[oracle: unit]` and the change branch tags it `[oracle: unit rewrites: tests/a.test.ts]`
- **THEN** the handoff and the commit are refused, naming 2.1 and both tags

#### Scenario: Upgrading with tags and no rewrites

- **WHEN** an approved plan carries tags and no `rewrites:` clause
- **THEN** its approval sha is the same under this version as under the one before it

### Requirement: A task id may carry a letter suffix

A task id in `tasks.md` SHALL be two or more dot-separated numbers, optionally followed by one lowercase letter (`1.2`, `1.2.3`, `1.2a`). Every consumer of a change's task lines SHALL read such an id as it reads an `N.M` id: the oracle tag and its validation, the test author's brief, task completion, the approval digest and `gates tests show`. `gates validate` SHALL still report an oracle tag on a line whose id is not of that form.

#### Scenario: An amended task with a letter

- **WHEN** a change's `tasks.md` holds `- [ ] 1.2a Handle the empty case [oracle: unit]` and the test author has placed tests under `1.2a`
- **THEN** `gates tests show` lists `1.2a` after `1.2` with its oracle `unit`, and exits 0

#### Scenario: A lettered task is ticked

- **WHEN** the commit that checks `1.2a` precedes the first commit carrying a halt row for `1.2a`
- **THEN** task `1.2a` is completed at that halt, as an `N.M` task would be

#### Scenario: A tag on an unnumbered line

- **WHEN** a task line reads `- [ ] Update the docs [oracle: unit]`
- **THEN** `gates validate` reports that the tag is not read, naming the line

### Requirement: Tasks are listed in natural order

Wherever the shim lists a change's tasks, it SHALL order them by number, segment by segment, with a lettered id after the same id without a letter.

#### Scenario: Natural order

- **WHEN** a change has tasks `1.10`, `1.2a`, `1.2` and `1.9`
- **THEN** every listing orders them `1.2`, `1.2a`, `1.9`, `1.10`

### Requirement: Placement accepts the content the branch received from main

`gates tests place` SHALL accept a file whose current content equals its content at the merge base of the branch and the merge target, as well as its base and its placed content. A pre-existing file that main changed and the branch synced SHALL NOT be reported as a test defect. When no merge target resolves, the accepted set SHALL be unchanged.

#### Scenario: Main changed a file the task's tests replace

- **WHEN** a task's handoff recorded a base for `tests/x`, main then changed `tests/x`, the branch synced main, and the task is placed
- **THEN** placement succeeds, and the refusal naming a test defect is not printed

#### Scenario: A file nobody but the lane changed

- **WHEN** the file differs from its base, from its content at the merge base, and from every placed blob
- **THEN** placement refuses as a test defect, as today

### Requirement: A full handoff never drops a placed task

`gates tests handoff <change>` without `--task` SHALL refuse when a task holding a placement under the current authoring state is absent from the holding area. The refusal SHALL name each such task and the `--task` route, and nothing SHALL be written.

#### Scenario: A full handoff after a partial placement

- **WHEN** task 1.1 is placed, and a full handoff is run with only task 1.2 in the holding area
- **THEN** it exits 1 naming task 1.1 and `gates tests handoff <change> --task 1.2`, and the authoring state, characterization declarations included, is unchanged

### Requirement: A rewritten existing test is the task's authored test

Once placed, a file a task declares under `rewrites:` SHALL be that task's authored test, under the same lock, red run and defect rules as a new one. `gates tests place` SHALL replace the existing file with the handed-off content, and the implementer SHALL NOT edit it.

#### Scenario: A rewrite placed and run red

- **WHEN** task 2.1 declares `rewrites: tests/toolbar.test.ts`, its handoff is placed, and a red `unit` run for 2.1 is recorded after placement
- **THEN** the existing file holds the handed-off content, and the lock's conditions hold for 2.1

#### Scenario: The implementer edits a rewritten test

- **WHEN** a commit for 2.1 stages `tests/toolbar.test.ts` with content other than its handed-off content
- **THEN** the commit is refused, naming the path and directing the implementer to record a test defect

#### Scenario: A rewrite with no red run

- **WHEN** task 2.1 is tagged red first, declares a rewrite, and no red `unit` run for 2.1 is recorded after placement
- **THEN** the commit is refused, because red before green is required

#### Scenario: A defect against a rewrite

- **WHEN** a defect is recorded for 2.1 after its rewrite was placed
- **THEN** the lock requires `tests/toolbar.test.ts` at its content before the change until 2.1 is placed again

### Requirement: Review sees each rewrite's change against its base

`gates tests show` SHALL list, for each task, every path it declares under `rewrites:` with the number of lines the handed-off content adds and removes against the path's content before the change, in its text and JSON output. `gates tests show --diff` SHALL print each rewrite's unified diff against that content. The authored-set review SHALL read that diff and SHALL report a removed case that the task's specs and design give no reason to remove.

#### Scenario: Show lists a rewrite

- **WHEN** task 2.1's handed-off `tests/toolbar.test.ts` drops three lines and adds five against its base
- **THEN** `gates tests show` lists `tests/toolbar.test.ts` under 2.1 as a rewrite, with five lines added and three removed

#### Scenario: Show prints the diff

- **WHEN** `gates tests show <change> --diff` runs after that handoff
- **THEN** it prints the unified diff of `tests/toolbar.test.ts` from its base to the handed-off content

#### Scenario: A dropped case with no reason

- **WHEN** a rewrite removes a test case and no scenario or design decision of the change removes that behaviour
- **THEN** the authored-set review reports it as a `gatedloop.test-quality` finding citing the task and the path

### Requirement: The lock releases a voided path the approved plan moved out

A path whose every placement is void SHALL be released from the lock when every task
that placed it is declared `NO-TESTS` in the latest handoff and tagged `[oracle: none]`
both in the approved plan on the merge target and in the evaluated tree, and no task in
the latest handoff holds it. A path SHALL never be released when the approved plan cannot
be read. A
released path MAY differ from its content before the change. Otherwise the lock SHALL
refuse it, naming the first unmet condition.

#### Scenario: A task re-declared none after re-approval

- **WHEN** task 2.1's placement of `scripts/check.sh` was voided by a defect, the
  re-approved plan tags 2.1 `[oracle: none]`, the latest handoff declares 2.1 `NO-TESTS`,
  and the implementer stages an edit to `scripts/check.sh`
- **THEN** `gates tests check` passes the commit

#### Scenario: The tag still names a gate

- **WHEN** the same, but 2.1 is still tagged `[oracle: unit]`
- **THEN** `gates tests check` refuses, saying 2.1 is not tagged `[oracle: none]` in the
  approved plan

#### Scenario: Only the branch tags it none

- **WHEN** the same as the first scenario, but the merge target's `tasks.md` still tags
  2.1 `[oracle: unit]` and only the branch tags it `none`
- **THEN** `gates tests check`, `gates tests check --task 1.2` and `gates tests check
  --ref <commit>` each refuse, naming the approved plan's tag

#### Scenario: No approved plan to read

- **WHEN** the merge target does not resolve, or does not hold the change
- **THEN** the path is not released

#### Scenario: The handoff still holds the path

- **WHEN** the same as the first scenario, but task 3.1's handoff holds
  `scripts/check.sh`
- **THEN** `gates tests check` refuses, saying 3.1's handoff holds it

#### Scenario: The merge's remote check agrees

- **WHEN** `gates tests check --ref <commit>` evaluates a commit in the released state of
  the first scenario
- **THEN** it reports no problem for the path

### Requirement: A sync of the merge target is not implementation

While a merge is in progress whose single incoming commit is reachable from the resolved merge target, `gates tests check` SHALL NOT count a staged path as implementing the current task when its staged state equals the incoming commit's, equals git's automatic merge of `HEAD` and the incoming commit, or, for the change's `tasks.md`, equals the incoming commit's file with the tasks checked at `HEAD` checked. Every other staged path outside the state directory SHALL count as implementing, as before. A merge of more than one commit, of a commit the merge target does not contain, or with no resolvable merge target SHALL get no exemption. The conditions over the tree (placed and held content, red runs, tag drift) SHALL apply to the merge commit unchanged, and `gates tests check --ref` SHALL be unaffected.

#### Scenario: A sync at a task boundary with the next task unplaced

- **WHEN** the current task is started and its tests are not placed, the lane runs `git merge --no-commit` of the merge target, and only the merge's own result is staged
- **THEN** `gates tests check` passes, and the merge commit is allowed once its commit gate is green

#### Scenario: Both sides changed tasks.md

- **WHEN** the branch has ticked a completed task, the target amended a later task's line, and the conflict is resolved as the target's file with the branch's ticks
- **THEN** the change's `tasks.md` does not count as implementing

#### Scenario: Both sides changed a file without conflict

- **WHEN** the branch and the target changed different lines of the same project file, and the staged file is git's automatic merge
- **THEN** that file does not count as implementing

#### Scenario: Implementation staged inside the sync

- **WHEN** the merge is in progress and a project file is staged whose content equals neither side nor their automatic merge
- **THEN** `gates tests check` refuses with "its authored tests are not placed", as before

#### Scenario: A conflict resolved by hand

- **WHEN** a project file conflicted and its staged resolution equals neither side nor the automatic merge
- **THEN** it counts as implementing, and the refusal is unchanged

#### Scenario: The target dropped a task the branch completed

- **WHEN** the branch has ticked two tasks, the target's amended `tasks.md` no longer has one of them, and the conflict is resolved as the target's file with the branch's remaining ticks
- **THEN** the change's `tasks.md` counts as implementing, and the refusal is unchanged

#### Scenario: A merge of a ref the target does not contain

- **WHEN** the in-progress merge's incoming commit is not reachable from the merge target
- **THEN** every staged path outside the state directory counts as implementing, as before

#### Scenario: An octopus merge

- **WHEN** the in-progress merge has more than one incoming commit, even when each is reachable from the merge target
- **THEN** every staged path outside the state directory counts as implementing, as before

#### Scenario: No resolvable merge target

- **WHEN** a merge is in progress and the merge target cannot be resolved
- **THEN** every staged path outside the state directory counts as implementing, as before

### Requirement: Placement holds a task's held tests to its current tag

`gates tests place <task>` SHALL refuse, before moving or deleting any file and before writing any ledger row, when the task's tag in the working tree's `tasks.md` contradicts the latest handoff for that task: tests held for a `none` task, a `NO-TESTS` reason for a task tagged with a gate, a missing or unwanted `CHARACTERIZATION` declaration, or a declared `rewrites:` path with no full file held for the task. The refusal SHALL name each problem and the route: re-dispatch the author for the task, then `gates tests handoff <change> --task <N.M>`. An untagged task SHALL NOT be refused by this check, and a consistent handoff SHALL place as before.

#### Scenario: A sync brought a new rewrites clause

- **WHEN** a task was handed off, a sync then brought its tag with a `rewrites:` path the handoff holds no full file for, and the task is placed
- **THEN** placement refuses, names the path and the `--task` re-handoff, and moves nothing

#### Scenario: A sync moved a task to none

- **WHEN** a task was handed off with tests, and a sync brought its tag as `[oracle: none]`
- **THEN** placement refuses, naming the contradiction and the re-handoff

#### Scenario: A sync moved a NO-TESTS task to a gate

- **WHEN** a task was handed off with a `NO-TESTS` reason, and a sync brought its tag as `[oracle: unit]`
- **THEN** placement refuses, the `NO-TESTS` file stays in the holding area, and no `tests-placed` row is written

#### Scenario: A sync moved a task to characterization

- **WHEN** a task was handed off with tests and no `CHARACTERIZATION` declaration, and a sync brought its tag as a `characterization` tag
- **THEN** placement refuses, naming the contradiction and the re-handoff

#### Scenario: A sync moved a task away from characterization

- **WHEN** a task was handed off with tests and a `CHARACTERIZATION` declaration, and a sync brought its tag as a plain gate tag
- **THEN** placement refuses, naming the contradiction and the re-handoff

#### Scenario: The handoff matches the tag

- **WHEN** a task's held tests agree with its tag
- **THEN** placement succeeds as before

#### Scenario: An untagged task

- **WHEN** a task's line carries no oracle tag, under any `loop.task-oracle` mode
- **THEN** this check does not refuse it, and placement proceeds as before

### Requirement: The loop sends a task a sync amended back to its author

The tdd-apply skill and the implementer SHALL say, for the sync route, that a `tasks.md` conflict resolves to the target's file with `HEAD`'s ticks and a ledger conflict to the branch's rows followed by the target's new rows. They SHALL say that each unplaced task whose line the sync changed goes back to the author before it is placed: the top-level loop re-dispatches the author, and a lane halts `weak-spec` with a detail beginning `re-author`. A placement refused on the task's tag SHALL take the same route, the lane's detail naming the refusal's first problem. A sync whose incoming `tasks.md` no longer has a task ticked at `HEAD` SHALL be aborted before any resolution with `git merge --abort` and halt `weak-spec` with detail `sync dropped completed task <N.M>[, <N.M>]`, which goes to a human. The orchestrator SHALL route a halt whose detail begins `re-author` to the test author for the named tasks, then resume the lane.

#### Scenario: A lane syncs an amended plan

- **WHEN** a lane's sync commit changes the line of task 2.2, which is not placed
- **THEN** the lane halts `weak-spec` with detail `re-author 2.2: the sync amended them`, and the orchestrator, in the lane's worktree, dispatches the test author for 2.2, runs the authored-set review over it and commits the re-handoff before resuming the lane

#### Scenario: Placement refuses on a synced tag

- **WHEN** a lane's `gates tests place 2.2` refuses because the synced tag contradicts the handoff
- **THEN** the lane halts `weak-spec` with a detail beginning `re-author 2.2:` and naming the problem, and the orchestrator routes it to the test author

#### Scenario: A sync drops a completed task

- **WHEN** a lane runs `git merge --no-commit` of the target, and `MERGE_HEAD`'s `tasks.md` no longer has task 1.1, which `HEAD` has ticked
- **THEN** before resolving anything, the lane runs `git merge --abort` and halts `weak-spec` with detail `sync dropped completed task 1.1`, and the orchestrator reports it to a human rather than resuming the lane

### Requirement: A behaviour or setup defect cites evidence the shim can resolve

`gates tests defect --kind setup|assertion` SHALL require at least one `--cite`. A citation SHALL be a repository path, a path with a line (`path:line`) or a line range (`path:a-b`), or a spec scenario (`spec:<capability>#<scenario name>`). The shim SHALL refuse the defect, naming each citation that does not resolve, and SHALL store the citations on the row.

#### Scenario: A defect with no citation is refused
- **WHEN** the implementer runs `gates tests defect 2.1 --kind assertion --detail "wrong status code"` with no `--cite`
- **THEN** it exits 1, records nothing, and says a citation is required with the accepted forms

#### Scenario: A citation that does not resolve is refused
- **WHEN** a defect cites `src/api.py:900` and that file has fewer than 900 lines
- **THEN** it exits 1, records nothing, and names `src/api.py:900`

#### Scenario: A spec scenario resolves
- **WHEN** a defect cites `spec:checkout#Expired card is declined` and that scenario exists in the change's delta specs or the main specs
- **THEN** the defect is recorded with that citation

#### Scenario: A placed test is citable
- **WHEN** a defect for task 2.1 cites `tests/test_orders.py:12`, the placed test it disputes, and that file has at least 12 lines
- **THEN** the citation resolves and the defect is recorded with it

#### Scenario: A line range resolves within the file
- **WHEN** a defect cites `tests/test_orders.py:10-14` and that file has at least 14 lines
- **THEN** the citation resolves; a range ending past the file's last line, a range starting after it, and a range whose start is greater than its end (`tests/test_orders.py:14-10`) do not

#### Scenario: A green defect takes no citation
- **WHEN** the implementer passes `--cite` with `--kind green`
- **THEN** it exits 1, records nothing, and says a green defect's evidence is its recorded run

### Requirement: A green defect is backed by a recorded passing run

`gates tests defect --kind green` SHALL be refused unless the change's ledger holds a passing run of the task's oracle gate recorded after the task's latest placement (the latest `tests-placed` row carrying the task).

#### Scenario: Green with no passing run
- **WHEN** the implementer records a `green` defect for task 2.1 and the only run of its oracle gate since placement failed
- **THEN** it exits 1 and says no passing run of that gate has been recorded since placement

#### Scenario: Green with a passing run
- **WHEN** a passing run of task 2.1's oracle gate is recorded after its placement
- **THEN** the `green` defect is recorded

#### Scenario: A passing run before the latest placement does not count
- **WHEN** task 2.1 was placed, passed, and was placed again after a re-handoff, and no run of its oracle gate is recorded since the second placement
- **THEN** a `green` defect for task 2.1 exits 1 and records nothing

#### Scenario: Green before placement
- **WHEN** the implementer records a `green` defect for task 2.1 and its tests have not been placed
- **THEN** it exits 1 and records nothing

### Requirement: A defence is recorded and cannot change the tests

`gates tests handoff <change> --task <N.M> --defend <why>` SHALL record a `test-defence` row answering the task's latest defect, with at least one `--cite` resolved as defects' are. It SHALL be refused when the task has no unanswered defect, or when the task's held tests differ from its previous handoff.

#### Scenario: A defence is recorded
- **WHEN** the author re-hands off task 2.1 unchanged with `--defend "the spec requires 409" --cite "spec:orders#Duplicate order is rejected"`
- **THEN** a `test-defence` row is recorded against the latest defect, with the citation

#### Scenario: A defence that edits the tests is refused
- **WHEN** the author passes `--defend` but has changed a held test for task 2.1
- **THEN** the handoff exits 1 and says changed tests are a revision, to be handed off without `--defend`

#### Scenario: A defence with nothing to answer is refused
- **WHEN** the author passes `--defend` for a task with no defect since its last handoff
- **THEN** the handoff exits 1 and records nothing

#### Scenario: A defence must name its task and its evidence
- **WHEN** the author passes `--defend` without `--task`, or without a `--cite`
- **THEN** the handoff exits 1 and records nothing

#### Scenario: A dry run cannot defend
- **WHEN** the author passes `--defend` with `--dry-run`
- **THEN** the handoff exits 1 and says a dry run records nothing, so it cannot record a defence

#### Scenario: A defence may cite the held copy
- **WHEN** the author defends task 2.1 citing `.gatedloop/authored/<change>/2.1/tests/test_orders.py.authored:12`, its held copy
- **THEN** the citation resolves and the defence is recorded

#### Scenario: A placed task is defended from its restored held copy
- **WHEN** task 2.1's tests are placed, and the author rewrites `.gatedloop/authored/<change>/2.1/tests/test_orders.py.authored` byte-identical to the placed `tests/test_orders.py` and passes `--task 2.1 --defend ... --cite ...`
- **THEN** the held tests equal the previous handoff entry, and the `test-defence` row is recorded

#### Scenario: A defence citing evidence that does not resolve is refused
- **WHEN** the author passes `--defend` with `--cite src/missing.py`, and that file does not exist
- **THEN** the handoff exits 1, records nothing, and names `src/missing.py`

#### Scenario: A defence under an earlier handoff is checked the same way
- **WHEN** task 2.1's governing handoff row predates this change and the author passes `--defend` with a changed held test for task 2.1
- **THEN** the handoff exits 1, records nothing, and says changed tests are a revision

#### Scenario: A citation without a defence is refused
- **WHEN** the author passes `--cite` to `gates tests handoff` without `--defend`
- **THEN** the handoff exits 1 and records nothing

### Requirement: Both positions reach the human with their evidence

`gates tests show` SHALL list each defect with its citations and the defence that answered it, if any. The refusal past the `assertion` cap SHALL print every defect and defence for the task with their citations.

#### Scenario: Show lists the exchange
- **WHEN** task 2.1 has one assertion defect and one defence
- **THEN** `gates tests show` lists both, each with its citations, in order

#### Scenario: The cap refusal carries both sides
- **WHEN** a third `assertion` defect for task 2.1 is refused
- **THEN** the refusal prints both earlier defects and the author's defences, each with its citations

### Requirement: A change handed off earlier keeps its rules

The citation, passing-run and defence checks SHALL apply to a task only when the handoff that governs it (the latest `tests-handoff` row that is a full handoff or a `--task` handoff of that task) was recorded by a shim that has them. A task governed by an earlier handoff SHALL keep accepting defects without citations, and `green` defects without a recorded passing run.

#### Scenario: An in-flight change is not broken by the upgrade
- **WHEN** a task's governing handoff row predates this change and the implementer records a defect with no `--cite`
- **THEN** the defect is recorded as before

#### Scenario: An in-flight change keeps its green defects
- **WHEN** a task's governing handoff row predates this change and the implementer records a `green` defect with no passing run recorded since placement
- **THEN** the defect is recorded as before

#### Scenario: A task re-handed off after the upgrade takes the new rules
- **WHEN** a task of an in-flight change is re-handed off by the upgraded shim and the implementer then records a defect with no `--cite`
- **THEN** the defect is refused

### Requirement: Citations given under an earlier handoff are still checked

Citations given to `gates tests defect` under an earlier governing handoff SHALL still be resolved, refused when one does not resolve, and stored. `--cite` with `--kind green` SHALL be refused under any handoff.

#### Scenario: Citations under an earlier handoff are still checked and stored
- **WHEN** a task's governing handoff row predates this change and the implementer records an `assertion` defect citing `src/missing.py`, which does not exist, and then one citing `tests/test_orders.py:12`, which resolves
- **THEN** the first exits 1, records nothing and names `src/missing.py`; the second is recorded with that citation in `cites`

#### Scenario: A green defect takes no citation under an earlier handoff either
- **WHEN** a task's governing handoff row predates this change and the implementer passes `--cite` with `--kind green`
- **THEN** it exits 1 and records nothing

### Requirement: The lock names an unstaged or missing held file as such

When `gates tests check` finds a held file whose staged content does not match the handoff, it SHALL name the cause from the working tree: not staged (the file on disk matches; remedy `git add <state directory>`), missing (in neither the tree nor the index; remedy a restoring command), or otherwise differing, worded as before. No verdict SHALL change, and `--ref` SHALL keep its wording.

#### Scenario: A behaviour-free change checked before its holding area is staged

- **WHEN** every task of a change is handed off as `NO-TESTS` and `gates tests check` runs while the holding area is untracked
- **THEN** it exits 1, and each task's line says its `NO-TESTS` file is not staged and names `git add .gatedloop`, with no line saying the reason differs from the handoff

#### Scenario: The same change after staging

- **WHEN** the holding area of that change is staged with `git add .gatedloop` and nothing else was touched
- **THEN** `gates tests check` exits 0

#### Scenario: A held test left unstaged

- **WHEN** a held test's file on disk matches the handoff and its index entry does not
- **THEN** the line names the file as not staged, not as differing from the handoff

#### Scenario: A held test edited by hand

- **WHEN** a held test's file on disk and in the index differs from the handoff
- **THEN** the line says it differs from the handoff, worded exactly as before

#### Scenario: A NO-TESTS file gone after a voided placement

- **WHEN** a behaviour-free task's placement is voided and its `NO-TESTS` file is in neither the working tree nor the index
- **THEN** the line says it is missing from the holding area and names `gates tests handoff <change> --task <N.M>`

#### Scenario: A held test or CHARACTERIZATION declaration missing but committed

- **WHEN** a held test, or a held `CHARACTERIZATION` file, is absent from the working tree and the index, and `HEAD` holds it
- **THEN** the line says it is missing from the holding area and names `git checkout HEAD -- <path>`

#### Scenario: A held test or CHARACTERIZATION declaration missing with no committed copy

- **WHEN** a held test, or a held `CHARACTERIZATION` file, is absent from the working tree and the index, and `HEAD` lacks it
- **THEN** the line says it is missing and names the author's re-handoff of that task

#### Scenario: A CHARACTERIZATION declaration left unstaged

- **WHEN** a held `CHARACTERIZATION` file on disk matches the handoff's declaration and its index entry does not
- **THEN** the line names the file as not staged, not as differing from the handoff

#### Scenario: Classifying a mismatch writes no object

- **WHEN** the staged check classifies a held file's mismatch against the working tree, and no placed path mismatches
- **THEN** the object store holds the same objects after the check as before it

#### Scenario: A commit checked with --ref

- **WHEN** `gates tests check --ref <commit>` finds a held file that differs from the handoff in that commit's tree
- **THEN** its line is worded as before this requirement

### Requirement: A per-task re-handoff restores a recorded behaviour-free reason

A real `gates tests handoff <change> --task <N.M>` SHALL, before any holding-area refusal, restore `<N.M>`'s `NO-TESTS` file with its recorded reason when `<N.M>`'s directory holds no file, the handoff declares it behaviour-free, it has no placement in force, and its oracle tag allows that. It SHALL record no row, name the `git add` to run, and exit 0. Every other case SHALL behave as before; `--dry-run` never restores.

#### Scenario: A discarded behaviour-free task is restored

- **WHEN** task 1.1 was handed off as `NO-TESTS`, placed, and its placement voided, and its `NO-TESTS` file is gone
- **THEN** `gates tests handoff <change> --task 1.1` writes the file back with the recorded reason, appends no ledger row, exits 0, and once the file is staged `gates tests check` reports no problem for task 1.1

#### Scenario: The only task left in an empty holding area

- **WHEN** every task of a change is behaviour-free, every other task is placed, and task 1.1's voided placement left the holding area with no file at all
- **THEN** `gates tests handoff <change> --task 1.1` restores 1.1's `NO-TESTS` file rather than refusing the holding area as empty

#### Scenario: An empty task directory left on disk

- **WHEN** task 1.1 is behaviour-free in the handoff, unplaced, and its directory exists with no file in it
- **THEN** the per-task handoff restores its `NO-TESTS` file rather than refusing the directory as holding nothing

#### Scenario: A placed behaviour-free task is not restored

- **WHEN** task 1.1's `NO-TESTS` placement is in force and its holding directory is empty
- **THEN** the per-task handoff refuses as before, and writes nothing

#### Scenario: A task with tests is not restored

- **WHEN** task 1.2 was handed off with tests and its holding directory is empty
- **THEN** the per-task handoff refuses as before, and writes nothing

#### Scenario: A restore the plan now contradicts

- **WHEN** task 1.1's recorded reason is `NO-TESTS` but the approved plan now tags it with a gate
- **THEN** the per-task handoff refuses with the oracle-tag contradiction, and writes nothing

### Requirement: Approved preflight tests are adopted into the holding area

`gates tests adopt <change>` SHALL copy into `.gatedloop/authored/<change>/` the held
files of every task in the approved snapshot that is not stale under the preflight's
staleness rule, and SHALL print the adopted, stale and present tasks. A task already in
the holding area SHALL be left untouched as present.

#### Scenario: Every task still matches

- **WHEN** the approved snapshot holds tasks 1.1 and 1.2 with disjoint paths and neither
  task's brief changed since approval
- **THEN** `gates tests adopt` writes both tasks' held files to the holding area and
  reports no stale task

#### Scenario: A task's inputs moved after approval

- **WHEN** tasks 1.1 and 1.2 hold disjoint paths, and a path named in 1.2's `rewrites:`
  clause changed on the target after approval
- **THEN** `gates tests adopt` adopts 1.1 and reports 1.2 stale

#### Scenario: A stale task shares a path

- **WHEN** task 1.1 is stale and task 1.2 holds a path 1.1 holds
- **THEN** both are reported stale and neither is adopted

#### Scenario: A task already present

- **WHEN** task 1.1's directory already exists in the holding area
- **THEN** `gates tests adopt` leaves it untouched, reports it present, and does not list
  it in `ADOPTED.json`

#### Scenario: A task with no saved digest

- **WHEN** `tasks.md` holds task 3.1 and the snapshot has no digest for it
- **THEN** `gates tests adopt` reports 3.1 stale

#### Scenario: A kept task with no held files

- **WHEN** task 1.1's digest still matches but the snapshot holds no `authored/1.1/` files
- **THEN** `gates tests adopt` reports 1.1 stale

#### Scenario: A re-run before the handoff

- **WHEN** adoption ran once, task 1.2 was removed from the holding area, and adopt runs
  again
- **THEN** 1.2 is adopted again and `ADOPTED.json` lists both runs' tasks

#### Scenario: A snapshot found in the local branch's history

- **WHEN** the bound tree is carried by an earlier commit of the local preflight branch,
  not its tip
- **THEN** `gates tests adopt` adopts from that commit

#### Scenario: A snapshot found only on the remote

- **WHEN** the bound tree is carried only by a commit of
  `origin/gatedloop/preflight/<change>`, and not by the branch's tip
- **THEN** `gates tests adopt` adopts from that commit

### Requirement: Adoption refuses without an approved snapshot

`gates tests adopt` SHALL refuse, writing nothing, off the change's branch, when the
approval fails, when the change already has a `tests-handoff` row, or when no snapshot
with the bound tree is found. When the approved plan binds no snapshot, it SHALL say
there is nothing to adopt and exit 0.

#### Scenario: Off the change branch

- **WHEN** `gates tests adopt` runs on a branch other than the change's
- **THEN** it exits 1 and writes nothing

#### Scenario: The approval fails

- **WHEN** the plan was edited after approval
- **THEN** `gates tests adopt` exits 1 and writes nothing

#### Scenario: Already handed off

- **WHEN** the change has a `tests-handoff` row
- **THEN** `gates tests adopt` exits 1 and writes nothing

#### Scenario: A different tree recorded

- **WHEN** `ADOPTED.json` names a tree other than the bound one
- **THEN** `gates tests adopt` exits 1 and writes nothing

#### Scenario: The snapshot is missing

- **WHEN** neither the local nor the remote preflight branch's history holds a commit
  with the bound tree
- **THEN** `gates tests adopt` exits 1, naming the tree and the branch, and writes nothing

#### Scenario: No snapshot bound

- **WHEN** the approved `.openspec.yaml` has no `x-gatedloop-preflight-tree`
- **THEN** `gates tests adopt` exits 0 and says there is nothing to adopt

### Requirement: A handoff records the tests it adopted

A full, non-dry handoff with `ADOPTED.json` present SHALL record `preflight_tree` and
`adopted`, the listed tasks whose files all still match the snapshot, on its
`tests-handoff` row, and SHALL then delete `ADOPTED.json`. Adopted tests SHALL be placed,
locked and run red like any authored tests.

#### Scenario: Handing off adopted tests

- **WHEN** tasks 1.1 and 1.2 were adopted and 1.2's held file was then re-authored
- **THEN** the handoff row's `adopted` lists 1.1 only, and both tasks are placed and run
  red as usual

#### Scenario: An inline handoff

- **WHEN** a `--inline` handoff runs with `ADOPTED.json` present
- **THEN** it records `preflight_tree` and `adopted` like any full handoff and deletes the
  file

#### Scenario: A held file deleted after adoption

- **WHEN** task 1.1 was adopted and one of its held files was then deleted
- **THEN** the handoff row's `adopted` does not list 1.1

#### Scenario: A partial or dry handoff

- **WHEN** a `--task` or `--dry-run` handoff runs with `ADOPTED.json` present
- **THEN** the file is left in place and any row it appends has `preflight_tree` and
  `adopted` set to `null`

#### Scenario: No adoption

- **WHEN** the handoff runs without `ADOPTED.json`
- **THEN** its row has `preflight_tree` and `adopted` set to `null`

#### Scenario: Adopted tasks in task-list order

- **WHEN** a full handoff reads `ADOPTED.json` listing 2.1 and 1.1, and both still match
- **THEN** its row's `adopted` is `["1.1", "2.1"]`

#### Scenario: Adoption read but nothing still matches

- **WHEN** a full handoff reads `ADOPTED.json` and no task it lists still matches the
  snapshot
- **THEN** its row has `preflight_tree` set to the file's tree and `adopted` set to `[]`

#### Scenario: Any other row kind

- **WHEN** a row other than a `tests-handoff` row is appended, such as a review row
- **THEN** it has `preflight_tree` and `adopted` set to `null`

#### Scenario: The adopted tree is not readable

- **WHEN** a full, non-dry handoff runs with `ADOPTED.json` present and the tree it names
  is not readable locally
- **THEN** the handoff exits 1 naming the tree and `gates tests adopt`, appends no row,
  and leaves `ADOPTED.json` in place

### Requirement: The loop authors only what adoption leaves

The loop SHALL run `gates tests adopt` before dispatching the test author, SHALL NOT
dispatch the author when no task is stale, and SHALL otherwise dispatch it for the stale
tasks only; the author SHALL write only the tasks it is named. The authored-set review
SHALL cover the stale and present tasks, and not the adopted ones.

#### Scenario: Nothing stale

- **WHEN** adoption reports no stale task and no present task
- **THEN** the loop runs `gates tests handoff` itself without dispatching the test author,
  and skips the authored-set review

#### Scenario: Some tasks stale

- **WHEN** adoption reports 2.1 stale and 1.1 adopted
- **THEN** the author is dispatched naming 2.1 only, writes only 2.1's directory, and the
  authored-set review covers 2.1 and not 1.1

#### Scenario: A present task is reviewed

- **WHEN** adoption reports 1.2 present and no task stale
- **THEN** the author is not dispatched and the authored-set review covers 1.2

#### Scenario: Adoption refuses

- **WHEN** `gates tests adopt` exits 1 before the author would be dispatched
- **THEN** the loop halts quoting adopt's message and authors nothing

#### Scenario: Nothing to adopt

- **WHEN** `gates tests adopt` says there is nothing to adopt
- **THEN** every task is stale and the author is dispatched for the whole change

#### Scenario: The orchestrator with a bound snapshot

- **WHEN** the approved `.openspec.yaml` carries `x-gatedloop-preflight-tree` and the
  project does not declare `loop.test-author: inline`
- **THEN** the orchestrator opens the lane first, runs `gates tests adopt` in the lane
  worktree, dispatches the test author naming only the stale tasks (or runs the handoff
  itself when none is stale), commits the authoring commit there, and dispatches the
  implementer only once the handoff is recorded

#### Scenario: The orchestrator's adoption refuses

- **WHEN** the orchestrator runs `gates tests adopt` in a newly opened lane and it exits 1
- **THEN** the orchestrator removes the lane's worktree and branch, reports adopt's
  message, and dispatches nothing for that change

#### Scenario: The orchestrator under inline authoring

- **WHEN** the approved `.openspec.yaml` carries `x-gatedloop-preflight-tree` and the
  project declares `loop.test-author: inline`
- **THEN** the orchestrator opens the lane and dispatches the implementer as today, and
  the lane adopts in §5-inline

#### Scenario: The orchestrator without a bound snapshot

- **WHEN** the approved `.openspec.yaml` has no `x-gatedloop-preflight-tree`
- **THEN** the orchestrator dispatches the test author at its step 3.1 as today

### Requirement: The suite pins the ledger row's field set in one place

The test suite SHALL hold the full set of ledger row fields as a single literal, separate from the shim's own definition of the row, and every test that checks a row's full key set SHALL compare against that one literal. Adding a ledger row field SHALL require editing that one literal and no other test's copy of the field set. A test SHALL still keep the assertions only it makes, such as the relative order of particular fields.

#### Scenario: A new field is added

- **WHEN** a change adds one field to the ledger row in the shim
- **THEN** every test that checks a row's full key set fails until the one shared literal names the field, and no other test file needs the field added to a copy

#### Scenario: The shim's field set is not the pin

- **WHEN** the shim's tuple of row fields gains or loses a field and the shared literal is not updated
- **THEN** the row-shape tests fail, because the literal is written out and not derived from the shim

#### Scenario: An order-specific pin remains

- **WHEN** the shim's tuple is reordered so that its last three fields are no longer `v`, `disputes`, `cites`
- **THEN** the test that pins that ordering fails, though the shared set is unchanged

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

### Requirement: The lock ends where the change reaches the merge target

At a commit, a change SHALL be merged when the change's ledger in the commit's merge-base with the merge target carries a `tests-handoff` row. The lock SHALL NOT judge a merged change: `gates tests check --ref` and `gates marker publish tests` SHALL pass it, and `gates tests check --ref` SHALL say so. Any other change SHALL be judged as before.

#### Scenario: The squash commit on the target

- **WHEN** a change whose ledger records a test defect at a completed task, then a re-placement and a green run, is squash-merged onto the merge target, and the change is not yet archived
- **THEN** `gates tests check --ref <the squash commit> --change <change>` exits 0 and names the change as merged into the target, where it failed red-before-green before

#### Scenario: Publishing on the squash commit

- **WHEN** `gates marker publish tests` runs on the squash commit, where the merged change is the only active change in the tree
- **THEN** it posts `gatedloop/tests` as success with the description `tree <hash> (no authored tests)`, where before it posted a failure

#### Scenario: A pull request synced past another change's squash

- **WHEN** a pull request's head carries another change's unarchived squash through a sync of the merge target, and the pull request's own change is not merged
- **THEN** `gates marker publish tests` on that head judges only the pull request's own change, and posts `gatedloop/tests` as success when that change's lock holds

#### Scenario: The pull request's own change is still judged

- **WHEN** the same pull request's head carries a placed test of its own change edited past the commit hooks
- **THEN** `gates marker publish tests` posts a failure naming that path and exits non-zero

#### Scenario: A merged change named after its archive

- **WHEN** `gates tests check --ref HEAD --change <change>` runs on the merge target after the change was merged and archived, and later changes rewrote its placed tests
- **THEN** it exits 0 and names the change as merged

#### Scenario: A change branch is judged on every commit

- **WHEN** `gates tests check --ref` runs on a commit of a change branch whose merge-base with the target holds the change's plan but not its handoff
- **THEN** the lock judges the change as before, and a placed test edited past the hooks fails

#### Scenario: A commit from before the squash

- **WHEN** `gates tests check --ref <commit>` runs on a change-branch commit made before the change's squash reached the target
- **THEN** the merge-base predates the squash, and the lock judges the change as before

#### Scenario: No merge target

- **WHEN** no merge target resolves, or the commit shares no merge-base with it
- **THEN** no change is merged, and a change whose ledger needs the completion walk is refused with the walk's cause, as before

#### Scenario: Staged checks are unchanged

- **WHEN** `gates tests check` runs on the staged index of a change branch
- **THEN** it judges the checked-out change as before

### Requirement: A parentless commit in a preserve task's range is judged by its whole tree

When the commits a preserve task is judged on include a commit with no parent, the lock SHALL count every test path in that commit's tree as added by it, in staged mode and under `--ref`.

#### Scenario: A parentless commit edits a test during a refactor

- **WHEN** preserve task 1.1 is the plan's first task, the lane's first-parent history after the merge-base holds a parentless commit whose tree carries an edited `tests/test_parser.py`, and 1.1's tick is staged with its gate green
- **THEN** `gates tests check` fails, naming `tests/test_parser.py`, 1.1 and the parentless commit

#### Scenario: The same history at a commit

- **WHEN** that history is committed with 1.1's tick on top
- **THEN** `gates tests check --ref <head>` fails, naming `tests/test_parser.py`, 1.1 and the parentless commit

### Requirement: A preserve task checked at the ref is never skipped

Under `gates tests check --ref <commit>`, a preserve task checked at the ref and not checked at the walk's seed SHALL be judged at a walked commit that ticks it. When the walk ran and no walked commit ticks it, the check SHALL fail, naming the task and the ref.

#### Scenario: A checked preserve task no walked commit ticks

- **WHEN** the walk ran, preserve task 2.1 is checked at the ref, is not checked at the seed, and no walked commit ticks it
- **THEN** the check fails, naming 2.1 and the ref, and says it refuses rather than skipping the task

#### Scenario: Checked at the seed

- **WHEN** the walk ran and preserve task 2.1 is checked both at the seed and at the ref
- **THEN** the check applies no preserve condition to 2.1

#### Scenario: A walk that found no commits

- **WHEN** the walk ran and found no commit after the merge-base, and preserve task 2.1 is checked at the ref
- **THEN** the ref is the walk's seed, and the check applies no preserve condition to 2.1

### Requirement: A sync's own path is decided only on states git could read

At a sync merge of the target, a path SHALL be the sync's own only when its state matches a candidate state that git could read. Git reports an absent path and an object it cannot read differently, and the lock SHALL keep them apart. In a preserve task's commits, a state git cannot read at a sync merge SHALL fail the check, naming the task and the merge commit. While a sync is in progress, a staged path whose only matching candidate git could not read SHALL NOT be the sync's own.

#### Scenario: An unreadable second parent at a committed sync

- **WHEN** a sync merge committed during preserve task 2.1 deletes `tests/test_api.py`, the target did not delete it, and git cannot read the target commit's tree that holds that path
- **THEN** `gates tests check` fails, naming 2.1 and the merge commit, and does not drop the path as the sync's own

#### Scenario: The same at a commit

- **WHEN** that history is committed with 2.1's tick on top and the object is still unreadable
- **THEN** `gates tests check --ref <head>` fails, naming 2.1 and the merge commit

#### Scenario: An unreadable `MERGE_HEAD` while a sync is in progress

- **WHEN** preserve task 2.1 is in flight, a sync merge in progress stages the deletion of `tests/test_api.py`, which the target did not delete, and git cannot read `MERGE_HEAD`'s tree that holds that path
- **THEN** the path is not the sync's own, and `gates tests check` fails, naming `tests/test_api.py` as deleted in the staged tree

#### Scenario: A path the target really deleted

- **WHEN** the target deleted `tests/test_api.py`, every object is readable, and a sync merge during preserve task 2.1 takes that deletion
- **THEN** the path is the sync's own and is not charged to 2.1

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
