#!/usr/bin/env python3
# This file must parse and run on Python 3.9 (python-floor D4): the hooks run it under
# any `python3`, and a machine with no interpreter at the shim's floor must still have its
# guarded commands matched, then denied by the shim, never let through ungated.
"""Shared command matcher for Bash `PreToolUse` gate hooks (design D1-D3 of
`harden-hook-matching`). One entry point answers "does this hook's command
input contain a guarded invocation, and what are its arguments?" for all of
`hooks/gate-commit.sh`, `hooks/gate-merge.sh`, `hooks/gate-archive.sh`,
`hooks/gate-implement.sh`, and `hooks/gate-scaffold.sh` -- replacing five
ad-hoc `case "$cmd" in *"..."*)` substring patterns with one tested matcher.

The guarded verb is matched as the SUBCOMMAND TOKEN of its program, in
command position, per simple command -- never by raw substring containment.
A hyphenated sibling subcommand (`merge-base`, `merge-tree`, `merge-file`)
does not match; a guarded phrase inside a quoted argument can never sit in
command position after tokenizing. Compound commands (`&&`, `||`, `;`, `|`,
`&`) are split into simple commands and each is examined on its own.

Three classes of token are never arguments (design D1 of `hook-correctness`):
a redirection and its target (`2>&1`, `> out`, `<in`, `&>log`), anything in a
heredoc body (data, not commands -- lines after its terminator are commands
again), and a whole simple command that asks for help (`--help`/`-h`).

If the command string cannot be tokenized (unbalanced quotes), the matcher
falls back to the previous, generous substring behavior -- a parse failure
must never become a silent bypass (design D3): it still fires, and argument
extraction falls back to a best-effort whitespace split.

CLI usage (from a hook script):

    eval "$(printf '%s' "$input" | python3 "${HOOK_DIR}/_gate_match.py" git-merge)"
    # sets: matched=0|1, hook_cwd=<cwd>, and per-kind extras (change=...,
    # branch=..., ref=<merge source ref, git-merge only>)

Kinds: git-commit, git-merge, openspec-archive (`openspec archive` and an
archive move: `mv`/`git mv` of a change into `changes/archive/`), implement-branch,
openspec-scaffold.

Stdlib only (`zero-dep-shim`); private, underscore-named helper -- not a
`gates` subcommand (precedent: `hooks/_session_brief.py`).
"""
from __future__ import annotations

import json
import os
import posixpath
import shlex
import subprocess
import sys
from pathlib import PurePosixPath

OPERATOR_TOKENS = {"&&", "||", ";", "|", "&"}
_HELP_FLAGS = {"--help", "-h"}

# Global git flags that consume a separate following token as their value
# (design D2 item 3).
_GIT_GLOBAL_FLAGS_WITH_VALUE = {
    "-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path",
}
# Global git flags that never take a value.
_GIT_GLOBAL_FLAGS_NO_VALUE = {
    "-p", "--paginate", "--no-pager", "--no-replace-objects", "--bare",
    "--literal-pathspecs",
}
# Wrappers/assignments skipped before locating the program token (design D2
# item 1). `env`'s own leading assignments are skipped too.
_WRAPPERS = {"command", "env", "nohup", "time"}

# The kinds this matcher understands, and what their OLD ad-hoc substring
# pattern fired on -- the conservative fallback floor (design D3), verbatim.
_FALLBACK_SUBSTRINGS = {
    "git-commit": ("git commit",),
    "git-merge": ("git merge",),
    "openspec-archive": ("openspec archive",),
    "implement-branch": ("git checkout -b", "git switch -c"),
    "openspec-scaffold": ("openspec new change",),
}


_HEREDOC_WORD_END = set(" \t\n;&|<>()")


def _heredoc_word(command: str, j: int) -> tuple[str, int]:
    """The delimiter word of a heredoc opener starting at `command[j]` (just
    past `<<`/`<<-` and any blanks), with shell quoting removed, and the
    index just past it."""
    word: list[str] = []
    n = len(command)
    while j < n and command[j] not in _HEREDOC_WORD_END:
        c = command[j]
        if c in ("'", '"'):
            close = command.find(c, j + 1)
            if close == -1:
                return "".join(word) + command[j + 1:], n
            word.append(command[j + 1:close])
            j = close + 1
            continue
        if c == "\\" and j + 1 < n:
            word.append(command[j + 1])
            j += 2
            continue
        word.append(c)
        j += 1
    return "".join(word), j


