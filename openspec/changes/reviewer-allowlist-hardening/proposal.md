# Proposal

## Why

The reviewer's Bash allowlist (`review-provenance` design D3, `reviewer_command_allowed` in `hooks/_gate_match.py`) exists to keep the `convention-review` agent read-only and side-effect free. Two holes remain (#244, from the independent review of that change). Any path whose last component is `gates` passes (`/tmp/x/gates rules` runs whatever sits there), and `git diff --ext-diff` and `--textconv` make git run a configured program, though only `--output` is denied.

## What Changes

- The shim program must be the bare `gates`, `./bin/gates`, or `${CLAUDE_PLUGIN_ROOT}/bin/gates`, the three spellings the prompts use. Any other path ending in `gates` is denied.
- `--ext-diff` and `--textconv` are denied on every git command the allowlist permits, with the abbreviations git accepts, as `--output` already is. `--no-ext-diff` and `--no-textconv` stay allowed.
- The hook's denial message says what is denied. The agent description names only the six commands, and `tests/test_convention_review_frontmatter.py` pins its enforcement clause, so it stays as it is.
- This is a hardening of an existing guard, not new opt-in behaviour: it applies to every adopter on the next release, with no setting.

## Capabilities

### New Capabilities

### Modified Capabilities
- `review-provenance`: the read-only-set requirement gains two denial scenarios (an off-path `gates`, a program-executing git flag) and one that keeps the three accepted spellings.

## Impact

`hooks/_gate_match.py` (`reviewer_command_allowed`, `_reviewer_flag_writes`), `hooks/gate-reviewer-bash.sh` (message), `tests/test_gate_reviewer_bash.py`, a new `tests/test_reviewer_exec_flags.py`, `AUTOMATION.md` (the reviewer row). No manifest key, no ledger field, no contract change.
