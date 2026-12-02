# Design: confirm-scoping

## Context

See proposal.md for why. This section covers what the code does today.

- **Overrides.** `_errors` (what `gates validate` runs) loops over `surfaces[]`. Any key under a surface's `gates:` other than `ci` or `unit` is refused as "not scopable". An override whose gate has no global declaration is refused too. Both checks feed the same `_validate_gate_spec`.
- **Selection.** `_select_scoped_gate(m, gate, changed)` returns `(raw spec, scope)`. It narrows only when every changed path is matched by some non-catch-all surface (`_first_unmatched_path`, which skips `.gatedloop/`), exactly one non-catch-all surface is hot, and that surface declares an override for `gate`. Otherwise it returns the global spec with scope `full`. Nothing in it is specific to `ci` or `unit`.
- **`cmd_run`.** Only `ci`/`unit` go through `_select_scoped_gate`. They compute their own changed set (the staged diff for `ci`, the working set for `unit`), pass it through `_scope_paths`, and print `<gate>[<scope>] — <why>`. Every other gate reads `gates.get(gate)` directly. `record(…)` passes `scope` only for `ci`/`unit`, so a confirm row has `scope: null`.
- **Step 5.** `_merge_confirm(m, root, change, tip, position)` runs `cmd_run` with `changed=None`. `tip` is the target's tip before integration. At step 5, `HEAD` is the squash plus step 4's merge-row commit. On success the confirm row is amended into step 4's commit. On failure the row is recorded on the change's branch (`_record_on_branch`).
- **`gates run`'s `--changed`** already exists (`add_changed`). Today only `live-check` reads it.

## Goals / Non-Goals

**Goals**

- An adopter can bind a cheaper `confirm` per surface, and step 5 picks it in code, err-full, by the same rule `ci` uses.
- The ledger and the output say which `confirm` ran.
- A manifest without a `confirm` override runs the command it runs today.

**Non-Goals**

- Any change to `ci`/`unit` selection, `loop.ci-scope`, the merge's unscoped `ci` (step 3) or the pre-merge full-`ci` requirement.
- A union of `confirm` overrides, or a tier ordering of surfaces (D3).
- Passing the changed set or the change name to the gate body as environment (D6).
- Pull-request mode, where gatedloop doesn't run `confirm`.

## Decisions

### D1. `confirm` joins the scopable overrides, with one extra refusal

In `_errors`, the allowed set becomes `("ci", "unit", "confirm")`. The existing "no global gate" refusal applies to `confirm` unchanged. The "not scopable" message names all three gates.

One refusal is new and applies to `confirm` only. The catch-all test is not a call to `_is_catchall_surface`: that calls `_expand_surface_globs`, which `sys.exit`s on a bad brace pattern and would abort `gates validate` mid-loop, before the rest of the errors are reported. Instead the loop collects the `_expand_braces` results it already computes for its brace check. A surface is a catch-all when `"**"` is among them, and the test is skipped for a surface where any pattern raised, which already has its own brace error. A catch-all surface that declares a `confirm` override fails with `surface '<name>': a 'confirm' override on a catch-all surface is never selected (selection ignores catch-all surfaces); declare it on a surface that matches the paths it should cover`. Selection excludes catch-all surfaces by design, so the override could never run. Issue #94 asks for "a light confirm command for a diff where no non-catch-all surface is hot". That is an adopter who means a docs-only merge, and the way to say so is a non-catch-all `docs` surface (D3). Without this refusal, the adopter's likely first attempt (`all: '**'` with `confirm: light`) would validate and then silently never run. `fail-loud-gates` forbids that.

*Alternative considered:* extend the same refusal to `ci`/`unit` catch-all overrides. Rejected here: it could fail a manifest that validates today, and `ci`/`unit` scoping is out of scope. It goes to `docs/candidates.md`.

### D2. The merged diff is computed once, in `_merge_confirm`

Before running the gate, `_merge_confirm` runs `git diff --name-only <tip> HEAD` in the primary checkout. That compares the target's tip before integration with the squash plus the merge row, which is exactly what this merge adds to the target. It then drops:

- every path under `.gatedloop/` (the ledger and the holding area). `_first_unmatched_path` already skips these, but `hot_surfaces` doesn't. Dropping them here keeps a surface whose glob happens to cover `.gatedloop/` from becoming hot.
- `openspec/changes/<change>/tasks.md`, named by `change` and not by branch. At step 5 the checkout is detached, so `_scope_paths` would drop nothing, and every implementation diff carries its ticks.

The result goes to `cmd_run` as `changed=[…]`. When `git diff` exits non-zero, `changed` is `None` and `_merge_confirm` passes a reason (`the merged diff could not be read: <git's stderr>`) that `cmd_run` prints in place of the usual "why". The run is full: err-full, and announced.

An empty result after the drops (a merge that adds only ledger rows and ticks) is `[]`, and `_select_scoped_gate` runs the global `confirm`, the same as an empty `ci` diff.

*Alternative considered:* the merge-base diff (`_merge_base_diff`). Rejected: at step 5, `HEAD` is detached on the squash, so the merge-base against the target's ref is `tip` anyway. Naming `tip` directly avoids resolving the target a second time.