def _heredoc_segments(command: str) -> list[str]:
    """`command` with every heredoc BODY removed (hook-correctness D1): the
    lines after a `<<WORD` / `<<-WORD` / `<<'WORD'` opener, up to and
    including the terminator line, are data and never scanned. Returns the
    remaining text split at every unquoted newline -- a newline outside
    quotes ends a command in the shell, a boundary the tokenizer (which
    treats a newline as a blank) would otherwise lose, so a command on the
    line after a heredoc's terminator is matched on its own. Quote-aware: a
    `<<` or a newline inside quotes opens or ends nothing."""
    segments: list[str] = []
    start = 0
    pending: list[tuple[str, bool]] = []
    quote: str | None = None
    i, n = 0, len(command)
    while i < n:
        c = command[i]
        if quote == "'":
            if c == "'":
                quote = None
            i += 1
            continue
        if c == "\\" and i + 1 < n:
            i += 2
            continue
        if quote == '"':
            if c == '"':
                quote = None
            i += 1
            continue
        if c in ("'", '"'):
            quote = c
            i += 1
            continue
        if command.startswith("<<", i) and not command.startswith("<<<", i):
            j = i + 2
            strip_tabs = j < n and command[j] == "-"
            if strip_tabs:
                j += 1
            while j < n and command[j] in " \t":
                j += 1
            word, j = _heredoc_word(command, j)
            if word:
                pending.append((word, strip_tabs))
            i = j
            continue
        if c == "\n":
            segments.append(command[start:i])
            pos = i + 1
            for word, strip_tabs in pending:
                while pos < n:
                    nl = command.find("\n", pos)
                    line = command[pos:] if nl == -1 else command[pos:nl]
                    pos = n if nl == -1 else nl + 1
                    if (line.lstrip("\t") if strip_tabs else line) == word:
                        break
            pending = []
            start = pos
            i = pos
            continue
        i += 1
    segments.append(command[start:])
    return segments


def _split_simple_commands(command: str) -> list[list[str]] | None:
    """Tokenize `command`, splitting into simple commands on the shell
    operator tokens. Heredoc bodies are removed first (hook-correctness D1).
    Returns `None` if the string can't be tokenized (design D3 -- the caller
    falls back to substring matching)."""
    commands: list[list[str]] = []
    for segment in _heredoc_segments(command):
        split = _split_segment(segment)
        if split is None:
            return None
        commands.extend(split)
    return commands


def _split_segment(command: str) -> list[list[str]] | None:
    if not command.strip():
        return []
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.commenters = ""
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return None

    commands: list[list[str]] = []
    current: list[str] = []
    skip_target = False
    for tok in tokens:
        if tok in OPERATOR_TOKENS:
            if current:
                commands.append(current)
            current = []
            skip_target = False
        elif skip_target:
            skip_target = False
        elif _is_redirection_operator(tok):
            # hook-correctness D1: a redirection and its target are never
            # arguments. `shlex` splits `2>&1` into `2`, `>&`, `1` -- a bare
            # fd number immediately before the operator belongs to it.
            if current and current[-1].isdigit():
                current.pop()
            skip_target = True
        else:
            current.append(tok)
    if current:
        commands.append(current)
    return commands


def _is_redirection_operator(tok: str) -> bool:
    """A punctuation token that redirects (`>`, `>>`, `>&`, `<`, `&>`, `>|`,
    `<<`, `<<<`, ...) -- as `shlex`'s `punctuation_chars` splits it off its
    fd and target (design D1's two token patterns, at shlex's granularity)."""
    return bool(tok) and all(c in "<>&|" for c in tok) and any(c in "<>" for c in tok)


def _is_assignment(tok: str) -> bool:
    if "=" not in tok:
        return False
    name = tok.split("=", 1)[0]
    return bool(name) and (name[0].isalpha() or name[0] == "_") and all(
        c.isalnum() or c == "_" for c in name
    )


def _basename(prog: str) -> str:
    return prog.rsplit("/", 1)[-1]


