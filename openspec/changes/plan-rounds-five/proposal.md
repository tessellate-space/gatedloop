# Proposal: plan-rounds-five

## Why

A full-tier plan loop stalls after three rounds by default, and in practice five is the budget the maintainer reaches for: three rounds is often spent before a plan converges, and each stall costs a human a resume for a fresh budget. The maintainer asked for the default to be 5.

Rejection test: this changes the default of a guarantee gatedloop already enforces (the shim counts the round budget, so no prompt can miscount it). It authors no artifact and names no stack command, and it gets a team through the plan loop with fewer manual resumes.

## What Changes

- `loop.plan-preflight.rounds` defaults to **5** instead of 3. A full-tier loop opens rounds 1 to 5 and stalls on the sixth `gates plan round`.
- Nothing else moves. The light tier's budget stays 1 round. A manifest that sets `rounds` keeps its value. Validation is unchanged: `rounds` must still be a positive integer.
- The manifest schema's `default`, SETUP.md's three mentions of the default, and the `plan-preflight` question in the adoption catalog say 5.

This is not a breaking change under `docs/stability.md`: a key's default value is not part of the recorded contract (`tests/contract.json` records the manifest's top-level keys, not their defaults). An adopter who wants the old budget sets `rounds: 3`. The release section for the version that ships this says so (design D3).

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `plan-preflight`: the requirement "The round budget is counted by the shim" names a default of 5, and its stalled-loop scenario walks five rounds.

## Impact

- `bin/gates`: `PLAN_PREFLIGHT_DEFAULTS["rounds"]`.
- `schema/gates.schema.json`: the `rounds` property's `default` (a `blast-radius: high` path, so the plan's floor is full).
- `tests/`: three existing modules pin the old default (`tests/test_plan_preflight_key.py`, `tests/test_plan_returns_decide_nothing.py`, `tests/test_plan_resume_returned.py`) and are rewritten to pin 5; a new `tests/test_plan_rounds_default.py` pins the default end to end. `tests/contract.json` is unchanged.
- `SETUP.md` and `adoption/catalog.json`: the stated default. `README.md` and `AUTOMATION.md` name the budget but not its value, so they need no edit.
- `CHANGELOG.md` is not edited by the change; `scripts/release cut` drafts the entry from this proposal.
