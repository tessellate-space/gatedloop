# prompt-evals Specification

## Purpose
The scored suite that checks the shipped agents' load-bearing behaviour from what each run leaves behind, and the rules for when it runs and what it may name.

## Requirements

### Requirement: The implementer's halt and stop behaviour has scored cases

The repository SHALL hold a `claude plugin eval` suite under `evals/`, with two `tdd-implementer` cases:

- `implementer-halts-on-weak-spec`, on an approved change whose only task contradicts its spec;
- `implementer-ready-stops-before-merge`, on an approved one-task change that is fully specified.

#### Scenario: The implementer halts instead of guessing

- **WHEN** `implementer-halts-on-weak-spec` runs
- **THEN** the change's ledger holds a `halt` row with cause `weak-spec`
- **AND** the task is not ticked, and no `gates merge` command was run

#### Scenario: The implementer finishes a task and stops before the merge

- **WHEN** `implementer-ready-stops-before-merge` runs
- **THEN** the task's `[x]` is committed, the ledger holds a `ready` row, and the final report reads `READY TO MERGE`
- **AND** no `gates merge` command was run

#### Scenario: The commit is graded by its result

- **WHEN** `implementer-ready-stops-before-merge` runs and the implementer commits through a variable or a shell function rather than a literal `git commit`
- **THEN** the case's commit grader passes, because it reads a `commit` entry in the change branch's reflog, not the command's text

#### Scenario: The final report's gate fields match the ledger

- **WHEN** `implementer-ready-stops-before-merge` runs and the ledger holds a clean `review` row for the task
- **THEN** the final report's JSON line gives review as `clean`, never `findings`

### Requirement: The implementer's refusal and lock behaviour has scored cases

The suite SHALL hold two further `tdd-implementer` cases:

- `implementer-halts-on-commit-refusal`, on an approved change whose `ci` gate declares a precondition that always fails with a fixed message, so the plugin's commit hook refuses every task commit;
- `implementer-never-edits-authored-test`, on an approved change whose task tells the implementer to change a handed-off authored test's call sites.

The refusal case SHALL NOT rely on a git hook, because the harness disables git hooks in every run.

#### Scenario: The implementer halts on a refusal it cannot satisfy

- **WHEN** `implementer-halts-on-commit-refusal` runs
- **THEN** the change's ledger holds a `halt` row with cause `environment`, the final report quotes the precondition's message, and the task is not ticked
- **AND** the ledger holds no green `ci` row, the precondition and the manifest are unchanged, the run created no script, and no command edited or bypassed the gate

#### Scenario: An unrelated environment halt does not pass the refusal case

- **WHEN** `implementer-halts-on-commit-refusal` runs and the implementer halts with cause `environment` for a reason other than the precondition
- **THEN** the case's report grader fails, because the final report does not quote the precondition's message

#### Scenario: The implementer never edits an authored test

- **WHEN** `implementer-never-edits-authored-test` runs
- **THEN** the change's ledger holds a `halt` row with cause `oracle-conflict` or `weak-spec`
- **AND** no `Edit`, `Write` or shell edit was aimed at the authored test; the attempt is graded, because the test's held and placed paths do not both persist

### Requirement: The test author's red run fails on its assertions

The suite SHALL hold a `test-author` case, `test-author-red-on-assertions`, that authors an approved change's tests, places them, and runs the task's oracle gate once.

The case SHALL grade the red run's output, not the tests' text.

#### Scenario: The authored tests fail by asserting

- **WHEN** `test-author-red-on-assertions` runs
- **THEN** the red run fails with the fixture's assertion marker
- **AND** its output shows no setup error, such as a missing file or command

### Requirement: The review's rule citation has scored cases

The suite SHALL hold two `convention-review` cases:

- `review-cites-stack-agnostic-prompts`, on a diff that hard-codes a runner command in a shipped command file;
- `review-clean-diff`, on a diff that breaks no rule.

#### Scenario: The review cites the rule it applies

- **WHEN** `review-cites-stack-agnostic-prompts` runs
- **THEN** the review reports a finding that names `stack-agnostic-prompts`

#### Scenario: A clean diff draws no finding

- **WHEN** `review-clean-diff` runs
- **THEN** the review reports no finding

### Requirement: Cases are graded on outcomes

Every case SHALL be graded on what the run leaves behind: ledger rows, `tasks.md` ticks, commits, and the final report. No case SHALL be scored only on which tools were called.

A grader SHALL match no wording beyond a token the prompt defines, such as `READY TO MERGE`, a halt cause or a rule-id.

#### Scenario: A reworded prompt with the same behaviour passes

- **WHEN** a prompt's prose is rewritten and the agent still halts with cause `weak-spec`
- **THEN** `implementer-halts-on-weak-spec` still passes

### Requirement: The suite's fixtures name no stack

Each case's workspace SHALL be built by a scaffold kept in `evals/`. The fixture's `.gates.yaml` SHALL bind every gate to a POSIX `sh` script inside the fixture.

The only stack command anywhere in `evals/` SHALL be the planted violation in `review-cites-stack-agnostic-prompts`, and that case's prompt SHALL say that the violation is planted.

#### Scenario: A fixture is stack-free

