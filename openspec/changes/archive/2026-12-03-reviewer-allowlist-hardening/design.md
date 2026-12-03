# Design

## Context

`reviewer_command_allowed` parses a command into simple commands and passes it only when each is one of six reads. It matches git by the literal word and denies `--output` and its abbreviations; it matches the shim by `_basename(prog) == "gates"`. See proposal.md for why this is being tightened.

## Goals / Non-Goals

**Goals:** the shim program is exactly one of three spellings; no allowed git command can be told to run a program through `--ext-diff` or `--textconv`.

**Non-Goals:** git's configured defaults. `git diff` runs `diff.external` and a `.gitattributes` textconv driver with no flag at all, and the flags below are the only part the command line controls. Closing that needs `--no-ext-diff` forced onto every call or a refusal of calls without it; the issue names it as an alternative and it is left out, see Risks. Also out of scope: a deny for any other flag, and changes to which commands are allowed.

## Decisions

**D1. Not opt-in.** This hardens a guard that already ships on for every adopter; an opt-in setting would leave the hole open by default and add a manifest key for what is a correctness fix. It takes effect on the next release, with no setting and no ledger change.

**D2. The shim is `gates`, `./bin/gates` or `${CLAUDE_PLUGIN_ROOT}/bin/gates`, compared as the literal token.** The prompts use exactly these (bare in an installed plugin where `bin/` is on PATH, `./bin/gates` inside this repo, the plugin-root form in prompts that spell the path); the existing test already accepts the last, and the issue suggests bare or `./bin/gates`. The hook sees the command text before the shell expands it, so the plugin-root form is compared unexpanded. Rejected: bare and `./bin/gates` only, which would break prompts that use the plugin-root spelling; resolving the path and comparing it with the plugin root, which is more machinery than three strings and fails when the variable is unset in the hook. Accepted cost: `./bin/gates` in an adopter's checkout is whatever that checkout holds. The reviewer cannot write files (redirections and `--output` are denied), so it cannot plant one, and it is no wider than the bare name resolving through PATH.

**D3. Deny by prefix, as `--output` is.** git accepts any unambiguous prefix of a long option. `--ext-diff` is the only diff option starting `--ext`, so a name of `--ext` or longer that is a prefix of `--ext-diff` is denied. `--textconv` shares `--text` with the real `--text` option (treat files as text, harmless), so `--text` itself stays allowed and a prefix of `--textconv` of `--textc` or longer is denied. Anything shorter is ambiguous in git and fails there. The rule is one helper that takes the flag and the set of forbidden long options with their minimum prefix lengths, replacing `_reviewer_flag_writes`' one-off arithmetic; `--output` keeps its present behaviour. `--no-ext-diff` and `--no-textconv` begin `--no-`, so they are never prefixes and need no exception. The flag is checked on every allowed git command, not only `diff`, because `show` and `log -p` take both.

Tests for D3 and D4 go in a new `tests/test_reviewer_exec_flags.py` that reuses `ReviewerBashTest` from `tests/test_gate_reviewer_bash.py`, so the existing file is rewritten once, by D2's task, and no two tasks share a rewritten file.

**D4. The message names the denial.** The hook's stderr says "any flags except --output" today; it changes to name `--output`, `--ext-diff` and `--textconv`, and to say the shim is the bare name or the two plugin paths, and still names the six commands. The `convention-review` agent description is left alone: it names the six commands and the enforcing hook, which does not change, and `tests/test_convention_review_frontmatter.py` pins that clause.

## Risks / Trade-offs

[The flags are not the whole execution surface: git's configured defaults still run a program] -> Recorded as a non-goal. The threat the issue states is a configured program, and a reviewer that cannot write a config or a driver can only run one the adopter's repo already ships. Forcing `--no-ext-diff` is the follow-up if the maintainer wants it; it would turn the allowlist from a deny list into a rewrite of the call.
[A future git adds another executing flag] -> The allowlist stays a deny list for flags; a new flag needs a new entry. Accepted, as for `--output`.

## Interactions

None. `tests/test_gate_reviewer_bash.py` and the `reviewer-bash` mode are touched by no other planned change. `tests/contract.json` is not affected: the hook adds no subcommand, field or key.