def _prog_and_rest(tokens: list[str]) -> tuple[str | None, list[str]]:
    """Skip leading assignments and wrappers, then return `(basename(prog),
    remaining tokens)` -- or `(None, [])` if nothing is left."""
    i, n = 0, len(tokens)
    while i < n:
        tok = tokens[i]
        if _is_assignment(tok):
            i += 1
            continue
        if tok in _WRAPPERS:
            i += 1
            if tok == "env":
                while i < n and _is_assignment(tokens[i]):
                    i += 1
            continue
        break
    if i >= n:
        return None, []
    return _basename(tokens[i]), tokens[i + 1:]


def _skip_git_global_flags(tokens: list[str]) -> list[str]:
    """Skip git global flags before the subcommand token (design D2 item 3).
    An unrecognized `-x` flag is skipped on its own -- conservatively never
    consuming a following token as its value (design Risks) -- so the next
    token is always the next subcommand candidate."""
    i, n = 0, len(tokens)
    while i < n:
        tok = tokens[i]
        if not tok.startswith("-"):
            break
        if tok.startswith("--") and "=" in tok:
            i += 1
            continue
        if tok in _GIT_GLOBAL_FLAGS_WITH_VALUE:
            i += 2
            continue
        if tok in _GIT_GLOBAL_FLAGS_NO_VALUE:
            i += 1
            continue
        i += 1  # unrecognized flag: skip only itself
    return tokens[i:]


def _match_git_subcommand(tokens: list[str], want: str) -> list[str] | None:
    """If this simple command invokes `git` (by basename) with subcommand
    token `want` (after skipping global flags), return the remaining tokens;
    else `None`."""
    prog, rest = _prog_and_rest(tokens)
    if prog != "git":
        return None
    rest = _skip_git_global_flags(rest)
    if not rest or rest[0] != want:
        return None
    return rest[1:]


def _match_openspec_tokens(tokens: list[str], want: list[str]) -> list[str] | None:
    """If this simple command invokes `openspec` (by basename) followed
    immediately by the consecutive tokens in `want`, return the remaining
    tokens; else `None`."""
    prog, rest = _prog_and_rest(tokens)
    if prog != "openspec":
        return None
    if rest[:len(want)] != want:
        return None
    return rest[len(want):]


def _cd_prefix(commands: list[list[str]]) -> str:
    """The directory a `cd` chain leaves the next command in, relative to
    where the chain started (openspec-2-compat D4). An absolute `cd` target
    replaces the prefix and a relative one is joined onto it; a `cd` that is
    not a plain one-argument path (`cd`, `cd -`, `cd ~/x`, `cd $X`) resets it
    to `""`, since where it lands cannot be read from the text."""
    prefix = ""
    for tokens in commands:
        toks = list(tokens)
        while toks and toks[0] == "(":
            toks = toks[1:]
        if not toks or toks[0] != "cd":
            continue
        if (len(toks) == 2 and toks[1] != "-"
                and not toks[1].startswith(("~", "$"))):
            target = toks[1]
            prefix = target if target.startswith("/") else posixpath.join(prefix, target)
        else:
            prefix = ""
    return prefix


def _match_archive_move(tokens: list[str], cwd: str = "") -> tuple[str, str] | None:
    """If this simple command moves a change directory into the archive
    (`mv` or `git mv`), return `(change name, resolved source)`; else `None`
    (openspec-2-compat D4: upstream's archive skill runs such an `mv`).
    `-t`/`--target-directory` name the destination; other flags are dropped.
    The first positional is the source, resolved against `cwd` (the prefix of
    a preceding `cd` chain) unless absolute; it must be a direct child of a
    `changes/` directory other than `archive`. It matches when the target or
    any later token contains `changes/archive`, is `archive`, or starts with
    `archive/` (the last two being what a `cd` chain leaves)."""
    prog, rest = _prog_and_rest(tokens)
    if prog == "git":
        rest = _skip_git_global_flags(rest)
        if not rest or rest[0] != "mv":
            return None
        rest = rest[1:]
    elif prog != "mv":
        return None
    target = None
    positionals: list[tuple[int, str]] = []
    i = 0
    while i < len(rest):
        t = rest[i]
        if t in ("-t", "--target-directory"):
            if i + 1 < len(rest):
                target = rest[i + 1]
            i += 2
            continue
        if t.startswith("--target-directory="):
            target = t.split("=", 1)[1]
        elif not t.startswith("-"):
            positionals.append((i, t))
        i += 1
    if not positionals:
        return None
    idx, first = positionals[0]
    src = first.rstrip("/")
    resolved = posixpath.normpath(
        src if (src.startswith("/") or not cwd) else posixpath.join(cwd, src))
    rp = PurePosixPath(resolved)
    if rp.parent.name != "changes" or rp.name == "archive":
        return None
    candidates = ([target] if target is not None else []) + list(rest[idx + 1:])
    for cand in candidates:
        if ("changes/archive" in cand or cand.rstrip("/") == "archive"
                or cand.startswith("archive/")):
            return rp.name, resolved
    return None


