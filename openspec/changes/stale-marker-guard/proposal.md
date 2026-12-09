# Proposal

## Why

The final gates of a change (the unscoped `ci`, `verify` and `live-check`) are bound to the head's ledger-normalized tree. Any commit after them that changes more than ledger rows, most often a `tasks.md` commit recording the outputs of tasks run by hand, leaves all three stale. Nothing says so at the commit: a `tasks.md`-only commit is allowed at planning grade, and `gates merge` reports the stale evidence only at step 1, after the operator has moved on. Re-running the final gates is the costliest part of a merge; an adopter lost about 35 minutes to one such commit (#311).

## What Changes

- **A commit that stales completion evidence is named at the commit.** On a branch naming an active change, when the head's tree carries a green `verify` row or a `live-check` marker and the staged tree differs from the head's once both are ledger-normalized, the commit check reports which evidence the commit stales (`ci`, `verify`, `live-check`, whichever the head holds), the gates to re-run, and the ordering rule: record task outputs before the final gates; commits that stage only ledger rows are safe.
- **New opt-in manifest key `loop.stale-markers`.** `allow` (the default) prints that report as an advisory and allows the commit, so no adopter's commit is refused by upgrading. `refuse` denies the commit, through both commit hooks, until it is acknowledged.
- **New public subcommand `gates ledger ack-stale --reason "<why>"`.** It records a `stale-ack` ledger row naming the head commit and the staged (normalized) tree, and stages that ledger file. Under `refuse`, a commit whose head and staged tree match an acknowledgement is allowed, with the report printed. The row survives the squash, so the merge history says why the gates ran twice.
- `gates validate` accepts `loop.stale-markers: allow|refuse` and rejects anything else; `/gatedloop:upgrade` offers the key once (`adoption/catalog.json`).
- `skills/tdd-apply/SKILL.md` §7.5 and `agents/tdd-implementer.md` state the ordering rule, and when an acknowledgement is legitimate (a fix after a red change-level gate), so operators plan for it up front.
- Docs: SETUP.md (the key, the subcommand, the row), AUTOMATION.md (the commit check), README.md (the loop's completion step).
- **Public contract**: `tests/contract.json` gains the `ledger ack-stale` subcommand (public, option `--reason`). No ledger field is added (the row uses `tree`, `sha` and `detail`), and `manifest_keys` lists only top-level keys, so it is otherwise unchanged.

## Capabilities

### New Capabilities

### Modified Capabilities
- `loop-enforcement`: a commit that stales the head's completion evidence is reported at the commit, and refused under `loop.stale-markers: refuse` unless acknowledged with a recorded `stale-ack` row.
- `upgrade-adoption`: the new key is offered once through the catalogue.

## Impact

`bin/gates` (`cmd_discipline`'s `check-commit` path, a new `ledger ack-stale` subcommand, `gates validate`, `NON_GATE_EVENTS`), `schema/gates.schema.json`, `adoption/catalog.json`, `tests/contract.json`, new tests under `tests/`, `skills/tdd-apply/SKILL.md`, `agents/tdd-implementer.md`, SETUP.md, AUTOMATION.md, README.md. The commit hooks (`hooks/gate-commit.sh`, `templates/git-hooks/pre-commit`) are unchanged: both already run `discipline check-commit`. `gates merge` is unchanged.

Plan tier: full
