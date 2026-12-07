## ADDED Requirements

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
