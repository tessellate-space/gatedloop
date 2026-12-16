# Proposal

## Why

Issue #368. A nested subagent starts in the top-level session's working directory, not in the worktree of the lane that dispatched it. The `convention-review` agent's Bash hook (`hooks/gate-reviewer-bash.sh`) allows only bare `git diff`, `git show`, `git log`, `git status`, `gates rules` and `gates tests show`, and refuses a `cd` prefix and global git options such as `-C`. So a reviewer dispatched for any lane other than the one the top-level session stands in cannot read that lane's staged diff: it judges a diff pasted into its prompt, judges the wrong worktree, or gives no verdict. With N parallel lanes at most one lane gets real reviews, which limits a project to one implementation lane.

This passes the rejection test as "makes a stated guarantee enforceable": the guarantee is that every task's convention review reads that task's staged diff, and the read-only allowlist keeps holding while it does. It authors nothing and names no stack command.

## What Changes

- **The reviewer may name its lane.** The reviewer hook allows a command that begins `cd <path> && ` followed by allowed reads, when `<path>` is a literal absolute path that resolves to a worktree of the same repository as the hook's working directory (one of the paths `git worktree list` prints there). Everything after the prefix is held to the existing allowlist: the six reads, the denied flags, no redirection or substitution, no global git option. A `cd` anywhere else, a `cd` joined by any operator other than `&&`, a relative, `~` or variable path, and a path that is not a worktree of this repository are denied.
- **The denial says how to read a lane.** The hook's stderr keeps naming the six commands, the denied flags and the shim spellings, and adds the `cd <absolute worktree path> && ` form.
- **The reviewer reads the lane its brief names.** `agents/convention-review.md`: when the brief carries `lane: <absolute path>`, every Bash command is prefixed with `cd <lane> && `, every relative path it reads (the rules-doc, a changed file, the holding area) is resolved against the lane, and it reads no other worktree. A prefixed command that is denied ends the review with no verdict.
- **Every dispatcher names the lane.** `skills/tdd-apply/SKILL.md` (the task gate and the authored-set review), `agents/tdd-implementer.md`, `commands/orchestrator.md` (the authored-set review after a re-author) and `commands/propose.md` (the preflight's authored-set review) put `lane: <the worktree's top-level path>` in every `convention-review` brief.
- **Docs.** README.md, SETUP.md and AUTOMATION.md say the reviewer may read a named worktree of the same repository and nothing else.
- Unchanged: `git -C` stays denied, the allowed command set, the denied flags and the shim spellings stay as `reviewer-allowlist-hardening` left them, and the `review-provenance` row is still written by the `SubagentStop` hook from the host's payload (issue #366, the wrong-ledger provenance row, is a separate change).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `review-provenance`: the reviewer's read-only allowlist accepts a `cd` prefix naming a worktree of the same repository, and every dispatcher names the lane's worktree in the review brief.

## Impact

- `hooks/_gate_match.py`: `reviewer_command_allowed` takes the hook's working directory and accepts the lane prefix; the `reviewer-bash` mode passes the input's `cwd`.
- `hooks/gate-reviewer-bash.sh`: the denial message.
- `agents/convention-review.md`, `skills/tdd-apply/SKILL.md`, `agents/tdd-implementer.md`, `commands/orchestrator.md`, `commands/propose.md`: the lane in the brief and how the reviewer uses it.
- `tests/test_reviewer_lane.py` (new); `tests/test_gate_reviewer_bash.py` is not rewritten.
- README.md, SETUP.md, AUTOMATION.md.
- No `bin/gates` subcommand, flag, manifest key or ledger field changes; `tests/contract.json` is unaffected.
