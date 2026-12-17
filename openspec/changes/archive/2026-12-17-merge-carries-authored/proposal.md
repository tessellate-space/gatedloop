# Proposal: the merge carries its own change's authored files

## Why

`gates merge` (`local-squash-merge`) cannot land an implementation change from an agent
session (issue #371). Step 3 commits the squash. The git-layer `pre-commit` hook is active
whenever `CLAUDECODE` is set, and it runs `gates tests check`. On the detached target no
change branch is checked out, so plan-preflight D8 refuses every staged
`.gatedloop/authored/**` path. Those are exactly the held tests and `NO-TESTS` markers the
squash brings, and every implementation change has at least one. The merge halts and
records a halt. Since 0.14.0, no agent-run local merge carrying an `authored/` path has
landed; those that landed were committed from a human terminal.

D8 exists for plan branches and stray commits (#322). The merge of a change is the one
place where held files legitimately arrive on a branch that names no change. The fix makes
a guarantee enforceable, so it passes the rejection test as **ours**: the loop's own merge
must be able to finish without anyone bypassing the hook.

## What Changes

- `gates tests check`, when no change branch is checked out, allows staged paths under
  `.gatedloop/authored/<change>/` only while a `gates merge` of `<change>` is in progress
  in that checkout, as `gates merge`'s own merge-state record shows. Each staged held
  file's content must also equal that file on the change's branch.
- The check still refuses every other staged `authored/` path, naming each one. That
  covers another change's paths during a merge, any path with no merge in progress, a
  path whose content differs from the branch, and any path while a stale merge record is
  left behind by a dead process.
- `gates merge` writes nothing new and never sets a bypass. The allowance is derived from
  state it already keeps.
- SETUP.md's description of the off-branch refusal names the exception.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `plan-preflight`: the requirement "Held tests are never committed off a change branch"
  gains one exception: the in-progress `gates merge` of that same change, carrying that
  change's files unchanged.

## Impact

- `bin/gates`: the `change is None` branch of `_tests_check`. It reads the merge-state
  file `_merge_preconditions` already writes (`.git/gatedloop/merge-state`).
- Both commit hooks reach the fix unchanged, because both already call `gates tests check`.
  No hook script changes.
- `tests/`: a new module drives `gates merge` end to end with the git hook installed and
  `CLAUDECODE` set, plus focused cases for the refusals that must survive.
- `SETUP.md`: one sentence in the authored-tests lock paragraph.
- Pull-request mode is unaffected, because the forge commits the squash and no local hook
  runs. #298 (the lock judging a squashed change) stays separate. Step 1 already proves the
  lock on the change's head.