### D3. Selection is `_select_scoped_gate`, unchanged

`cmd_run` routes `confirm` through `_select_scoped_gate(m, "confirm", changed)`. The rule is the one `ci` uses under `loop.ci-scope: single`:

- exactly one non-catch-all hot surface that declares a `confirm` override, with no unmatched path, runs that override;
- anything else runs the global `confirm`.

There is no union path for `confirm` (`_unit_union`/`_ci_union` are not consulted). The function's docstring is updated to name `confirm`; its body doesn't change.

*Alternative considered (the issue's ask):* "the highest declared tier among the hot surfaces". Rejected:

- The manifest has no tier ordering of surfaces or of commands, so this would mean a new manifest key.
- Picking one surface's override for a two-surface diff runs a confirm that covers neither surface fully: a narrower oracle under another name. This is the same reason `ci` runs the global gate for a multi-surface diff under `single`.

A frontend-plus-backend merge needs the full end-to-end run anyway.

*Alternative considered:* a union, like `unit`, running each hot surface's `confirm`. Deferred to `docs/candidates.md`. `confirm` bodies bring an environment up, so running two in one lock is a different cost and isolation question from `unit`'s, and nothing in #94 needs it.

### D4. `gates run confirm` and its announcement

In `cmd_run`, the scoped branch becomes `gate in ("ci", "unit", "confirm")`. For `confirm`:

- `changed_for_scope` is `args.changed` when given (`gates run confirm --changed …`, or the list from D2), taken literally with no `_scope_paths`. It is `None` when `--changed` is absent, when `--all` is given, or when D2's diff was unreadable.
- There is no union lookup.
- The announcement is printed as for `ci`/`unit`:
  - `confirm[<surface>] — hot surface '<surface>' declares an override`;
  - `confirm[full] — <path> matches no surface`;
  - `confirm[full] — nothing scoped narrower`;
  - `confirm[full] — no changed set (pass --changed to scope)` when `changed_for_scope` is `None` and no reason was passed;
  - `confirm[full] — <reason>` when D2 passed one. The reason travels as a private namespace attribute, `scope_reason`, which only `_merge_confirm` sets. It is not a CLI flag.
- `record(…)` passes `scope` for `confirm` too, so every confirm row from now on has `scope` set to the surface's name or `full`. Readers already treat a missing scope as `full` (`r.get("scope") or "full"`). The only reader that compares scopes is `ci`'s, so no reader's behaviour changes.

A precondition failure or a busy lock still records `scope: None` through `record_precondition_failure`, unchanged.

### D5. Step 5's messages name the scope

`_merge_confirm` reads the scope from the latest `confirm` row (it already reads that row on failure).

- Green prints ``step 5 — `confirm[<scope>]` is green on the merged tree``.
- The two halt messages (red, and not run) name `confirm[<scope>]` the same way. For the not-run halt the row's scope is `None`, so it falls back to plain `` `confirm` ``.

The row recorded on the branch carries the scope, because it is the same row.

### D6. No environment for the gate body

#94 also notes that the gate body receives no changed set or change name. With selection in the shim, the body no longer needs either to scope itself. Exporting them would be a new public contract (variable names, quoting of paths) that nothing else in the gate contract has. Not taken.

### D7. Docs

- `schema/gates.schema.json`: `surfaces[].gates` gains `"confirm": {"$ref": "#/$defs/gateSpec"}`, and its description names `confirm` and its merged-diff selection.
- `SETUP.md`: the scoped-gates section ("Scoped `ci`/`unit`") gains a `confirm` paragraph and example (a `docs` surface with a light `confirm`) and names the catch-all refusal. The gate contract table's `confirm` row and "The `confirm` gate" section in the merge section each say that a surface may scope it.
- `README.md`: the `/gatedloop:merge` row says "the optional `confirm` gate, scoped per surface where declared". README's diagram and "How tests flow" don't describe `confirm`, so nothing else changes there.
- `AUTOMATION.md`: the merge row's "the optional `confirm` gate" gets the same words.
- `docs/candidates.md`: the two deferred ideas (D1's `ci`/`unit` catch-all refusal, and D3's `confirm` union), each with its reason for waiting.

## Interactions

None of the parallel changes edits these functions. Two are shared code:

- `cmd_run`'s `record(…)` closure. `ledger-field-pins` pins field *sets* in tests, and this change adds no field. It only fills `scope` on `confirm` rows.
- The validator's surface loop, which no other listed change touches.

## Risks / Trade-offs

- [An adopter declares a cheap `confirm` on a surface whose changes do need the full end-to-end run] → The adopter's choice, as for `ci`. The row and the output name the scope, so the choice is visible in the ledger and the merge output.
- [The merged diff includes files a change didn't author, such as a tasks.md from a sync] → Only the change's own `tasks.md` is dropped. Any other path counts, and an unmatched one errs full.
- [A confirm row's `scope` changes from `null` to `full` for every adopter] → No reader distinguishes the two (D4). `tests/contract.json` records field names, not values. The docs task runs `python3 tests/test_contract.py` to confirm it is unchanged.

## Migration Plan

None. An adopter opts in by adding `confirm:` under a surface's `gates:`. Rollback is removing it.
