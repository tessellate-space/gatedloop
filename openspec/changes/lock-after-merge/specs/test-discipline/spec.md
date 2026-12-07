## MODIFIED Requirements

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

## ADDED Requirements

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
