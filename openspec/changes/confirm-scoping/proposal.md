# Proposal: confirm-scoping

## Why

`gates merge` always runs the merge `confirm` gate in full, whatever the merged change touched (#94). For an adopter whose `confirm` is a whole end-to-end suite, a docs-only or tooling-only merge pays the same cost and the same flake risk as a frontend change, and under load these chore merges are blocked at step 5. Today the only workaround is to recompute the diff inside the gate body. That scoping is invisible to gatedloop and isn't on the ledger.

Three things in `bin/gates` prevent scoping:

- The manifest validator refuses a per-surface override of any gate other than `ci` and `unit`.
- `_merge_confirm` runs the gate with no changed set.
- The ledger records `scope` only for `ci` and `unit` rows.

Rejection test: this is a gate-cost guarantee the loop already makes for `ci` and `unit` (scale-gate-cost), extended to the one remaining blocking gate. The selection stays in code and err-full, so a cheaper confirm is only ever a command the adopter declared. It authors no artifact and names no stack command.

## What Changes

- **A surface may override `confirm`.** `surfaces[].gates.confirm` joins `ci` and `unit` as a scopable override. It takes the same scalar-or-`{run, requires}` shape, and needs a globally declared `confirm` to narrow from. `gates validate` refuses a `confirm` override on a catch-all surface, because selection ignores catch-all surfaces and the override could never run.
- **`gates merge` step 5 scopes `confirm` over the merged diff.** The diff is the target's tip before the merge against the merged tree, without the change's own `tasks.md`. Selection is the rule `ci` and `unit` already use: the override runs only when exactly one non-catch-all surface is hot, it declares a `confirm` override, and no changed path is left unmatched. Every other case runs the global `confirm`. An unreadable diff also runs the global `confirm`, and the output says why.
- **`gates run confirm` takes the same selection from `--changed`.** Without `--changed` (or with `--all`), the global `confirm` runs, as today.
- **The run says what it chose.** `gates run confirm` prints `confirm[<scope>] — <why>`, the same announcement line `ci`/`unit` print. Its ledger row records the scope: the surface's name, or `full`. Step 5's green and red messages name the scope.
- **Opt-in.** A manifest with no `confirm` override runs exactly the command it runs today. The only visible differences are the announcement line and the row's `scope`, which is `full` rather than empty.
- No change to `ci` or `unit` selection, to `loop.ci-scope`, or to pull-request mode, where gatedloop doesn't run `confirm`. No new subcommand, flag, manifest key or ledger field.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `gate-binding`: a surface may bind a scoped `confirm`, selected err-full over the merged diff, and the confirm row names the scope it ran.

## Impact

- `bin/gates`:
  - the per-surface override check in `_errors`' surface loop (what `gates validate` runs);
  - `_select_scoped_gate`, docstring only (its rule is reused unchanged);
  - `cmd_run`'s gate selection, announcement and `record(…, scope=…)`;
  - `_merge_confirm`, which computes the merged diff and names the scope in its messages.
- `schema/gates.schema.json`: `surfaces[].gates` gains a `confirm` property.
- `SETUP.md` (the scoped-gates section, the gate contract table and the merge's `confirm` section), `README.md`'s `/gatedloop:merge` row and `AUTOMATION.md`'s merge row.
- Tests: a new `tests/test_confirm_scope.py` (the validator and `gates run confirm` cases) and a new `tests/test_merge_confirm_scope.py` on `_merge_fixture.MergeRepo` (the step 5 cases).
- `tests/contract.json` records neither surface override keys nor row values, so it isn't expected to change. The docs task runs `python3 tests/test_contract.py` to confirm this.
