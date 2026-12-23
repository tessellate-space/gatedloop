## MODIFIED Requirements

### Requirement: Escalation causes are a closed set held in one place

The shim SHALL define exactly one closed set of escalation causes:
`missing-oracle` (no declared gate could decide the question), `weak-spec` (the spec
is ambiguous, contradictory or underspecified), `oracle-conflict` (two gates or
reviewers disagree about the same tree), `stalled` (the attempt cap was reached),
`environment` (a declared precondition failed — the gate exited 75), `budget` (the
change's token budget was reached), `human-step` (the next step is one the plan or a
permission reserves for a person, such as a task the plan says a human performs, an
approval or acceptance only a person can give, or an action the session is not
permitted to take), `baseline-red` (a gate is red on the merge target's own tree, so
no work on the change can make it green), and `other` (anything else, which MUST carry
free-text detail). Every writer and reader of a cause SHALL resolve it against that
one definition. Extending the set SHALL be a spec change to this capability, never a
prompt-only edit.

#### Scenario: A cause outside the set is refused

- **WHEN** a halt is recorded with a cause that is not one of the nine
- **THEN** nothing is written, the command exits non-zero, and the message names the
  cause given and lists the accepted set

#### Scenario: `other` without detail is refused

- **WHEN** a halt is recorded with cause `other` and no detail text
- **THEN** nothing is written, the command exits non-zero, and the message says that
  `other` requires detail

#### Scenario: A budget halt is accepted

- **WHEN** a halt is recorded with cause `budget` after `gates run` refused on the token budget
- **THEN** the halt row is written with cause `budget`

#### Scenario: The two causes once filed as `other` are accepted

- **WHEN** `gates halt record human-step --task 2.1 --detail "the plan reserves the release to a person"` runs, and then `gates halt record baseline-red --task 2.2` runs
- **THEN** two halt rows are written, with causes `human-step` and `baseline-red`, and neither needs detail

#### Scenario: The outcomes view lists the new causes

- **WHEN** `gates stats --outcomes --all` runs over ledgers holding no `human-step` or `baseline-red` halt
- **THEN** halts by cause list `human-step: 0` and `baseline-red: 0` beside the other causes

### Requirement: A halt is a ledger event written by the shim

`gates halt record [<cause>] --task <N.M> [--detail <text>]` SHALL append one row to the
change's durable ledger with the event name `halt`, the task, the current head tree,
the cause, and the detail (or none). The cause SHALL be the one given; when none is
given, it SHALL be the cause taken from the refusal straight before the halt, as the
requirement on halting after a refusal states. The row SHALL be written through the same
append-only ledger writer as every gate row, and SHALL carry the fixed row shape:
the ledger row fields gain `cause` and `detail`, appended to the shape as an additive
union so that rows of every other kind carry them as absent and readers from before
this change are unaffected. A halt row SHALL never read as a gate outcome: it
contributes no gate time, no failed attempt and no green record to any report or join.

#### Scenario: A halt is recorded with a cause

- **WHEN** `gates halt record stalled --task 2.3 --detail "ci red after 2 attempts"`
  runs on a change branch
- **THEN** one row is appended to `.gatedloop/runs/<change>.jsonl` with `gate: "halt"`,
  `task: "2.3"`, `cause: "stalled"`, the detail text, and the head tree

#### Scenario: A halt row is not a gate row

- **WHEN** `gates stats` aggregates a ledger that holds `halt` rows
- **THEN** they contribute nothing to any gate's runs, failures or time, and they can
  never satisfy the audit's join on green-`ci` trees

#### Scenario: Recording off a change branch

- **WHEN** `gates halt record` runs with no change resolvable (the merge target is
  checked out and no `--change` is given)
- **THEN** it exits non-zero naming the missing change, and writes nothing

## ADDED Requirements

### Requirement: A blocking check's refusal is a row

