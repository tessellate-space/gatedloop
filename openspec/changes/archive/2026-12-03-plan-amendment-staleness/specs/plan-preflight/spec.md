## MODIFIED Requirements

### Requirement: Preflight output persists across rounds

The preflight store `.gatedloop/out/preflight/<change>/` SHALL hold the held tests, per-task digests and each round's reports, ignored by git and kept by log rotation. `gates tests brief <change> --preflight` SHALL print the store as the place to write, and list the stale tasks: those whose digest changed or is absent, and those holding a path that a stale task holds. A task's digest SHALL cover its task line with its tag, the lines indented under that task line (checkbox state and indentation aside), its declared rewrites at `HEAD` or, when absent there, on the change's own branch, and the change-wide content, which SHALL include every supporting file in the change directory: any file git's index lists there other than `proposal.md`, `design.md`, `tasks.md`, `specs/**/*.md` and a dot-named path. A clean `--dry-run` SHALL write the current digests.

#### Scenario: An amendment to one task line

- **WHEN** after a clean dry run the planner amends only task 2.1's line
- **THEN** the next `gates tests brief <change> --preflight` lists 2.1 as stale and every other task as kept

#### Scenario: An amendment to one task's sub-bullets

- **WHEN** after a clean dry run the planner changes only a sub-bullet under task 2.1 from "the test asserts A" to "the test asserts B"
- **THEN** the next `gates tests brief <change> --preflight` lists 2.1 as stale and every other task as kept

#### Scenario: An amendment to an indented continuation line

- **WHEN** after a clean dry run the planner rewords only an indented line under task 2.1 that is not a bullet, such as a wrapped continuation of its text
- **THEN** the next `gates tests brief <change> --preflight` lists 2.1 as stale and every other task as kept

#### Scenario: An untracked or ignored file in the change directory

- **WHEN** after a clean dry run the only edit is a new untracked file, or a git-ignored file, under `openspec/changes/<change>/`
- **THEN** the next `gates tests brief <change> --preflight` lists every task as kept

#### Scenario: An amendment to a staged feature file

- **WHEN** after a clean dry run the planner edits only `openspec/changes/<change>/features/login.feature`
- **THEN** the next `gates tests brief <change> --preflight` lists every task as stale

#### Scenario: Ticking a sub-bullet moves nothing

- **WHEN** after a clean dry run the only edit is a sub-bullet's checkbox from `[ ]` to `[x]`
- **THEN** the next `gates tests brief <change> --preflight` lists every task as kept

#### Scenario: The store stays out of git

- **WHEN** `gates tests brief <change> --preflight` runs in a repository with no `.gitignore` entry for `.gatedloop/out/`
- **THEN** a file written in the store does not appear in `git status`

### Requirement: Plan checks report a rewrite of a file absent at the base

`gates plan check` SHALL report each `rewrites:` path absent both from the change's own branch (`refs/heads/<change>`, else `refs/remotes/origin/<change>`) and from the base (`HEAD`, or `<ref>` with `--against <ref>`). A preflight brief, digest, dry run and `gates tests show --preflight` SHALL read a rewrite on the change branch first, then at `HEAD`. When an earlier task's line names a reported path, the finding SHALL say that the earlier task creates the file.

#### Scenario: A rewrite of a file an earlier task creates

- **WHEN** no branch named after the change exists, task 1.1's line names `` `tests/new_test.py` ``, the file is absent at `HEAD`, and task 2.1 is tagged `[oracle: unit rewrites: tests/new_test.py]`
- **THEN** `gates plan check` exits 1 with a finding for task 2.1 saying task 1.1 creates the file

#### Scenario: An amendment rewrites a file the change branch already holds

- **WHEN** the branch `<change>` holds `tests/new_test.py` from an earlier committed task, the target does not, and the amended plan's task 2.1 is tagged `[oracle: unit rewrites: tests/new_test.py]`
- **THEN** `gates plan check <change> --against <target>` reports no `rewrite-absent` finding for it

#### Scenario: Only the remote-tracking change branch holds the file

- **WHEN** no local branch `<change>` exists and `refs/remotes/origin/<change>` holds the declared rewrite's path
- **THEN** `gates plan check <change>` reports no `rewrite-absent` finding for it

#### Scenario: The preflight reads a change-branch rewrite

- **WHEN** the branch `<change>` holds `tests/new_test.py`, `HEAD` of `plan/<change>` does not, and task 2.1 is tagged `[oracle: unit rewrites: tests/new_test.py]`
- **THEN** `gates tests brief <change> --preflight` prints the file's content from the change branch, naming that ref, and `gates tests handoff <change> --dry-run --task 2.1` with its full file held does not refuse it as absent

#### Scenario: The change branch's copy wins over the base's

