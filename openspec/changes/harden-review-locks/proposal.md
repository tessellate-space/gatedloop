# Proposal

## Why

Three locks judge a command's or a path's text where the thing that acts on it sees something else, so each can be walked around:

- **#398.** The `convention-review` agent's Bash hook (`hooks/gate-reviewer-bash.sh`, through `reviewer_command_allowed` in `hooks/_gate_match.py`) checks the forbidden flags `--output`, `--ext-diff` and `--textconv` on the token as written. Bash expands the token first, so `git diff --ou${x}tput=/p` and `git diff $'--output=/p'` pass the hook and write a file, and the same route reaches `--ext-diff`. Brace expansion is the same hole with no `$` at all: `git diff --{output=/p,stat}` is allowed today and expands to `--output=/p --stat`. The read-only reviewer can write.
- **#399.** The lane prefix `cd <worktree> && ` that `reviewer-lane-cwd` added is resolved with `realpath` (symlinks first, then `..`), while bash `cd` collapses `..` textually. With a symlink into a worktree subdirectory, `cd <link>/.. && ./bin/gates rules` is allowed and runs a `gates` outside any worktree. The same check also counts `prunable` and `bare` entries of `git worktree list --porcelain` as worktrees the reviewer may enter.
- **#400.** `gates tests check`'s off-branch backstop (plan-preflight D8) reads staged paths with `git diff --cached --name-only`, without `-z`. Git C-quotes a path holding a non-ASCII byte, a `"`, a backslash or a control character (`"\.gatedloop/authored/x/1.1/tests/t\303\251st.py.authored"`), so the `.gatedloop/authored/` prefix test misses it and the held test is committed on a plan branch or the target unrefused. An audit of the other path readers in `bin/gates` finds the same defect where it matters: the changed-file sets that select hot surfaces and their `live-check` probes, scope `ci`, `unit` and `confirm`, read quoted paths, so a non-ASCII file under a surface's glob leaves that surface cold and its blocking `live-check` skipped (reproduced: `gates run live-check` exits 0 with "no live-check for the hot surfaces" for `src/é.py`, and 3 for `src/a.py`).

This passes the rejection test as "makes a stated guarantee enforceable": the reviewer is read-only, a reviewer lane is a worktree of the repository, held tests never leave their change branch, and surface matching only errs hot. It authors no artifact and binds no stack command.

## What Changes

- **No shell expansion in a reviewer command.** The reviewer hook denies a command when any token contains `$`, except a token that is exactly `${CLAUDE_PLUGIN_ROOT}/bin/gates`, and when any token holds a brace list that bash would expand (`{` … `,` or `..` … `}`). `@{u}`, `HEAD@{1}` and other braces without a comma or `..` stay allowed. Amended after a security review of the implementation: a nested brace (`{@{0},--output=p}`) slipped past the first pattern, so the rule is now that every `{` must open a git ref form `@{…}` whose contents hold no `{`, `,` or `..`; and `#` is read as an ordinary character, as bash reads it mid-word, so `git status -- x#y; touch p` no longer hides its second command from the hook. A second review found that the shared tokenizer's new reading of `#` regressed the commit, merge, archive, branch and scaffold gates (a trailing `# --help` made `git commit -m x # --help` unmatched), so the gate matchers cut each simple command at a word that begins with `#`, as bash and `main` do, while the reviewer keeps judging every word.
- **No `.` or `..` in the lane path.** The lane prefix is denied when its path has a `.` or `..` component. A `git worktree list --porcelain` entry marked `prunable` or `bare` is no longer a worktree the reviewer may enter.
- **The denial names the new limits.** The hook's stderr adds "no $ expansion except ${CLAUDE_PLUGIN_ROOT}/bin/gates, no {a,b} brace list, no . or .. component in the cd path".
- **Git paths are read NUL-separated.** `bin/gates` reads with `-z` and splits on NUL in the off-branch held-test check, the working set (`gates surfaces`, `gates rules`, `unit` scoping), the merge-base diff (the change-level set `live-check` selects on), the staged diff (`ci` scoping) and the merged diff (`confirm` scoping). Every other `--name-only`, `--name-status`, `ls-files` and `ls-tree` reader is left as it is, for the reasons the design's audit records.
- **Docs.** README.md, SETUP.md and AUTOMATION.md say the reviewer's commands carry no shell expansion and its lane path no dot component.
- Unchanged: the six allowed reads, the denied flags, the shim spellings, the lane rule itself, `git -C` denied, every message other than the reviewer denial, and every exit code.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `review-provenance`: three added requirements, that a reviewer command carries no shell expansion, that a `#` in it hides nothing, and that a lane path has no dot component and names a live, non-bare worktree.
- `plan-preflight`: an added requirement, that the off-branch held-test refusal holds whatever characters a held path contains.
- `loop-enforcement`: an added requirement, that a comment in a gated command never feeds the matcher's help-drop or flag parsing.
- `gate-binding`: an added requirement, that the changed-file sets that select surfaces and scope gates name every path exactly as git stores it.

## Impact

- `hooks/_gate_match.py`: `reviewer_command_allowed`, `_is_worktree_of`, and `match()` with a new `_drop_comment_words` helper (D9).
- `hooks/gate-reviewer-bash.sh`: the denial message.
- `bin/gates`: a new `_nul_paths` helper; `_tests_check`, `_working_set_files`, `_merge_base_diff`, `_staged_diff_paths`, `_merged_diff_for_confirm`.
- `hooks/_gate_match.py`'s shared tokenizer `_split_segment` also reads `#` as an ordinary character (D8), so every gate matcher built on it does too; amended (D9) so the gate matchers still read a word that begins with `#` as the end of its simple command, as `main` did, and a trailing comment never feeds their help-drop or flag parsing.
- Tests: a shared helper `tests/_reviewer_hook.py`; new `tests/test_reviewer_shell_expansion.py`, `tests/test_reviewer_lane_paths.py`, `tests/test_held_path_quoting.py`, `tests/test_changed_paths_quoting.py`, `tests/test_reviewer_comment_char.py`, `tests/test_gate_match_comments.py`. Task 1.5 rewrites `tests/test_reviewer_shell_expansion.py` (added by task 1.1) to add the nested-brace cases; no test that predates this change is rewritten.
- README.md, SETUP.md, AUTOMATION.md.
- No `gates` subcommand, flag, manifest key, ledger field or exit code changes; `tests/contract.json` is unaffected.
- Fixes #398, #399, #400.