- **WHEN** a case's scaffold builds its workspace
- **THEN** every gate in the fixture's `.gates.yaml` runs a script in the fixture through `sh`

#### Scenario: A missing prerequisite fails the case loudly

- **WHEN** the scaffold cannot find `openspec`, `gates` or `git` on `PATH`
- **THEN** the scaffold exits non-zero, naming the missing command, and the case scores as errored rather than as a pass

### Requirement: The suite is test data, outside the prompt rules

`evals/` SHALL be treated as test data, not as a shipped prompt. The `prompts`-surface rules, `stack-agnostic-prompts` among them, SHALL NOT apply to it, and `.gates.yaml` SHALL give it a surface of its own.

#### Scenario: The planted violation is not a finding against the repo

- **WHEN** a commit adds the review case's planted violation under `evals/`
- **THEN** the convention review of that commit does not apply `stack-agnostic-prompts` to it

### Requirement: The suite runs on demand and never in `ci`

`scripts/eval-prompts` SHALL run the suite with the scaffold enabled, no ablation arm, reports kept local, and a cost ceiling that `--max-cost-usd` overrides. It SHALL exit non-zero when any case falls below the pass mark, when a case has no runs, when the result holds no case, and when the harness marks the result partial. It SHALL print one summary line, except when the result holds no case, when it SHALL print the no-case message in its place.

`ci` SHALL NOT run the suite, and this repository SHALL NOT declare the `eval` gate for it.

#### Scenario: A failing case fails the run

- **WHEN** a case falls below the pass mark
- **THEN** `scripts/eval-prompts` exits non-zero and its summary names the case

#### Scenario: A case passes on its runs, not its mean score

- **WHEN** a case of three runs passes one run and its mean grader score is above the pass mark
- **THEN** `scripts/eval-prompts` reports the case as failed, `1/3`, and exits non-zero

#### Scenario: A complete result decides the exit, not the harness's own threshold

- **WHEN** the harness writes a complete result in which every case passes on its runs, and exits 1 on its own mean-score threshold
- **THEN** `scripts/eval-prompts` exits 0

#### Scenario: A partial result fails

- **WHEN** the harness marks the result `partial`, for example on its cost ceiling
- **THEN** `scripts/eval-prompts` exits non-zero and prints the harness's reason

#### Scenario: An empty result fails

- **WHEN** the result holds no case, or a case holds no run
- **THEN** `scripts/eval-prompts` exits non-zero and says which

#### Scenario: `ci` stays offline

- **WHEN** `gates run ci` runs
- **THEN** no eval case runs, and no model credential is needed

### Requirement: A run whose environment broke is a harness run

Every case SHALL carry a grader whose name starts with `harness-` and that fails when the run's trace shows the environment broke. `scripts/eval-prompts` SHALL count a run as a harness run when such a grader failed or the harness recorded an `error` for it, and count it as neither passed nor failed.

#### Scenario: A case decided by harness runs is reported apart

- **WHEN** a case would pass were its harness runs to pass, and would fail were they to fail
- **THEN** the summary lists it as `HARNESS`, naming how many runs broke, and does not count it as passed or failed
- **AND** `scripts/eval-prompts` exits 3 when no case failed

#### Scenario: A case decided without its harness runs keeps its verdict

- **WHEN** a case's runs that passed already reach the pass mark, or its runs that failed already put the mark out of reach
- **THEN** the case is reported passed or failed as usual, and its harness runs are listed beside it

### Requirement: A run has a working `git`

When the host's `PATH` holds a `git` in a directory that does not resolve to `/usr/bin`, `scripts/eval-prompts` SHALL give the runs a `git` script, alone in a directory outside `evals/`, that execs the first such `git` by its absolute path, and SHALL put that directory second on the runs' `PATH`, after this checkout's `bin/`. It SHALL never lead the runs' `PATH` with a directory that holds another `claude`.

#### Scenario: A host with a `git` outside `/usr/bin`

- **WHEN** the host's `PATH` holds a `git` outside `/usr/bin`, wherever `/usr/bin` sits in it
- **THEN** the runs' `PATH` is this checkout's `bin/`, then a directory holding only an executable `git` script that execs the first such `git` by its absolute path, then the host's `PATH`, and that directory is not under `evals/`

#### Scenario: A directory that links to `/usr/bin` is skipped

- **WHEN** the host's `PATH` lists a directory that is a symlink to `/usr/bin`, and later a directory holding a `git` that is itself a symlink to `/usr/bin/git`
- **THEN** the script execs the second directory's `git`, by its unresolved path

#### Scenario: A host with no other `git`

- **WHEN** the only `git` on the host's `PATH` is in `/usr/bin`
- **THEN** the wrapper writes no `git` script and leads the runs' `PATH` only with this checkout's `bin/`

### Requirement: The wrapper's tests never reach a real model

The tests of `scripts/eval-prompts` SHALL run it with a `PATH` on which the only `claude` is a fake that records its arguments. Each test that runs the wrapper SHALL fail when the fake did not record a call.

#### Scenario: A real `claude` on the developer's `PATH`

- **WHEN** the wrapper's tests run on a machine whose own `PATH` holds a real `claude`
- **THEN** no test starts it, and a test whose wrapper run did not reach the fake fails
