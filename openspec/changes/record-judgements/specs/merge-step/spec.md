## MODIFIED Requirements

### Requirement: A squash conflict halts without touching the target

When the squash conflicts, `gates merge` SHALL abort the squash, restore the primary
checkout, and exit non-zero naming the conflicting paths. The target SHALL be
unchanged.

#### Scenario: The branch conflicts with the target

- **WHEN** the change branch and the target changed the same lines
- **THEN** the command exits non-zero listing the conflicting paths, the target is
  exactly as before the command, and the working tree is too, except that when it is
  on the change's branch its ledger file differs by exactly one appended `refusal` row

## ADDED Requirements

### Requirement: A halted merge's only trace in the checkout is its refusal row

Wherever this capability says a halted `gates merge` restores the checkout or leaves it
unchanged, the branch, `HEAD` and every path SHALL be as before the command, except the
change's ledger file when the checkout is on the change's branch: that file SHALL differ
by exactly one appended `refusal` row naming the step that stopped, left uncommitted.
A checkout on any other branch SHALL gain no row. A busy merge lock SHALL leave every
path as before.

#### Scenario: A red merged tree on the change's branch

- **WHEN** `gates merge x` stops at step 3 from a checkout on branch `x`
- **THEN** the branch and `HEAD` are as before, `git status` lists only
  `.gatedloop/runs/x.jsonl` as modified, and that file is its previous content plus one
  `refusal` row with `checker: "merge:3"`

#### Scenario: The checkout is on the target

- **WHEN** `gates merge x` stops from a checkout on the merge target while the change
  lives in a lane
- **THEN** that checkout's `git status` is as clean as before the command

#### Scenario: The next merge commits the row

- **WHEN** `gates merge x` runs again after a halt left a `refusal` row uncommitted
- **THEN** step 1 commits it with any other trailing ledger rows, as it does a
  live-check's row
