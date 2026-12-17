# Design

## Context

See proposal.md, Why. The pieces involved, as they stand at 0.15.0:

- `_merge_preconditions` (step 0) writes `<git-dir>/gatedloop/merge-state` as JSON with
  `change`, `position`, `target`, `pid` (the `gates merge` process) and `ts`. `_merge_run`
  unlinks it in a `finally`, so it exists exactly while a merge of that change runs in that
  checkout. A process killed outright leaves it behind; `_merge_recover` already treats a
  leftover as a hint, never as proof.
- `_merge_integrate` (step 2) detaches onto the target's tip and runs
  `git merge --squash refs/heads/<change>`. `_merge_commit` then runs a plain `git commit`.
  That commit fires the git-layer `pre-commit` hook (`templates/git-hooks/pre-commit`),
  which runs `gates discipline check-commit`, then `gates tests check`.
- `_tests_check` with no resolvable change (the `change is None` branch, plan-preflight D8)
  lists staged, non-deleted paths under `_state_rel(root, "authored") + "/"` and refuses
  any.
- The hook runs as a descendant of the `gates merge` process: `gates merge` starts
  `git commit`, which starts the hook, which starts `gates tests check`.

## Goals / Non-Goals

**Goals:**
- The step-3 squash commit of `<change>` passes the git hook in an agent session, carrying
  `authored/<change>/` paths.
- Every refusal D8 makes today survives, and the exception cannot be used to carry another
  change's files or altered content.

**Non-Goals:**
- No hook script changes. The fix lives in `gates tests check`, which both hooks call.
- No lock judgement of the squash (#298). Step 1 has already proved the lock on the
  change's head. The exception only stops D8 from refusing what that proof covered.
- No change to pull-request mode, where the forge commits the squash.

## Decisions

### D1: The allowance is derived from the merge-state record, not from an environment variable

The issue offers an environment variable that `gates merge` sets for its commit. That
variable is a bypass anyone can type: `GATEDLOOP_MERGING=x git commit` from a plan branch
would carry held files past D8. The merge-state record is already written and removed by
`gates merge` itself. The exception holds only when all of these are true:

1. `<git-dir>/gatedloop/merge-state` (`_merge_state_path(root)`) exists and parses, and
   names `change`.
2. Its `pid` is a running process (`os.kill(pid, 0)` raises no `ProcessLookupError`;
   `PermissionError` counts as running). A leftover from a killed merge therefore grants
   nothing.
3. HEAD is detached (`_current_branch(root) is None`), as it is during steps 2 to 6. A plan
   branch or `main` checked out never qualifies, even while a merge record exists.
4. Every staged `authored/` path is under `authored/<change>/`.
5. For each such path, the staged blob (`git rev-parse :<path>`) equals the blob at
   `refs/heads/<change>:<path>`.

When any condition fails, the verdict is today's refusal, naming the paths that do not
qualify. With condition 4 or 5, those are the offending paths. With 1 to 3, they are all
the held paths. An unreadable record is condition 1 failing, which means a refusal and
never a pass (fail-loud-gates).

*Alternative considered:* "the staged tree equals the squash `gates merge` just proved"
(the issue's second option). The proved squash has no stored tree id before the commit,
and storing one adds state for no gain over condition 5. Condition 5 binds the content
just as tightly, per path, to what step 1 proved.

### D2: A new helper, called only from the D8 branch

`_merge_carries_authored(root, held) -> list[str]` returns the subset of `held` that is
**not** allowed: all of `held` when conditions 1 to 3 fail, otherwise the paths failing 4
or 5. The D8 branch replaces `held` with that result before its existing refusal. When the
result is empty, it prints one line naming the merge
(`gatedloop: tests check — carried by the merge of '<change>' (<n> held path(s))`) and
exits 0. The refusal's wording is unchanged, so existing tests keep their assertions.

### D3: Proven end to end, through the real hook

The red test drives the real `gates merge` in a throwaway repository with a bare remote,
the real hook installed by `gates hook install --commit-only`, and `CLAUDECODE=1`. The
`_merge_fixture.MergeRepo` already does this for `test_merge_usage_row_staged.py`. The
change branch carries a held file and a `NO-TESTS` marker under
`.gatedloop/authored/<CHANGE>/`. The refusals in D1 get their own cases, which drive
`gates tests check` against a hand-made merge-state record on a detached HEAD. The live
`pid` is the test process; the dead one is a reaped child's pid.

## Risks / Trade-offs

- [The pid is reused after a crash, so a stale record looks live] → Conditions 3 to 5
  still hold. The worst case is committing, on a detached HEAD, files byte-identical to the
  change branch's, which is what the merge would have committed anyway.
- [An agent writes a merge-state record by hand] → It still needs a detached HEAD, the
  record's process alive, and content equal to the change branch. That carries nothing the
  branch does not already hold, onto a commit no branch points at. This is no wider than
  what `git commit --no-verify` already allows, which the tool hook polices separately.
- [The merge runs in a linked worktree] → `_merge_state_path` resolves through
  `git rev-parse --git-dir`, per worktree, and the hook runs in the same worktree as the
  commit. Both sides read the same file.
