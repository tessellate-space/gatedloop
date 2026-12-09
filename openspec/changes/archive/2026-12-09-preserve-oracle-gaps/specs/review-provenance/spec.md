## ADDED Requirements

### Requirement: Under the isolated policy a commit that ticks a task needs that task's isolated review

When `loop.review` is `isolated` and a commit on a branch naming an active change ticks a task, `gates discipline check-commit`, and so both commit hooks, SHALL refuse it unless each task it ticks has, as its latest per-task review row, a clean `via: subagent` review on the staged tree with the ledger left out. The refusal SHALL name each failing task and why. The condition SHALL apply whatever grade allowed the commit, a planning-grade one included. A commit that ticks no task, a commit off a change branch, and every commit under `recorded` SHALL be judged as before.

#### Scenario: A task committed with no review

- **WHEN** `loop.review: isolated` is declared, the staged `tasks.md` ticks task 2.1, `ci` is green on the staged tree, and no review row names 2.1
- **THEN** the commit is denied, naming 2.1 and that no review was recorded

#### Scenario: The latest review had findings

- **WHEN** `loop.review: isolated` is declared and task 2.1's latest review row on the staged tree is `findings`, after an earlier clean one
- **THEN** the commit is denied, naming 2.1

#### Scenario: An inline review

- **WHEN** `loop.review: isolated` is declared and task 2.1's latest review row is clean and `via: inline`
- **THEN** the commit is denied, naming 2.1 and that the review ran inline

#### Scenario: A review of another tree

- **WHEN** `loop.review: isolated` is declared and task 2.1's latest clean `via: subagent` review was recorded before a source edit was staged
- **THEN** the commit is denied, naming 2.1 and that the review was on another tree

#### Scenario: An isolated review of the staged tree

- **WHEN** `loop.review: isolated` is declared, task 2.1's latest review row is clean and `via: subagent` on the staged tree, and the ledger row was staged after it
- **THEN** the commit is allowed

#### Scenario: A planning-grade ticking commit

- **WHEN** `loop.review: isolated` is declared and a commit whose staged diff is only under `openspec/` ticks task 2.1, with no review row for 2.1
- **THEN** the commit is denied, naming 2.1

#### Scenario: The implementer cannot run the reviewer

- **WHEN** `loop.review: isolated` is declared and the implementer's ticking commit is refused because no `convention-review` subagent can run on the host
- **THEN** the implementer halts with category `environment` and detail `review-at-commit <N.M>: no reviewer subagent`, and a refusal for findings or another tree is fixed in the loop and never halted on

#### Scenario: A commit that ticks no task

- **WHEN** `loop.review: isolated` is declared and a commit with a green `ci` marker stages no new tick
- **THEN** no review is required for it

#### Scenario: A commit off a change branch

- **WHEN** `loop.review: isolated` is declared and a commit with a green `ci` marker ticks a task on a detached HEAD
- **THEN** no review is required for it

#### Scenario: The default policy

- **WHEN** `loop.review` is absent and the staged `tasks.md` ticks task 2.1 with no review row for it
- **THEN** the commit is allowed as before

### Requirement: Under the isolated policy the merge refuses a ticked task with no clean review

`gates merge` step 1 SHALL treat as ticked on the branch each task checked in the head's `tasks.md` and not in the merge target's copy, or every task checked at the head when the target's copy cannot be read. Under `loop.review: isolated` it SHALL refuse each ticked task that has no clean per-task review row, naming it. Under `recorded` it SHALL refuse none of them, and SHALL print how many ticked tasks have no clean review, and only when there is at least one.

#### Scenario: A ticked task reaches the merge with no review

- **WHEN** `loop.review: isolated` is declared and task 2.1 is checked at the head, unchecked on the target, and has no clean review row
- **THEN** `gates merge` stops at step 1, exits 1, and names 2.1

#### Scenario: The target's plan cannot be read

- **WHEN** `loop.review: isolated` is declared, the merge target holds no copy of the change's `tasks.md`, and task 2.1 is checked at the head with no clean review row
- **THEN** step 1 counts 2.1 as ticked on the branch and refuses, naming 2.1

#### Scenario: A task not ticked on the branch

- **WHEN** `loop.review: isolated` is declared and a task with no clean review row is unchecked at the head
- **THEN** step 1 does not refuse on it

#### Scenario: The default reports the missing reviews

- **WHEN** `loop.review` is absent and two tasks ticked on the branch have no clean review row
- **THEN** step 1 proceeds and prints that 2 ticked tasks have no clean review

#### Scenario: Every ticked task reviewed

- **WHEN** `loop.review` is absent and every task ticked on the branch has a clean review row
- **THEN** step 1 prints no missing-review line

#### Scenario: A project that set the key is told once

- **WHEN** a project that declares `loop.review` upgrades to 0.15.0
- **THEN** `gates adoption` lists `review-at-commit` as decision-only, and its detail says what `isolated` now refuses at the commit and the merge and that `recorded` refuses neither