def _first_non_flag(tokens: list[str]) -> str:
    for t in tokens:
        if not t.startswith("-"):
            return t
    return ""


# `git merge` flags that consume a following token as their value (so that
# token is never mistaken for the source ref).
_MERGE_SEQUENCER_FLAGS = {"--continue", "--abort", "--quit"}

def _merge_commits(tokens: list[str]) -> str:
    """Whether one `git merge` invocation creates a commit of its own
    (loop-hardening D3): `never` (`--no-commit`, `--squash`, `--ff-only`,
    `--abort`, `--quit`), `always` (`--no-ff`, `--continue`), or `unless-ff`
    -- a bare merge, which commits unless it is a fast-forward, and only the
    repository can tell that. Paired flags are read as git reads them: the
    last of `--commit`/`--no-commit`, of `--squash`/`--no-squash`, and of
    `--ff`/`--no-ff`/`--ff-only` wins."""
    if "--abort" in tokens or "--quit" in tokens:
        return "never"
    if "--continue" in tokens:
        return "always"
    no_commit = squash = False
    ff = "--ff"
    for tok in tokens:
        if tok in ("--commit", "--no-commit"):
            no_commit = tok == "--no-commit"
        elif tok in ("--squash", "--no-squash"):
            squash = tok == "--squash"
        elif tok in ("--ff", "--no-ff", "--ff-only"):
            ff = tok
    if no_commit or squash or ff == "--ff-only":
        return "never"
    return "always" if ff == "--no-ff" else "unless-ff"


_MERGE_FLAGS_WITH_VALUE = {
    "-m", "--message", "-s", "--strategy", "-X", "--strategy-option",
    "--into-name",
}


def _merge_source_ref(tokens: list[str]) -> str:
    """The trailing non-flag argument of a `git merge` invocation (design
    D4) -- the merge source ref, e.g. `my-change` in `git merge --squash
    my-change`. Ambiguous shapes resolve to "" (no ref): zero non-flag
    arguments (`git merge --continue`) or more than one (an octopus merge --
    there is no single "the" source, and guessing one would validate against
    the wrong tree). `match` reports the latter as `ref_parse=failed`, which
    `gate-merge.sh` denies by name; a sequencer step keeps the HEAD-tree
    fallback (hook-correctness D1).
    """
    non_flags: list[str] = []
    i, n = 0, len(tokens)
    while i < n:
        tok = tokens[i]
        if tok.startswith("-"):
            if tok in _MERGE_FLAGS_WITH_VALUE:
                i += 2
                continue
            if tok.startswith("--") and "=" in tok:
                i += 1
                continue
            i += 1
            continue
        non_flags.append(tok)
        i += 1
    return non_flags[0] if len(non_flags) == 1 else ""


# friction-fixes D5: the branch a `git checkout` / `git switch` leaves HEAD on,
# when the hook can tell. Flags that create (or reset) the branch they name:
_SWITCH_CREATE_FLAGS = {"checkout": {"-b", "-B", "--orphan"},
                        "switch": {"-c", "-C", "--orphan", "--create", "--force-create"}}
_SWITCH_DETACH_FLAGS = {"--detach", "-d"}
# Global flags that point git at another repository than the shell's own.
_GIT_DIR_FLAGS = {"-C", "--git-dir", "--work-tree"}
# Commands that move the shell to another directory.
_CD_PROGRAMS = {"cd", "pushd", "popd"}


def _runs_elsewhere(tokens: list[str]) -> bool:
    """Whether this git command names another repository (`-C`, `--git-dir`,
    `--work-tree`) before its subcommand."""
    _prog, rest = _prog_and_rest(tokens)
    for tok in rest:
        if not tok.startswith("-"):
            return False
        if tok in _GIT_DIR_FLAGS or tok.split("=", 1)[0] in _GIT_DIR_FLAGS - {"-C"}:
            return True
    return False


