# Design

## Context

See proposal.md for the three defects. The code they live in:

- `hooks/_gate_match.py` `reviewer_command_allowed(command, cwd)` lexes with `shlex.shlex(command, posix=True, punctuation_chars=True)` and `whitespace_split = True` (`_lexer_tokens`), which removes quotes and backslash escapes but leaves `$`, `{` and `}` in the word. It already denies `` ` ``, `$(`, `<(`, `>(`, a newline and any redirection, and for the lane path any of `$ ~ * ? [`. `_reviewer_flag_forbidden` judges each word after `git <sub>` by its text. `_is_worktree_of(path, cwd)` compares `os.path.realpath(path)` with the `realpath` of each `worktree <path>` line of `git -C <cwd> worktree list --porcelain`, ignoring the rest of each entry.
- `hooks/gate-reviewer-bash.sh` prints the denial as one double-quoted `echo` to stderr and exits 2.
- `bin/gates` runs git with `text=True` and splits `--name-only` output on newlines in the readers listed under D5.

In-flight work in the same files: `reviewer-lane-cwd` (complete, not yet archived) MODIFIES the review-provenance requirement "The reviewer cannot run commands outside a read-only set"; this change ADDS requirements instead, so the two deltas never touch the same block. `openspec-2-compat` edits `hooks/_gate_match.py` outside the reviewer section. `sync-attempt-charging` calls `_staged_diff_paths(root)`; its signature and return shape are unchanged here. Whichever lands second rebases textually.

## Goals / Non-Goals

**Goals:** a reviewer command is judged on the text bash will run; a lane path is judged on the directory bash will enter; every changed-file set that a lock or a surface selection reads holds plain paths.

**Non-Goals:** glob characters (`* ? [`) and `~` in a reviewer's non-`cd` words (D2); the approval hash's `ls-tree` reader and the other readers D5 leaves alone; `git diff --name-status` readers; any change to what the reviewer may run when no expansion is involved.

## Decisions

### D1. Deny `$` in any word, except the one shim spelling

In `reviewer_command_allowed`, after the redirection check and before `_split_simple_commands`, deny when any word of `_lexer_tokens(command)` contains `$` and is not exactly `${CLAUDE_PLUGIN_ROOT}/bin/gates`. Every form of expansion bash starts with `$` (`$x`, `${x}`, `$'…'` ANSI-C quoting, `$"…"` locale quoting, `$((…))`, `$(…)`), so one character covers them all, including in a word that is not a flag: `git diff $x` could expand to a flag too. The lexer drops single quotes, so `'$x'` (which bash would not expand) is denied as well; a reviewer has no reason to pass a literal `$`, and denying it costs nothing. The exception is compared against the whole word, so `${CLAUDE_PLUGIN_ROOT}/bin/gates` is accepted wherever it appears (as an argument it is a harmless path); `_REVIEWER_SHIM` still decides whether it is the program.

Alternative rejected: expanding the word in Python and checking the result. The hook does not have the reviewer's environment, and a second shell parser is a second place to be wrong.

### D2. Deny a brace list; leave globs and `~`

Bash brace expansion runs before every other expansion and needs no `$`: `--{output=/p,stat}` becomes `--output=/p --stat`. Deny when any word matches `\{[^{}]*(,|\.\.)[^{}]*\}` (a `{`, then a `,` or `..`, then a `}`, with no brace between). That is a superset of what bash expands (bash also skips a quoted brace, which the lexer can no longer tell), so it only errs toward denial. `@{u}`, `HEAD@{1}` and `@{-1}` hold no `,` or `..` between their braces and stay allowed; `@{u}..HEAD` is not matched because `[^{}]*` cannot cross the `}`.

Globs and `~` stay allowed in non-`cd` words. Pathname expansion replaces a word only with names of files that already exist in the working directory; producing `--output=x` needs a file of that name to be present, and the reviewer's own Bash cannot create one. Reviewers legitimately pass pathspecs such as `-- 'docs/*.md'`. `~` expands to a home path, never to a flag. Recording this boundary here is the point: a later change that finds a way to plant such a file reopens it.

**Amendment (task 1.5).** A security review of the implementation found the pattern defeated by nesting: it needs a brace-free run on each side of the comma, so `{@{0},--output=out.txt}` (bash: `@{0} --output=out.txt`), `{HEAD@{0},--ext-diff}` and `{--output=/tmp/p{x},HEAD}` match nothing and pass, and bash writes the file. Matching bash's nesting is a second parser; the rule is turned around instead, to name the one brace form a reviewer needs and deny every other. `_BRACE_LIST` is replaced by `_brace_expandable(word)`, which is true when the word has a `{` not immediately preceded by `@`, or an `@{` whose contents (the text up to the next `}`, or to the end of the word when there is none) contain `{`, `,` or `..`:

```python
def _brace_expandable(word: str) -> bool:
    """Whether bash could brace-expand `word`: any `{` that does not open a git
    ref form `@{...}`, or an `@{...}` holding `{`, `,` or `..`
    (harden-review-locks D2's amendment). A superset, so it errs toward denial."""
    for i, c in enumerate(word):
        if c != "{":
            continue
        if i == 0 or word[i - 1] != "@":
            return True
        end = word.find("}", i + 1)
        inner = word[i + 1:] if end == -1 else word[i + 1:end]
        if "{" in inner or "," in inner or ".." in inner:
            return True
    return False
```

`@{u}`, `@{0}`, `@{-1}`, `HEAD@{1}` and `@{u}..HEAD` stay allowed. `HEAD@{1,2}` and `@{0..2}` are now denied (bash does expand them), and so is `@{@{0},x}`, whose first `@{` holds a `{`. A lone `{` that bash would leave alone (`git log {x}`) is denied too; no reviewer read needs one. `import re` goes with the pattern, its only use. The denial message's "no {a,b} brace list" and the docs' wording still describe the limit a reviewer meets and are not changed.

### D3. No `.` or `..` component in the lane path

Deny the lane prefix when `"." in path.split("/")` or `".." in path.split("/")`, checked with the existing `$ ~ * ? [` test and before `_is_worktree_of`. Bash `cd` (without `-P`) collapses `..` against the text, `realpath` against the filesystem; with no dot component the two agree. A trailing `/` and a repeated `/` produce empty components and stay allowed, as both resolutions agree on them. Alternative rejected: resolving the path textually with `os.path.normpath` before `realpath` and comparing both. It is longer and still judges a spelling nobody needs; a brief names its lane as `git rev-parse --show-toplevel` prints it, which has no dot component.

### D4. Read porcelain entries whole; skip `prunable` and `bare`

`_is_worktree_of` splits `git worktree list --porcelain` stdout into entries on blank lines (`out.stdout.split("\n\n")`), and for each entry takes its lines; an entry counts only when it has a line starting `worktree `, no line equal to `bare`, and no line equal to `prunable` or starting `prunable `. The comparison of `realpath`s is unchanged. A prunable entry names a directory that is gone (any `cd` there would fail, or land in a directory that is no longer the worktree); a bare entry names a repository with no working tree, where `gates rules` would read no manifest of the lane.

### D5. A `_nul_paths` helper and `-z` on five readers

Add to `bin/gates`, directly above `_working_set_files`:

```python
def _nul_paths(text: str) -> list[str]:
    """The paths of a git `-z` listing, in order: NUL-separated, never quoted."""
    return [p for p in text.split("\0") if p]
```

With `-z`, git neither quotes nor escapes a path, and terminates each with NUL. The shim already decodes git output as text in the locale's encoding, which under the 3.15 floor is UTF-8 by default, so a `-z` path is the same `str` as the file's name on disk. Five readers change, each adding `-z` and replacing its newline split with `_nul_paths(<stdout>)`; every other line stays:

| Reader | Command after the change | Why it matters |
|---|---|---|
| `_tests_check` (the `change is None` branch) | `git diff --cached --name-only -z --diff-filter=d` | the held-test lock (#400) |
| `_working_set_files` | `git diff --name-only -z HEAD`, `git diff --name-only -z --staged`, `git ls-files -z --others --exclude-standard` | `gates surfaces`, `gates rules`, `unit` scoping, the working half of the change-level set |
| `_merge_base_diff` | `git diff --name-only -z <merge-base>..HEAD` | the branch half of the change-level set: which `live-check` probes run |
| `_staged_diff_paths` | `git diff --cached --name-only -z` | `ci` scoping |
| `_merged_diff_for_confirm` | `git diff --name-only -z <tip> HEAD` | `confirm` scoping |

The audit of the other readers, and why each is left alone:

- `_approval_sha_ref` and `_BatchPlanReader` (`ls-tree -r`): they hash plan artifacts into the approval sha. Changing how they read paths changes the sha of any plan with a quoted artifact path and must change both readers together; a plan artifact path is OpenSpec's own (`proposal.md`, `specs/<capability>/spec.md`, kebab-case), so no such plan exists. Left for a change of its own if one ever does.
- `_ledger_rows_at` and `_acceptance_rows_for` (`ls-tree -r --name-only` under the ledger prefixes): they read `.gatedloop/runs/<change>.jsonl`, named by a kebab-case change name.
- `_active_changes_at` (`ls-tree -d --name-only`): change directory names, kebab-case.
- `_merge_integrate`'s conflict list and emptiness check, step 6's emptiness check, and `_record_merged_plan`'s file count: display, emptiness or a count, never a path match.
- `_push_merge_row` (the `git diff --name-only <named> <sha>` that accepts a named commit when every path between is a ledger or planning path): a quoted path matches neither test, so it refuses the base, the safe direction.
- `_brief_acceptance_titles` (`ls-files`): a quoted acceptance file is not read, so its scenarios are reported missing, which fails loud rather than passing.
- `--name-status` readers (staleness, dirty paths, plan drift): out of the issue's scope; their quoted path is reported, not used to pass a lock.

### D6. The denial message

`hooks/gate-reviewer-bash.sh`'s `echo` becomes, as printed:

`gatedloop: the convention-review agent is read-only — this command is denied. Allowed: git diff, git show, git log, git status, gates rules, gates tests show (the shim as gates, ./bin/gates or ${CLAUDE_PLUGIN_ROOT}/bin/gates; to read another worktree of this repository, prefix the reads with cd <absolute worktree path> &&; any flags except --output, --ext-diff and --textconv; no redirection, no substitution, no $ expansion except ${CLAUDE_PLUGIN_ROOT}/bin/gates, no {a,b} brace list, no . or .. component in the cd path, no global git option such as -C or -c).`

In the script's double-quoted string each `$` is written `\$`, as the existing `\${CLAUDE_PLUGIN_ROOT}` already is.

### D7. Tests drive the real hook and the real shim

Hook tests send `hooks/gate-reviewer-bash.sh` a `PreToolUse` payload on stdin with `CLAUDE_PLUGIN_ROOT` set to this repository and `GIT_*` stripped, through one shared helper, `tests/_reviewer_hook.py` (added by task 1.1), so the three new hook test modules do not each carry a copy; `tests/test_gate_reviewer_bash.py` and `tests/test_reviewer_lane.py` keep their own and are not rewritten. The denial message is pinned by one golden phrase, the whole added clause, in one test; the behaviour behind each limit is pinned by the allow/deny tests, not by the wording. Shim tests build real repositories, set `core.quotePath true` in each (a developer's global config may set it false, which would hide the defect), set `CLAUDECODE` explicitly, and run `bin/gates` as a subprocess; only `_merged_diff_for_confirm`, which runs inside `gates merge` after a squash, is called directly, through the module loader `tests/_plan_fixture.py` uses.

### D8. `#` is an ordinary character to the tokenizer

**Superseded by D10.** Task 1.6 implemented this decision; task 4.1 removes it. The text below is kept as the record of what was decided and why it was reversed.

`shlex` starts a comment at `#` anywhere it reads one; bash only at the start of a word. So `git status -- x#y; touch pwned` lexes as `git status -- x` and is allowed, while bash runs `touch pwned`; `git log -1 x# --output=/tmp/p` hides a forbidden flag and `git diff x#${y}` a `$`. Set `lexer.commenters = ""` on every `shlex` lexer in `hooks/_gate_match.py`, which are three: `_split_segment` (behind `_split_simple_commands`), `_lexer_tokens`, and the redirection scan at the top of `reviewer_command_allowed`. A `#` is then part of the word it is in. A `#` that starts a word (a real bash comment) becomes a word of its own: a command that starts with it has program `#` and is denied, and one after an allowed read (`git status # ; touch pwned`) is judged on every word after it, so it errs toward denial. Bash would not run those words; the reviewer has no reason to write a comment.

`_split_segment` is shared by every gate matcher (commit, merge, archive, scaffold), so they read `#` the same way: a commented-out command's words become visible to them, which errs toward matching, the safe direction for a gate. Their existing tests pass unchanged. Alternative rejected: a reviewer-only tokenizer. Two lexers that disagree about `#` would be the same defect one layer down.

**Superseded in part by D9.** The claim that the gate matchers only err toward matching was wrong: a word after a comment also feeds their help-drop and their flag and ref parsing, which errs toward *not* matching (`git commit -m x # --help` is dropped as a help request). D9 restores the matchers' reading of a comment; the tokenizer itself stays as D8 sets it.

### D9. A comment word ends the simple command for the gate matchers

**Superseded by D10.** Task 3.1 implemented this decision; task 4.1 removes it. The text below is kept as the record.

D8's tokenizer is right for the reviewer and wrong for the gate matchers that share it. With `#` an ordinary character, the words of a trailing comment reach `match()`: its help-drop discards a simple command holding `--help` or `-h` anywhere, and its flag and ref parsers read every word. On the implementation branch after task 1.6 these are unmatched, so the hook lets them through, while `main` matches them as bash runs them: `git commit -m x # --help`, `git merge x # -h`, `openspec archive foo # --help`, `git checkout -b foo # -h`, `openspec new change foo # --help`. `git merge # --abort` is read with the ref `#` (bash runs `git merge` with no ref), and `git merge x # --abort` as a sequencer step with no ref (bash merges `x`).

The fix lives in `match()` alone, never in the shared tokenizer, so the reviewer keeps D8 exactly. Add to `hooks/_gate_match.py`, directly above `def match(`:

```python
def _drop_comment_words(commands: list[list[str]]) -> list[list[str]]:
    """Each simple command cut at its first word that begins with `#`, as bash
    reads a comment, and the commands left empty dropped (harden-review-locks D9).
    The reviewer never calls this: it judges every word (D8)."""
    kept: list[list[str]] = []
    for c in commands:
        for i, tok in enumerate(c):
            if tok.startswith("#"):
                c = c[:i]
                break
        if c:
            kept.append(c)
    return kept
```

In `match()`, call it on the result of `_split_simple_commands` before the help-drop, so `commands = _drop_comment_words(commands)` is the line directly above `commands = [c for c in commands if not _HELP_FLAGS.intersection(c)]`. The fallback path (`_fallback_match`, taken when tokenizing fails) is unchanged.

What it does, case by case:

- A word that begins with `#` (`#`, `#x`) is a comment, as bash reads an unquoted `#` at the start of a word; it and every later word of that simple command are dropped. The five commands above match with the same extras as on `main`; `git merge # --abort` is a merge whose ref cannot be parsed (`ref_parse: failed`), and `git merge x # --abort` merges `x`, both as on `main`.
- A `#` inside a word is ordinary, as in bash and as D8 made it: `git checkout -b foo#bar` names the branch `foo#bar` (on `main`, `foo`).
- The cut stops at the end of the simple command. Bash's comment runs to the end of the line, so `git status # ; git commit -m y` runs no commit, but the matcher still sees `git commit -m y` and matches it. That errs toward matching, the safe direction for a gate; `main` did not match it.
- The tokenizer has dropped quotes by now, so a quoted word that begins with `#` (`git commit -m '#412 fix'`) is cut too. Cutting removes words: for commit and scaffold the guarded words come first and still match; a branch or change name beginning with `#` is never a change directory, so `check-implement` and the archive gate lose nothing they act on; a merge ref beginning with `#` becomes an unparsed ref, which the merge hook already refuses. And a `--help` after such a word no longer drops the command, so the error is again toward matching.

Alternative rejected: a quote-aware scan of the raw text for comment starts. It would tell `'#x'` from `#x`, but it is a second shell parser (D1's objection), and the token rule errs only toward matching.

### D10. The shared tokenizer returns to `main`'s reading of `#` (supersedes D8 and D9)

An independent differential review of the implementation branch against `origin/main` found that D8, even with D9's repair, makes the gate matchers (git-commit, git-merge, openspec-archive, implement-branch, openspec-scaffold) miss or misread commands `main` matches, in the safe-for-the-attacker direction:

- `git -C /r commit -m x # it's done`: with `#` ordinary, the apostrophe in the comment opens an unterminated quote, the tokenizer raises, and `_fallback_match` does not match it. `main` matches it.
- `git -C '#dir' commit -m x`: D9 cuts the quoted word `#dir` as a comment (quotes are gone by then), so the commit is unmatched. `main` matches it.
- `git checkout '#x' -b foo`: cut the same way, unmatched. `main` matches it with the branch `foo`.
- `git merge x '#x'`: cut to `git merge x`, read as a clean single ref `x`. `main` reads two refs and reports `ref_parse: failed`, which the merge hook refuses.

D9's token rule cannot tell a quoted `#` from a comment, and D8's tokenizer cannot survive a quote inside a comment; fixing both is a quote-aware second shell parser, which D1 and D9 already rejected. So the tokenization returns exactly to `main`'s: the three `lexer.commenters = ""` lines task 1.6 added (in `_split_segment`, in `_lexer_tokens`, and in the redirection scan at the top of `reviewer_command_allowed`) are removed, and `_drop_comment_words` and its call in `match()` (task 3.1) are removed. `shlex`'s default comment handling then applies on every lexer in `hooks/_gate_match.py`, as on `main`: a `#` anywhere outside quotes starts a comment that runs to the end of the text.

After task 4.1, `hooks/_gate_match.py` differs from `origin/main` only by tasks 1.1, 1.2 and 1.5 (`_brace_expandable`, the `$`/brace denial in `reviewer_command_allowed`, the lane path's dot components and `_is_worktree_of`'s entry scan). The gate matchers' results are `main`'s on every command; the rewritten `tests/test_gate_match_comments.py` pins that, with the expected values observed by loading `origin/main`'s `hooks/_gate_match.py` in-process and calling `match()`.

The reviewer bypass D8 closed is reopened and accepted: see Risks. Alternative rejected: keeping D8 for the reviewer only, through a second lexer. D8 already rejected two lexers that disagree about `#`, and the reviewer's Bash access is itself being removed by `reviewer-without-bash`, which closes the whole family rather than one spelling of it.

## Risks / Trade-offs

- [A reviewer prompt that passes a literal `$`] → none of the shipped prompts do (the shim spelling is the exception); a denied reviewer command ends with no verdict, which the loop already handles.
- [The brace pattern denies a quoted `'{a,b}'`] → errs toward denial, by D2; no reviewer read needs one.
- [`-z` and a non-UTF-8 locale] → the 3.15 floor runs in UTF-8 mode unless an adopter forces it off; the same decoding already applies to every other git read in the shim.
- [Collision with `reviewer-lane-cwd`'s unarchived delta] → this change only ADDS requirements to `review-provenance`.
- [A `#` hides the rest of a reviewer command (accepted, D10)] → with `main`'s tokenizer, `shlex` reads a `#` mid-word as a comment where bash does not, so `git status -- x#y; touch pwned` is judged as `git status -- x` and allowed while bash runs `touch pwned`; `git log -1 x# --output=/tmp/p` hides a forbidden flag and `git diff x#${y}` a `$` the same way. This is open on `main` today and stays open after this change. It is one family of a general weakness, a hook that judges a command by re-parsing shell text, and the other families (any construct where `shlex` and bash disagree) remain too. The separate change `reviewer-without-bash` (planned for 0.17) removes Bash from the `convention-review` agent, which closes every such family at once; until it lands, the other locks (D1 to D4) still hold for every command whose text has no `#`.
