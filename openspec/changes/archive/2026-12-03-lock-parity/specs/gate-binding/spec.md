## MODIFIED Requirements

### Requirement: Merge-target resolution is generic and degrades loudly

The shim SHALL resolve the merge target without hard-coding a branch name — the
remote's default branch when a remote exists, else a local `main` or `master`, else
the remote-tracking `origin/main` or `origin/master`. A repository in which an earlier
step resolves SHALL resolve the same target as before.
When no target resolves or no merge base exists, the shim SHALL fall back to the
working-set baseline and SHALL report the degradation; the fallback SHALL NOT be
silent.

#### Scenario: No merge target can be resolved

- **WHEN** `gates run live-check` runs in a repo with no remote and no
  `main`/`master` branch
- **THEN** selection falls back to the working set
- **AND** a message names the fallback and the reason

#### Scenario: Running on the target branch itself

- **WHEN** `gates run live-check` runs with the merge target checked out
- **THEN** the merge-base diff contributes nothing and the working set alone
  drives selection, without any degradation warning

#### Scenario: A detached CI checkout of full history

- **WHEN** the repository has no `origin/HEAD`, no local `main` or `master`, and a
  remote-tracking `origin/main`, with `HEAD` detached at a pull request's head
- **THEN** the merge target resolves to `origin/main`

#### Scenario: origin/HEAD still wins

- **WHEN** `origin/HEAD` points at `origin/trunk` and `origin/main` also exists
- **THEN** the merge target resolves to `origin/trunk`