def _switch_target(sub: str, tokens: list[str], rest: list[str]) -> str:
    """The one branch this `git checkout|switch` names, or "" when it names
    none or the hook cannot tell (D5): a detached or path checkout, more than
    one positional, `-`/`@{-N}`, or another repository."""
    if (_runs_elsewhere(tokens) or "--" in rest
            or any(t.startswith("--pathspec-from-file") for t in rest)):
        return ""
    created = ""
    positionals: list[str] = []
    i, n = 0, len(rest)
    while i < n:
        tok = rest[i]
        if tok in _SWITCH_DETACH_FLAGS and (sub == "switch" or tok == "--detach"):
            return ""
        if tok in _SWITCH_CREATE_FLAGS[sub]:
            if i + 1 >= n:
                return ""
            created = rest[i + 1]
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        positionals.append(tok)
        i += 1
    if created:
        # A start point may follow; anything more is a path list.
        return created if len(positionals) <= 1 else ""
    if len(positionals) != 1 or positionals[0] == "-" or positionals[0].startswith("@{"):
        return ""
    return positionals[0]


def _flag_value(tokens: list[str], flag: str) -> str:
    """The value of `flag` (e.g. `-b`) within this simple command's
    remaining tokens: a following token, or a glued `-bvalue` form."""
    for i, t in enumerate(tokens):
        if t == flag:
            return tokens[i + 1] if i + 1 < len(tokens) else ""
        if t.startswith(flag) and len(t) > len(flag):
            return t[len(flag):]
    return ""


def _naive_arg_after(command: str, token: str) -> str:
    """Best-effort argument extraction when tokenization has already failed
    (design D3): a plain whitespace split, no quote awareness."""
    parts = command.split()
    for i, t in enumerate(parts):
        if t == token and i + 1 < len(parts):
            return parts[i + 1].strip("'\"")
    return ""


def _fallback_match(kind: str, command: str) -> dict:
    matched = any(s in command for s in _FALLBACK_SUBSTRINGS[kind])
    result: dict = {"matched": 1 if matched else 0}
    if kind == "openspec-archive":
        result["change"] = _naive_arg_after(command, "archive") if matched else ""
    if kind == "implement-branch":
        result["branch"] = (
            (_naive_arg_after(command, "-b") or _naive_arg_after(command, "-c"))
            if matched else ""
        )
    if kind == "git-merge":
        # No quote-safe way to find "the trailing non-flag argument" once
        # tokenization has already failed -- conservatively report no ref,
        # same as an unresolvable/ambiguous ref: the caller falls back to
        # the current HEAD tree (design D3: never fail open).
        result["ref"] = ""
        result["ref_parse"] = "none"
        # Unparsable, so whether a switch precedes the merge is unknown:
        # assume one, keeping the merge gated (design D3: never fail open).
        result["switch_before"] = "1"
        result["switch_branch"] = ""
        result["merge_commits"] = "always"
    return result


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