When one of these checks exits non-zero, the shim SHALL append one `refusal` row to the change's ledger naming the check in `checker`: `gates tests check` (`tests-lock`); `gates approval check` (`approval`); `gates acceptance check` (`acceptance`); `gates discipline check-commit`, `check-worktree`, `check-push`, `check-archive`, `check-implement` and `check-propose` (`discipline:<subcommand>`, as `discipline:check-commit`); a step of `gates merge` that stops, in either integration mode (`merge:<step>`, as `merge:5`), but not a busy merge lock; and `gates run` refusing a task on its attempt budget (`budget:attempts`) or its token budget (`budget:tokens`). The row SHALL carry the check's exit code in `exit`, in `task` the task refused for a budget refusal, and otherwise the task in flight (the latest `task-start` after the latest full test handoff, else none), the head tree, the first non-empty line the check printed on stderr (else on stdout) cut to 200 characters followed by `…` when longer in `detail`, and in `cause` the cause the check implies: `oracle-conflict` for `tests-lock`, `human-step` for `approval` and `acceptance`, `stalled` for `budget:attempts`, `budget` for `budget:tokens`, and none for every other check. The row SHALL be written only when the checkout's current branch resolves to the change the check concerns and that change's ledger file already exists; otherwise nothing is written. Recording SHALL never change the check's exit code, stdout or stderr, except that a failed write adds one line on stderr naming the ledger.

#### Scenario: A refused commit on a change branch
- **WHEN** on the change branch `x`, task 1.2 in flight, `gates discipline check-commit` exits 1 because no green `ci` marker matches the staged tree
- **THEN** one `refusal` row is appended to `.gatedloop/runs/x.jsonl` with `checker: "discipline:check-commit"`, `exit: 1`, `task: "1.2"`, no cause, and the refusal's first line as detail, and the check's exit code and output are what they were without the row

#### Scenario: The authored-test lock refuses
- **WHEN** on the change branch, `gates tests check` exits 1 because a placed test was edited
- **THEN** the `refusal` row carries `checker: "tests-lock"` and `cause: "oracle-conflict"`

#### Scenario: A merge step stops
- **WHEN** `gates merge x` stops at step 5 and the checkout is back on branch `x`
- **THEN** a `refusal` row with `checker: "merge:5"` and the step's exit code is appended

#### Scenario: A busy merge lock is not a refusal
- **WHEN** `gates merge x` exits 75 because the merge lock is busy
- **THEN** no `refusal` row is written

#### Scenario: A budget refusal implies its cause
- **WHEN** `gates run unit --task 1.3` refuses because the change's token budget is reached
- **THEN** the `refusal` row carries `checker: "budget:tokens"`, `task: "1.3"` and `cause: "budget"`

#### Scenario: Off the change's branch nothing is written
- **WHEN** `gates discipline check-implement x` refuses on the merge target, or `gates discipline check-propose` refuses on a `plan/*` branch
- **THEN** no ledger file changes

#### Scenario: A passing check writes nothing
- **WHEN** `gates discipline check-commit` exits 0
- **THEN** no `refusal` row is written

#### Scenario: A refusal row is not a gate row
- **WHEN** `gates stats` aggregates a ledger that holds `refusal` rows
- **THEN** they contribute nothing to any gate's runs, failures or time

### Requirement: A halt straight after a refusal takes its cause from it

A refusal is straight before a halt when, `usage` and `subagent-usage` rows aside, the last row of the change's ledger is a `refusal` row whose task is none or equals the halt's `--task` (any task, when the halt names none). When `gates halt record` is given no cause and a refusal is straight before it, the halt SHALL take that refusal's cause; when that refusal carries no cause, it SHALL exit 1, write nothing, and name the check and the accepted set. When no cause is given and no refusal is straight before it, it SHALL exit 1, write nothing, and say a cause is required, listing the accepted set. Whenever a refusal is straight before a halt, whether the cause was given or taken, the halt row SHALL carry that refusal's `checker`. A `stalled` cause taken this way SHALL carry `restart_available` exactly as a given one does.

