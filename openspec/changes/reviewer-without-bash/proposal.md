# Proposal

## Why

The `convention-review` agent is promised read-only, and today that promise rests on `hooks/gate-reviewer-bash.sh` predicting, from the command text, what the host's shell will run. Three rounds of hardening (`reviewer-allowlist-hardening`, `reviewer-lane-cwd`, `harden-review-locks`) each found a new family of bypass: punctuation the lexer lumps (`git status;(touch pwned)`, `|& sh`), a quoted operator that splits a segment so a shim segment goes unchecked (`git diff --no-index ';' gates rules --output=pwned`), shell expansion inside a flag (`--ou${x}tput=`, `--{output=p,stat}`, #398), a `..` through a symlink in the lane path (#399), and zsh-only syntax (`&|`, `=(…)`, `*(e:…:)`), since the host's Bash tool runs the user's shell, which is zsh here. The last round, `harden-review-locks`, is on `main`: it denies `$` and brace expansion and dot components in the lane path, and its own design (D10) records the family it left open, a `#` mid-word that `shlex` reads as a comment and bash does not (`git status -- x#y; touch pwned` is judged as `git status -- x` and runs `touch pwned`), accepted until this change. A denylist over a shell grammar it does not own will keep losing. The reviewer needs a shell for only six reads (`git diff`, `git show`, `git log`, `git status`, `gates rules`, `gates tests show`), and every one of them can be produced before dispatch by whoever dispatches it.

This passes the rejection test as "makes a stated guarantee enforceable": the reviewer's read-only claim becomes a property of its tool list, not of a parser. It authors no artifact and binds no stack command.

## What Changes

- **The reviewer has no Bash tool.** `agents/convention-review.md` declares `tools: Read, Grep, Glob`. It reads one file, the review brief, plus the lane's files for context, and runs nothing.
- **New `gates review brief`.** `gates review brief [<change>] [--task <N.M>] [--scope authored] [--preflight]` writes, under the current worktree's `.gatedloop/out/review/`, one markdown file holding everything the reviewer used to fetch with Bash: the lane, the tree it was written on, what `gates rules` prints, the text of every applicable rule, the authoring state `gates tests show` prints (and its `--diff`), the held-tests directory, and the unstaged and staged diffs. It prints the file's absolute path. Git runs with `--no-ext-diff --no-textconv`, so building the brief runs no configured diff program.
- **Every dispatcher writes the brief and passes its path.** `skills/tdd-apply/SKILL.md` (task gate, authored-set review, inline fallback), `agents/tdd-implementer.md`, `commands/orchestrator.md` (authored-set review after a re-author) and `commands/propose.md` (preflight authored-set review) run `gates review brief` after staging and name the file in the dispatch as `brief: <path>`, which replaces the `lane: <path>` line (the brief carries the lane).
- **A verdict is not recorded over a stale brief.** `gates review record` refuses, writing nothing, when the brief for the same change and scope exists and names a tree other than the staged tree being recorded.
- **The reviewer Bash hook denies everything.** `hooks/gate-reviewer-bash.sh` stays registered and now denies every `Bash` call from the `convention-review` agent, with no parsing, as defence in depth should the tool come back. Its allowlist matcher (`reviewer_command_allowed` and its helpers, including `harden-review-locks`' `_brace_expandable`, its `$`/brace check, its lane-path dot-component check and `_is_worktree_of`'s entry scan, and the `reviewer-bash` mode of `hooks/_gate_match.py`) is deleted.
- **Evals.** The two review cases (`evals/review-clean-diff`, `evals/review-cites-stack-agnostic-prompts`) tell the session to write the brief first and pass its path.
- **Docs.** README.md, SETUP.md, AUTOMATION.md and CLAUDE.md describe the brief and the shell-less reviewer in place of the allowlist.
- **BREAKING** for any adopter-written flow that dispatches `convention-review` without a brief: the reviewer can no longer run `git diff` itself, so it reports that it has no brief and gives no verdict. Every shipped dispatcher is updated.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `review-provenance`: the read-only-command-set requirement and the lane-reads requirement are replaced by "the reviewer has no shell" and "the reviewer reads only its brief and its lane"; the two requirements `harden-review-locks` added about the allowlist ("A reviewer command carries no shell expansion", "A lane path has no dot component and names a live worktree") are removed; the dispatch requirement names the brief; the verdict-line requirement's could-not-complete case is an unreadable or missing brief; added requirements define the brief, its refusals and the stale-brief refusal.

## Impact

- `agents/convention-review.md`: frontmatter and body.
- `bin/gates`: new `review brief` subcommand; `cmd_review`'s `record` branch gains the stale-brief check; `cmd_rules`'s rule-id selection is factored into a helper both use.
- `hooks/gate-reviewer-bash.sh` (deny-all), `hooks/_gate_match.py` (reviewer section removed).
- `skills/tdd-apply/SKILL.md`, `agents/tdd-implementer.md`, `commands/orchestrator.md`, `commands/propose.md`.
- `evals/review-clean-diff/case.yaml`, `evals/review-cites-stack-agnostic-prompts/case.yaml`.
- Tests: new `tests/test_review_brief.py`, `tests/test_review_brief_stale.py`; rewritten, each declared under `rewrites:`, every module that pins the allowlist: `tests/test_gate_reviewer_bash.py`, `tests/test_reviewer_exec_flags.py`, `tests/test_reviewer_lane.py` (from earlier changes) and `tests/test_reviewer_shell_expansion.py`, `tests/test_reviewer_lane_paths.py`, `tests/test_reviewer_denial_limits.py`, `tests/test_reviewer_comment_char.py` (from `harden-review-locks`), plus `tests/test_convention_review_frontmatter.py`; `tests/_reviewer_hook.py` (the shared hook driver) unchanged; `tests/contract.json` regenerated for the new public subcommand. See design.md D7.
- README.md, SETUP.md, AUTOMATION.md, CLAUDE.md.
- `harden-review-locks` was implemented and archived first (#436, `openspec/changes/archive/2026-12-23-harden-review-locks/`). This change deletes its reviewer-hook hardening (tasks 1.1 to 1.5) with the rest of the allowlist and leaves its other parts untouched: the NUL-separated path reads in `bin/gates` (group 2) and the gate matchers' tokenizer, which its task 4.1 restored to `main`'s. See design.md "Interactions".
- Closes #398 and #399 by removal, and the `#` residual `harden-review-locks` D10 accepted.
