# Spec Delta

## MODIFIED Requirements

### Requirement: Held tests are never committed off a change branch

`gates tests check`, which both commit hooks run, SHALL refuse a staged path under `.gatedloop/authored/` whenever the current branch resolves to no active change, naming each path. On a branch that names an active change, the verdict SHALL be unchanged. The one exception is the merge of a change: while `gates merge <change>` is in progress in that checkout, a staged path under `.gatedloop/authored/<change>/` whose staged content equals that path on branch `<change>` SHALL be allowed. Any other staged `authored/` path SHALL still be refused, naming each path.

#### Scenario: A held test staged on a plan branch

- **WHEN** on `plan/x`, `.gatedloop/authored/x/1.1/tests/a_test.py.authored` is staged with the plan
- **THEN** `gates tests check` exits 1 naming that path, and both the tool hook and the git-layer `pre-commit` hook deny the commit

#### Scenario: The authoring commit on a change branch

- **WHEN** on the change branch `x`, the holding area is staged for the authoring commit
- **THEN** `gates tests check` gives the verdict it gives today

#### Scenario: An agent session merges a change that carries authored files

- **WHEN** `gates merge x` runs under `local-squash-merge` with `CLAUDECODE` set and the git-layer `pre-commit` hook installed, and branch `x` carries `.gatedloop/authored/x/1.1/tests/a_test.py.authored` and `.gatedloop/authored/x/1.2/NO-TESTS`
- **THEN** the step-3 squash commit is allowed, the merge completes, and the target holds both paths

#### Scenario: Another change's held file rides along with a merge

- **WHEN** `gates merge x` is in progress and `.gatedloop/authored/y/1.1/tests/b_test.py.authored` is staged on the detached target
- **THEN** `gates tests check` exits 1 naming that path

#### Scenario: A held file differs from its change branch during the merge

- **WHEN** `gates merge x` is in progress and a staged `.gatedloop/authored/x/` path's content differs from that path on branch `x`
- **THEN** `gates tests check` exits 1 naming that path

#### Scenario: A merge record left behind by a dead process

- **WHEN** the merge-state record names change `x` and a process that is no longer running, and a `.gatedloop/authored/x/` path is staged on a detached HEAD
- **THEN** `gates tests check` exits 1 naming that path