#### Scenario: The cause comes from the budget refusal
- **WHEN** the last row of the ledger is a `refusal` with `checker: "budget:tokens"`, `cause: "budget"` and `task: "1.3"`, and `gates halt record --task 1.3` runs
- **THEN** a halt row is written with `cause: "budget"` and `checker: "budget:tokens"`

#### Scenario: A usage row in between does not break the link
- **WHEN** a `refusal` row with `cause: "stalled"` for task 1.3 is followed only by a `usage` row, and `gates halt record --task 1.3` runs
- **THEN** the halt row carries `cause: "stalled"`, `restart_available`, and the refusal's `checker`

#### Scenario: The caller gives another cause
- **WHEN** the last row is a `refusal` with `checker: "tests-lock"` and `cause: "oracle-conflict"`, and `gates halt record weak-spec --task 2.1` runs
- **THEN** the halt row carries `cause: "weak-spec"` and `checker: "tests-lock"`

#### Scenario: A refusal that implies no cause
- **WHEN** the last row is a `refusal` with `checker: "merge:3"` and no cause, and `gates halt record --change x` runs
- **THEN** it exits 1, writes nothing, and names `merge:3` and the accepted set

#### Scenario: No cause and no refusal
- **WHEN** the last row of the ledger is a `task-start` row and `gates halt record --task 2.1` runs
- **THEN** it exits 1, writes nothing, and says a cause is required, listing the accepted set

#### Scenario: A refusal for another task is not straight before
- **WHEN** the last row is a `refusal` for task 1.2 and `gates halt record --task 2.1` runs with no cause
- **THEN** it exits 1 and writes nothing

### Requirement: An answered question closes its ask

A `PostToolUse` hook on the `AskUserQuestion` tool SHALL, whenever a change branch is checked out in the repository the session acts on, append one `ask-answered` row to that change's ledger closing the latest `intervention` row with cause `ask` that no `ask-answered` row follows. The row SHALL carry that ask's task, and in `duration_ms` the milliseconds between the ask row's `ts` and the closing row's. It SHALL record nothing of the answer. With no open ask, or off a change branch, it SHALL write nothing. The hook SHALL never deny or alter the tool call, and SHALL exit 0 whatever happens, reporting a recording failure on stderr. An `ask-answered` row SHALL NOT count as an intervention.

#### Scenario: A question answered after four minutes
- **WHEN** on a change branch the `ask` row was written at `10:00:00` and the `AskUserQuestion` call completes at `10:04:00`
- **THEN** one `ask-answered` row is appended with `duration_ms: 240000`, and no answer text is in it

#### Scenario: Two asks, each closed once
- **WHEN** two questions are asked and answered in turn on the same change branch
- **THEN** the ledger holds two `ask` rows, each followed by its own `ask-answered` row

#### Scenario: No open ask
- **WHEN** the `AskUserQuestion` call completes and every `ask` row already has its `ask-answered` row
- **THEN** nothing is written and the hook exits 0

#### Scenario: Off a change branch
- **WHEN** the `AskUserQuestion` call completes while the merge target is checked out
- **THEN** nothing is written and the hook exits 0

#### Scenario: A closing row is not an intervention
- **WHEN** a merged change's ledger holds one `ask` row and its `ask-answered` row
- **THEN** `gates stats --outcomes` lists `ask: 1` under interventions, as without the closing row

### Requirement: Recording rows never leave a task mid-edit

A working tree whose only difference from `HEAD` is rows appended to a change's ledger whose events are `usage`, `subagent-usage` or `refusal` SHALL be judged at a task boundary everywhere a usage-only append is judged so today: the `Stop` hook's continue check and `gates attempt restart`'s clean-tree check.

#### Scenario: A refused commit's row at the stop
- **WHEN** a commit was refused, the implementer discarded its work, and the only change left is the appended `refusal` row
- **THEN** the `Stop` hook's continue check treats the tree as at a task boundary