def match(kind: str, command: str) -> dict:
    """Does `command` contain a `kind` invocation in command position, and
    what are its arguments? Returns a dict with at least `matched` (0 or 1)
    plus any kind-specific extras (`change`, `branch`)."""
    commands = _split_simple_commands(command)
    if commands is None:
        # The heredoc bodies are data even here: only the command text
        # around them is substring-scanned (hook-correctness D1).
        return _fallback_match(kind, "\n".join(_heredoc_segments(command)))
    # hook-correctness D1: a help request (`--help`/`-h`) is never the
    # guarded act -- drop those simple commands before matching.
    commands = _drop_comment_words(commands)
    commands = [c for c in commands if not _HELP_FLAGS.intersection(c)]

    if kind == "git-commit":
        matched = any(_match_git_subcommand(c, "commit") is not None for c in commands)
        return {"matched": 1 if matched else 0}

    if kind == "git-merge":
        ref = ""
        matched = False
        needs_ref = False
        switched = False
        switch_before = False
        target = ""
        landings: list[str | None] = []
        commits = "never"
        for c in commands:
            for sub in ("checkout", "switch"):
                sw = _match_git_subcommand(c, sub)
                if sw is not None:
                    switched = True
                    target = _switch_target(sub, c, sw)
            # friction-fixes D5: after a directory change the merge may run in
            # another checkout than the one switched, so the switch says
            # nothing about where it lands.
            prog, _rest = _prog_and_rest(c)
            if prog in _CD_PROGRAMS:
                target = ""
            rest = _match_git_subcommand(c, "merge")
            if rest is None:
                continue
            # The checkout the hook sees is not the one the merge runs in
            # when the same command switches branches first -- the hook must
            # not judge the merge's scope from it (hook-correctness D2).
            # friction-fixes D5: the last switch before a merge names the
            # branch it lands on, when it names exactly one.
            landings.append(target if switched else None)
            switch_before = switch_before or switched
            matched = True
            if not ref:
                ref = _merge_source_ref(rest)
            # D3: the command commits as much as its most committing merge.
            this = _merge_commits(rest)
            if this == "always" or (this == "unless-ff" and commits == "never"):
                commits = this
            # A sequencer step (`--continue`, `--abort`, `--quit`) carries no
            # incoming ref by design and keeps checking HEAD's tree; any other
            # merge must name exactly one (hook-correctness D1).
            if not _MERGE_SEQUENCER_FLAGS.intersection(rest):
                needs_ref = True
        ref_parse = "failed" if matched and needs_ref and not ref else ("ok" if ref else "none")
        # Every merge of the command must land on the same named branch; a
        # merge before any switch lands on the checkout the hook sees.
        switch_branch = landings[0] if landings and all(
            x and x == landings[0] for x in landings) else ""
        return {
            "matched": 1 if matched else 0, "ref": ref, "ref_parse": ref_parse,
            "switch_before": "1" if switch_before else "0",
            "switch_branch": switch_branch,
            "merge_commits": commits if matched else "",
        }

    if kind == "openspec-archive":
        for i, c in enumerate(commands):
            rest = _match_openspec_tokens(c, ["archive"])
            if rest is not None:
                return {"matched": 1, "change": _first_non_flag(rest)}
            moved = _match_archive_move(c, _cd_prefix(commands[:i]))
            if moved is not None:
                return {"matched": 1, "change": moved[0]}
        return {"matched": 0, "change": ""}

    if kind == "implement-branch":
        for c in commands:
            rest = _match_git_subcommand(c, "checkout")
            if rest is not None:
                branch = _flag_value(rest, "-b")
                if branch:
                    return {"matched": 1, "branch": branch}
            rest = _match_git_subcommand(c, "switch")
            if rest is not None:
                branch = _flag_value(rest, "-c")
                if branch:
                    return {"matched": 1, "branch": branch}
        return {"matched": 0, "branch": ""}

    if kind == "openspec-scaffold":
        matched = any(
            _match_openspec_tokens(c, ["new", "change"]) is not None for c in commands
        )
        return {"matched": 1 if matched else 0}

    raise ValueError(f"unknown gate-match kind '{kind}'")


# review-provenance D3: the convention-review subagent's Bash allowlist. A
# command passes only when every simple command in it is one of these reads.
REVIEWER_ALLOWED = (
    "git diff", "git show", "git log", "git status", "gates rules", "gates tests show",
)
_REVIEWER_GIT = {"diff", "show", "log", "status"}
# The shim, as the prompts spell it: bare on PATH, this repo's checkout path, or
# the plugin-root path unexpanded (the hook sees the text before the shell does).
_REVIEWER_SHIM = {"gates", "./bin/gates", "${CLAUDE_PLUGIN_ROOT}/bin/gates"}


# Long git options a reviewer's read may not carry, each with the shortest
# prefix git accepts for it: `--output` writes a file; `--ext-diff` and
# `--textconv` run a configured program. `--textconv` starts at seven so the
# harmless `--text` (and the ambiguous `--te`) stay allowed.
_REVIEWER_FORBIDDEN_FLAGS = {"--output": 4, "--ext-diff": 5, "--textconv": 7}


def _reviewer_flag_forbidden(arg: str) -> bool:
    """Whether `arg` (with or without `=value`) is a forbidden long option or an
    abbreviation git would accept for one."""
    name = arg.split("=", 1)[0]
    return any(len(name) >= shortest and full.startswith(name)
               for full, shortest in _REVIEWER_FORBIDDEN_FLAGS.items())