- **WHEN** `main` and the branch `<change>` both hold `tests/new_test.py` with different content, and task 2.1 declares it as a rewrite
- **THEN** `gates tests brief <change> --preflight` prints the branch's content naming `refs/heads/<change>`, and `gates tests show <change> --preflight --json` gives that rewrite `base: "refs/heads/<change>"`

#### Scenario: A plan check on the plan branch is clean

- **WHEN** on `plan/<change>` the only declared rewrite exists on the branch `<change>` and nowhere else
- **THEN** `gates plan check <change>` exits 0 with no `rewrite-absent` or `oracle-warning` finding

#### Scenario: A real handoff still reads HEAD

- **WHEN** a real `gates tests handoff <change>` runs where `HEAD` lacks a declared rewrite's path
- **THEN** it refuses the task as before, whatever another branch holds

#### Scenario: The change branch lacks the file too

- **WHEN** the branch `<change>` exists and neither it nor the base holds the declared rewrite's path
- **THEN** `gates plan check` reports `rewrite-absent` for it as before

## ADDED Requirements

### Requirement: The round's task digest covers what checkers read

`tasks_sha`, recorded on `plan-round` and `plan-review` rows and compared by `gates plan record`, SHALL hash each task line without its checkbox, the lines indented under each task line (checkbox state and indentation aside), and the bytes of every supporting file in the change directory. A plan with no line indented under a task line and no supporting file SHALL hash as it did before. The approval digest SHALL NOT change.

#### Scenario: A sub-bullet edit after a round opened

- **WHEN** the planner changes only a line indented under a task line in `tasks.md` after round 2 opened, then runs `gates plan record <change> --checker lens:gatedloop.implementability --verdict clean`
- **THEN** it exits 1 saying the plan changed since the round opened

#### Scenario: A feature file edit moves the round digest

- **WHEN** the only edit between two rounds is to `openspec/changes/<change>/features/login.feature`
- **THEN** the two rounds' `tasks_sha` differ in `gates plan status --json`

#### Scenario: The approval does not move

- **WHEN** only lines indented under task lines, or a supporting file, of an approved plan change
- **THEN** `gates approval sha <change>` prints the same digest as before the edit

#### Scenario: A plan without sub-bullets keeps its digest

- **WHEN** a change's `tasks.md` has no line indented under a task line and its directory holds no supporting file
- **THEN** `tasks_sha` equals the hash of its task lines alone, as computed before this change

### Requirement: An amendment's added or retagged task needs a current preflight entry

Under `loop.plan-preflight: run`, when the merge target (or `<ref>` with `--against <ref>`) holds the change's `tasks.md`, `gates plan check` and `gates plan round` SHALL report an `amendment-untested` finding for each task added or retagged since that `tasks.md`, unless the preflight store holds a kept entry for it (held tests, `NO-TESTS` or `CHARACTERIZATION`). The finding SHALL say how to author the task in preflight mode. No such finding SHALL be raised otherwise.

#### Scenario: An added task with no entry

- **WHEN** under `run`, the target holds the change with tasks 1.1 and 1.2, the amended plan adds task 1.3 `[oracle: none]`, and the store holds nothing for 1.3
- **THEN** `gates plan check <change>` exits 1 with an `amendment-untested` finding for task 1.3, and `gates plan round <change>` opens no round

#### Scenario: The added task's NO-TESTS reason was authored

- **WHEN** the store holds `authored/1.3/NO-TESTS` and a clean `gates tests handoff <change> --dry-run --task 1.3` wrote its digest
- **THEN** `gates plan check <change>` reports no `amendment-untested` finding

#### Scenario: A retagged task's entry was authored for the old tag

- **WHEN** task 1.2 was `[oracle: unit]` on the target, the amendment retags it `[oracle: none]`, and the store's entry for 1.2 was authored before the retag
- **THEN** `gates plan check <change>` reports `amendment-untested` for task 1.2

#### Scenario: An added task rewriting a change-branch file

- **WHEN** under `run`, the amendment adds task 1.3 `[oracle: unit rewrites: tests/new_test.py]`, the file exists only on the branch `<change>`, and the preflight author writes its full file and runs `gates tests handoff <change> --dry-run --task 1.3`
- **THEN** the dry run is clean, `gates plan check <change>` exits 0, and `gates plan round <change>` opens a round

#### Scenario: A fresh plan

- **WHEN** under `run` the target does not hold the change
- **THEN** `gates plan check <change>` raises no `amendment-untested` finding

#### Scenario: Preflight skipped

- **WHEN** `loop.plan-preflight` is `skip` and an amendment adds a task with no store entry
- **THEN** `gates plan check <change>` raises no `amendment-untested` finding
