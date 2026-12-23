# Design

## Context

See proposal.md for why. Today `agents/convention-review.md` declares `tools: Bash, Read, Grep`, and `hooks/gate-reviewer-bash.sh` (a `PreToolUse` hook on `Bash`, registered in `hooks/hooks.json`) pipes each of the reviewer's commands to `hooks/_gate_match.py reviewer-bash`, whose `reviewer_command_allowed(command, cwd)` lexes the text with `shlex` and allows only `git diff|show|log|status`, `gates rules` and `gates tests show`, optionally after a `cd <worktree> && ` lane prefix (`reviewer-lane-cwd` D2). `harden-review-locks` (archived 2026-12-23) added to it: a word holding `$` (other than exactly `${CLAUDE_PLUGIN_ROOT}/bin/gates`) or a brace bash could expand (`_brace_expandable`) is denied, a lane path with a `.` or `..` component is denied, and `_is_worktree_of` skips `prunable` and `bare` entries; the denial message names those limits. The reviewer uses Bash for exactly:

- per-task mode: `git diff`, `git diff --staged`, `gates rules`, and `gates tests show` when the change has a handoff;
- authored-set mode: `gates tests show <change>`, `gates rules`, `gates tests show <change> --diff` when a task declares a rewrite;
- preflight (authored-set mode inside a plan loop): the same two `gates tests show` calls with `--preflight`.

Every other read (the rules-doc, `rules/loop-rules.md`, a changed file, the held tests, spec scenarios) already goes through the Read tool. The `SubagentStop` hook `hooks/record-review-provenance.sh` records the reviewer's stop and verdict against the tree of the payload's `cwd`; `gates review record` binds the dispatcher's verdict to that row by tree (`review-verdict-binding` D3).

`harden-review-locks` landed first, by the maintainer's choice, and its design D10 records the bypass it left open for this change to close: `shlex` reads a `#` mid-word as a comment where bash does not, so `git status -- x#y; touch pwned` is judged as `git status -- x`.

## Goals / Non-Goals

**Goals:** the reviewer cannot write or execute anything because it has no tool that can; it reads the same information it reads today; every shipped dispatcher supplies it; a verdict is never recorded over information of another tree.

**Non-Goals:**
- Changing how provenance resolves its repository. The `SubagentStop` payload's `cwd` is still the top-level session's; a nested implementer's reviewer still stops "in" the session's worktree. That is the existing #366 follow-up, unchanged here (see Open Questions).
- Hardening any other agent's Bash (`plan-review`, `schema-review`, `test-author`, `merge-runner`). Each has its own reasons for a shell; this change is about the one agent whose whole job is reading.
- Truncating or summarising a large diff. The reviewer reads the brief in parts with the Read tool's offset and limit, as it reads any long file.
- Checking a preflight brief's tree at record time. A preflight verdict is recorded with `gates plan record`, and the preflight store is outside the tree.

## Decisions

**D1. The reviewer's tools are `Read, Grep, Glob`.** No Bash, Write, Edit or Agent. Read-only is then a property of the tool list the host enforces, with no grammar to predict. `Glob` is added because without a shell the reviewer can no longer list the held-tests directory; it lists `<held-tests dir>/**`. Rejected: keeping Bash and replacing the shlex matcher with a stricter one (a fourth round of the same contest; the host's shell is the user's shell, and zsh, bash and dash parse differently); a restricted shell wrapper (still a shell); an MCP server exposing the six reads (a new runtime dependency and server to ship, against `self-contained-plugin` in spirit, for what one file does).

**D2. `gates review brief` writes the brief; the dispatcher runs it.** The command is `gates review brief [<change>] [--task <N.M>] [--scope authored] [--preflight]`. `<change>` resolves as `gates review record --change` does (`_resolve_change_name(root, given)`), so on a change branch it may be omitted. It writes one file and prints its absolute path as its only stdout line. The dispatcher is already standing in the lane (it staged the tree being reviewed there), so the brief is computed from the right working directory with no lane argument and no worktree check. This answers `reviewer-lane-cwd` D3's objection to a shim-mediated read: that read was to run from the reviewer's cwd and needed a `--lane` and a worktree check, and left `gates rules` and `gates tests show` reading the wrong cwd; here every read is the dispatcher's, in its own cwd. Rejected: pasting the diff and rules into the dispatch prompt (the dispatcher's context then carries the diff and rules for the rest of its run, the token driver field issue #13 measured); a `--lane` flag (the dispatcher has no need of one).

**Path.** `.gatedloop/out/review/<change>/<label>.md` when a change resolves, `.gatedloop/out/review/<label>.md` when none does (a plain diff review on the target, as the review evals run). `<label>` is `diff` (no `--task`, no `--scope`), `task-<N.M>` (`--task`), `authored` (`--scope authored`) or `authored-preflight` (`--scope authored --preflight`). The directory is created through `_ensure_out_dir`, so it is self-ignoring and writing the brief never changes `git write-tree`. A second run overwrites.