def _is_worktree_of(path: str, cwd: str) -> bool:
    """Whether `path` is a worktree of the repository `cwd` is in, by
    `git worktree list --porcelain`. No `cwd`, a failing git or a missing
    git all mean no."""
    if not cwd:
        return False
    try:
        out = subprocess.run(
            ["git", "-C", cwd, "worktree", "list", "--porcelain"],
            capture_output=True, text=True,
        )
    except OSError:
        return False
    if out.returncode != 0:
        return False
    want = os.path.realpath(path)
    for entry in out.stdout.split("\n\n"):
        lines = entry.splitlines()
        if "bare" in lines or "prunable" in lines \
                or any(ln.startswith("prunable ") for ln in lines):
            continue
        for line in lines:
            if line.startswith("worktree ") \
                    and os.path.realpath(line[len("worktree "):]) == want:
                return True
    return False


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


def _lexer_tokens(command: str) -> list[str]:
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.commenters = ""
    lexer.whitespace_split = True
    return list(lexer)


def reviewer_command_allowed(command: str, cwd: str = "") -> bool:
    """Whether `command` is made only of the reviewer's read commands. Anything
    the parse cannot vouch for (a newline, a redirection, a substitution, a
    leading assignment or wrapper, an unparsable string) is denied. One leading
    `cd <absolute path> &&` is accepted when the path is a worktree of the
    repository `cwd` is in (reviewer-lane-cwd D2)."""
    if not command.strip() or "\n" in command or "`" in command or "$(" in command \
            or "<(" in command or ">(" in command:
        return False
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.commenters = ""
        lexer.whitespace_split = True
        if any(_is_redirection_operator(t) for t in lexer):
            return False
    except ValueError:
        return False
    # Bash expands `$` and `{a,b}` after this parse, so a word carrying either
    # is not the word the allowlist judged (harden-review-locks D1, D2).
    for word in _lexer_tokens(command):
        if word == "${CLAUDE_PLUGIN_ROOT}/bin/gates":
            continue
        if "$" in word or _brace_expandable(word):
            return False
    simple = _split_simple_commands(command)
    if not simple:
        return False
    if simple[0][:1] == ["cd"]:
        tokens = list(_lexer_tokens(command))
        if len(tokens) < 3 or tokens[2] != "&&" or simple[0] != tokens[:2]:
            return False
        path = tokens[1]
        if not path.startswith("/") or any(c in path for c in "$~*?[") \
                or "." in path.split("/") or ".." in path.split("/"):
            return False
        if not _is_worktree_of(path, cwd):
            return False
        simple = simple[1:]
        if not simple:
            return False
    for toks in simple:
        prog = toks[0]
        if prog == "git":
            if len(toks) < 2 or toks[1] not in _REVIEWER_GIT:
                return False
            if any(_reviewer_flag_forbidden(a) for a in toks[2:]):
                return False
        elif prog in _REVIEWER_SHIM:
            if not (toks[1:2] == ["rules"] or toks[1:3] == ["tests", "show"]):
                return False
        else:
            return False
    return True


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[1] == "reviewer-bash":
        try:
            data = json.loads(sys.stdin.read())
        except Exception:
            data = {}
        command = ((data.get("tool_input") or {}).get("command")) or ""
        cwd = data.get("cwd") or ""
        print(f"allowed={1 if reviewer_command_allowed(command, cwd) else 0}")
        return 0
    if len(argv) != 2 or argv[1] not in _FALLBACK_SUBSTRINGS:
        kinds = ", ".join(sorted(_FALLBACK_SUBSTRINGS))
        print(
            f"gatedloop: _gate_match.py requires exactly one kind argument ({kinds})",
            file=sys.stderr,
        )
        return 2

    kind = argv[1]
    raw = sys.stdin.read()
    try:
        data = json.loads(raw)
    except Exception:
        data = {}
    command = ((data.get("tool_input") or {}).get("command")) or ""
    hook_cwd = data.get("cwd") or ""

    result = match(kind, command)

    lines = [f"matched={shlex.quote(str(result['matched']))}"]
    lines.append(f"hook_cwd={shlex.quote(hook_cwd)}")
    for key in ("change", "branch", "ref", "ref_parse", "switch_before", "switch_branch",
                "merge_commits"):
        if key in result:
            lines.append(f"{key}={shlex.quote(result[key])}")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