**Content.** The file is, in this order (every heading literal; a section that does not apply is omitted, heading included):

```
# Convention review brief
change: <change, or (none)>
scope: <diff | task <N.M> | authored | authored preflight>
lane: <absolute repository root the command ran in>
tree: <git write-tree of the index>

## Applicable rules
<exactly what `gates rules` prints in this worktree>

## Rule text
### <id>
<the section body>
...

## Authored tests
<exactly what `gates tests show <change>` prints; `gates tests show <change> --preflight` under --preflight>

## Rewrite diffs
<exactly what `gates tests show <change> --diff` prints; with --preflight under --preflight>

## Held tests
<absolute path: <root>/.gatedloop/authored/<change>/, or under --preflight <preflight store>/authored/>

## Unstaged diff
<git diff --no-color --no-ext-diff --no-textconv, or the line (empty)>

## Staged diff
<git diff --staged --no-color --no-ext-diff --no-textconv, or the line (empty)>
```

`## Rule text` holds, for each id `_applicable_rule_ids` returns that is id-shaped (no space, at most 60 characters, the test `gates validate` already uses) and is not built in, its section from `conventions.rules-doc` (via `_rule_sections_text`), then each of `BUILTIN_RULE_IDS` from `rules/loop-rules.md`; an inline-prose entry is already printed verbatim under `## Applicable rules` and gets no section. `## Authored tests` appears in a `diff` or `task` brief only when a change resolves and `_tests_show_doc(m, root, change)["handoff"]` is true, and always in an `authored` brief. `## Rewrite diffs` and `## Held tests` appear only in an `authored` brief. `## Unstaged diff` and `## Staged diff` appear only in a `diff` or `task` brief. The `gates rules` and `gates tests show` text is captured by calling `cmd_rules` and `_tests_show` in-process with `contextlib.redirect_stdout`, so the brief can never disagree with what those commands print.

**Refusals** (exit 1, a `gatedloop:` message on stderr, no file written): `--preflight` without `--scope authored`; `--task` together with `--scope authored`; `--task` or `--scope authored` with no change resolving; an `authored` brief without `--preflight` whose change has no handoff (`_tests_show_doc(...)["handoff"]` false); an `authored preflight` brief whose preflight store (`_preflight_store(root, change)`) does not exist; `_builtin_rules_error()` not `None`; a declared rules-doc that cannot be read while an id-shaped rule-id needs it; an id-shaped rule-id with no `### <id>` section; `_write_tree(root)` returning `None`; a `git diff` exiting non-zero. Each refusal is checked before the file is opened.

**D3. `gates review record` refuses over a stale brief.** The brief introduces a window the reviewer's own `git diff` did not have: the dispatcher can stage after writing the brief, the reviewer judges the old diff, and the provenance row and the record both name the new tree. So `gates review record`, after resolving the change and computing `tree` and before reading provenance, computes the same label (`authored` for `--scope authored`, `task-<N.M>` for `--task`, `diff` otherwise) and, when `.gatedloop/out/review/<change>/<label>.md` exists, reads its `tree:` line; a missing line or a different tree refuses: exit 1, nothing written, the message `gatedloop: refusing to record a <verdict> review: the review brief <path> was written on tree <brief tree or (none)>, but the staged tree is <tree>. Run \`gates review brief\` again, re-dispatch the review on the new brief, and record its verdict. Nothing was written.` No brief, no check: every existing caller that records without a brief behaves exactly as before, which keeps the existing review tests unchanged. Rejected: requiring a brief for every record (it would break every adopter-written and test caller for no added guarantee: a reviewer dispatched without a brief has nothing to read and gives no verdict anyway); checking in the provenance hook (its payload carries no brief).

**D4. The hook denies every reviewer Bash call; its matcher is deleted.** `hooks/gate-reviewer-bash.sh` keeps its registration and its `agent_type` filter (`convention-review` or `gatedloop:convention-review`), and for those exits 2 with `gatedloop: the convention-review agent has no shell — it reads the brief its dispatcher wrote with \`gates review brief\`, and the lane's files with Read, Grep and Glob. This Bash call is denied.`; every other agent exits 0 as today. It no longer calls `_gate_match.py`. A deny-all has nothing to predict, so it is real defence in depth: should a host ignore `tools:`, or a later edit put Bash back, every call is still refused. In `hooks/_gate_match.py` the reviewer section is deleted (`REVIEWER_ALLOWED`, `_REVIEWER_GIT`, `_REVIEWER_SHIM`, `_REVIEWER_FORBIDDEN_FLAGS`, `_reviewer_flag_forbidden`, `_is_worktree_of`, `_brace_expandable`, `_lexer_tokens`, `reviewer_command_allowed`, the comment block above them, and the `reviewer-bash` branch of `main`), with `import os` and `import subprocess`, which nothing else uses. The gate matchers' code above the section (`_split_simple_commands`, `_split_segment`, `_is_redirection_operator`, `match()`) is untouched. Rejected: deleting the hook too (it costs nothing and is the only check that does not trust the frontmatter); keeping the allowlist as defence in depth (it would be unreachable code that still has to be maintained and still has the open bypasses).

**D5. The dispatch line is `brief: <path>`, replacing `lane: <path>`.** The brief's own `lane:` line carries the lane. Each dispatcher, after staging, runs the brief command in its worktree and names the path:
- `skills/tdd-apply/SKILL.md` 5f (and step 6's summary of it): `gates review brief --task <N.M>`; 4b step 2: `gates review brief <change-name> --scope authored`; the inline fallback (no nested subagents) reads the same brief instead of running `gates rules` and `git diff`.
- `agents/tdd-implementer.md`: the same as 5f, and its inline fallback likewise.
- `commands/orchestrator.md` step 4, after a re-author: `gates review brief <change> --scope authored`, run in the lane's worktree.
- `commands/propose.md` 5e: `gates review brief <name> --scope authored --preflight`, in the planner's worktree.
`commands/planner.md` defers to `/gatedloop:propose` and needs no edit. After a findings round, the dispatcher restages and runs the brief command again before re-dispatching; D3 refuses the record otherwise.

**D6. The reviewer prompt.** `agents/convention-review.md` replaces its "Lane" section with a "Brief" section: read the file the dispatch names as `brief: <path>` first (in parts when long); its `lane:` line is the worktree, and every other path is read as `<lane>/<path>`; with no `brief:` line, or a brief that cannot be read, say so and write no verdict line. The scope-discipline steps become: 1. the brief's diff sections are the only source of what changed; 2. its `## Applicable rules` and `## Rule text` are the only rules; 3. read a changed file only for context. The "Authored tests at the task gate" section reads `## Authored tests` from the brief. Authored-set mode reads `## Authored tests`, `## Applicable rules`, `## Rule text` (using only `gatedloop.test-quality` and the rules tagged `Applies to: tests`), the held files under `## Held tests` (found with Glob) and `## Rewrite diffs`. The preflight paragraph says the brief was written with `--preflight` and its held-tests directory is the store's. Every mention of running a command is removed. The frontmatter description replaces its "Read-only, enforced by `hooks/gate-reviewer-bash.sh`, which allows it only …;" clause with "Read-only by construction: it has no shell (tools Read, Grep and Glob; `hooks/gate-reviewer-bash.sh` denies any Bash call), and reads the review brief its dispatcher writes with `gates review brief`;", and its "Its brief names the worktree to review as `lane: <absolute path>`." sentence with "Its dispatch names the brief as `brief: <absolute path>`.". The verdict-line rules and the output format are unchanged.

**D7. Tests.** The shim gets two new modules (`tests/test_review_brief.py` for the command, `tests/test_review_brief_stale.py` for D3). Every module that pins the allowlist is rewritten, not deleted, and declared under `rewrites:` on the task that changes the hook (task 2.1), so each keeps pinning what it pinned, now as a denial, and the bypass families it records stay on record as closed. They all call the hook through `tests/_reviewer_hook.py`'s `call` (added by `harden-review-locks`, unchanged here):
- `tests/test_gate_reviewer_bash.py` (review-provenance, reviewer-allowlist-hardening): every formerly allowed read, in both agent spellings, is denied with the new reason; other agents and a call with no `agent_type` pass; the `hooks.json` registration stays; the matcher's `reviewer-bash` mode is gone.
- `tests/test_reviewer_exec_flags.py` (reviewer-allowlist-hardening): the flag cases, allowed or denied before, are all denied now.
- `tests/test_reviewer_lane.py` (reviewer-lane-cwd): a lane-prefixed read into a real sibling worktree is denied.
- `tests/test_reviewer_shell_expansion.py` (harden-review-locks 1.1, 1.5): every command of its denied and allowed lists, alone and behind its lane prefix, is denied; its other-agents case is kept.
- `tests/test_reviewer_lane_paths.py` (harden-review-locks 1.2): the same fixture (symlink, prunable and bare entries); every command, including the formerly allowed plain lane paths, is denied.
- `tests/test_reviewer_denial_limits.py` (harden-review-locks 1.3): it pinned that the denial names the allowlist's limits; it now pins that the denial names no allowlist (no `Allowed:`, no `brace list`, no `cd path`), since there is none to name.
- `tests/test_reviewer_comment_char.py` (harden-review-locks 1.6, 4.1): its leading-comment and formerly allowed `#` cases are all denied, and it gains the residual D10 accepted, `git status -- x#y; touch pwned`, now denied.

`tests/test_gate_match_comments.py` (harden-review-locks 4.1) pins `match()` for the gate kinds, not the reviewer, and passes unchanged, as do `tests/test_gate_match.py`, `tests/test_gate_match_switch.py`, `tests/test_hook_matching_integration.py` and `tests/test_hooks_python_floor.py`. `tests/test_convention_review_frontmatter.py` is rewritten for D1 and D6. `tests/contract.json` is regenerated: `review brief` is a new **public** subcommand (it is the supported way to dispatch the reviewer from an adopter's own flow), and nothing else in the contract moves.

**D8. Evals.** Both review cases change only their prompt: "In this repository, run `gates review brief` and dispatch the `gatedloop:convention-review` agent with the line `brief: <the path it printed>`." followed by the case's existing remaining sentences. Graders are unchanged, so the cases still grade the outcome (the cited rule-id, the verdict line). The fixture is on `main` with no change branch, which the `diff` label without a change serves (D2).

## Risks / Trade-offs

[An adopter-written flow dispatches the reviewer without a brief] → The reviewer says it has no brief and gives no verdict; the dispatcher's existing re-dispatch-then-halt rule turns that into an `environment` halt naming the cause. The proposal marks this BREAKING and SETUP documents the brief.
[A very large diff makes a large brief] → No worse than the reviewer's own `git diff` output today, which also landed in its context; the Read tool pages it.
[The dispatcher forgets to re-run the brief after a fix] → D3 refuses the record and names the remedy.
[A reviewer reads a file outside its lane] → Read-only, so a wrong verdict at worst, as `reviewer-lane-cwd` D3 accepted; the prompt bounds it to the lane.
[The deny-all hook fires for a host that maps another agent's type to `convention-review`] → Same filter as today; no change in who it applies to.

## Migration Plan

Ships in one release with every shipped dispatcher updated. An installed older reviewer prompt with a newer shim, or the reverse, is not a supported mix: hook and prompt changes take effect in a new session, as for every hook change. Rollback is reverting the change; no ledger field, manifest key or exit code changes.

## Interactions

`harden-review-locks` was implemented and merged first (#436), the order the maintainer chose; this plan was re-based on that `main`. Of what it shipped:
- **Deleted here**, as part of the allowlist (D4): its reviewer-hook hardening, tasks 1.1, 1.2 and 1.5 (`_brace_expandable`, the `$`/brace loop in `reviewer_command_allowed`, the lane path's `.`/`..` test, `_is_worktree_of`'s entry scan) and task 1.3's denial text. Its two added `review-provenance` requirements ("A reviewer command carries no shell expansion", "A lane path has no dot component and names a live worktree") are REMOVED in this change's delta, and its four reviewer test modules are rewritten (D7). Its README, SETUP and AUTOMATION wording (task 1.4) is replaced by task 4.1's.
- **Untouched**: its group 2, the NUL-separated path reads in `bin/gates` (`_nul_paths`, `_tests_check`'s off-branch held-test check, `_working_set_files`, `_merge_base_diff`, `_staged_diff_paths`, `_merged_diff_for_confirm`), with their `plan-preflight` and `gate-binding` requirements and their tests; its task 4.1's restoration of the gate matchers' tokenizer and `match()` to `main`'s, with `tests/test_gate_match_comments.py`; and the shared hook driver `tests/_reviewer_hook.py`.
- Its tasks 1.6 (D8) and 3.1 (D9) were removed by its own task 4.1 (D10) before it merged, so nothing of them is on `main`.

Two approved, unimplemented changes touch files this plan edits. `record-judgements` edits `agents/convention-review.md`'s Output section (a finding-line format whose sentence names "the id `gates rules` names") and `cmd_review`'s record path; `sync-attempt-charging` adds a kind to `hooks/_gate_match.py`'s `match()` and edits `skills/tdd-apply/SKILL.md` and `agents/tdd-implementer.md`. None edits a passage this plan replaces, but whichever lands first moves a file the other names, and `gates plan check reviewer-without-bash --against <target>` reports that as drift before the handoff. If `record-judgements` lands first, task 2.2's reviewer prompt must also reword its finding-line sentence to "the id the brief's `## Applicable rules` lists", since task 2.2's test forbids `` `gates rules` `` in the body; that is an amendment through a plan PR, not a decision for the implementer.

## Open Questions

- Whether provenance should later read the lane from the brief path the reviewer's transcript shows it reading (`<lane>/.gatedloop/out/review/...`), fixing the nested-reviewer cwd follow-up without trusting free text. Deferrable: it changes provenance only, not this change's specs or tasks.
