# Design: plan-rounds-five

## Context

The round budget is read in one place: `_plan_preflight_settings` in `bin/gates` takes `rounds` from the manifest or from `PLAN_PREFLIGHT_DEFAULTS["rounds"]`, and `gates plan round` uses it under the full tier (1 under light). The value is also stated, by hand, in `schema/gates.schema.json`, SETUP.md (three places) and the `plan-preflight` entry of `adoption/catalog.json`. See proposal.md for why.

## Goals / Non-Goals

**Goals:** the default is 5 everywhere it is stated, and a test pins it through the shim's own output.

**Non-Goals:** the light tier's budget, the `rounds` validation, `gates plan resume`'s fresh budget, and any manifest that sets `rounds`. No new key, flag or subcommand.

## Decisions

### D1. Change the one constant; every stated copy follows in the same change

`PLAN_PREFLIGHT_DEFAULTS["rounds"]` becomes 5. The schema's `"default": 5` and the prose follow in the same change, so no release carries a schema that disagrees with the shim. Alternatives considered: derive the schema default from the shim, or add a test asserting the two agree. Both rejected: the first is scope beyond the request, and the second asserts a declared schema field, which `gatedloop.test-quality` #1 counts as a test that executes no behaviour. The schema's `default` is documentation (D3); task 2.1's grep and review keep the stated copies honest.

### D2. Tests: rewrite the three pins, add one end-to-end pin

The existing modules that pin 3 through the default are rewritten, not worked around with an explicit `rounds: 3`, because each one's point is the default:

- `tests/test_plan_preflight_key.py`: `DEFAULTS["rounds"]` is 5, and `test_partial_mapping_fills_the_rest` expects 5. `FULL`'s explicit `rounds: 4` stays.
- `tests/test_plan_returns_decide_nothing.py`: `loop_script` walks rounds 2 to 6 instead of 2 to 4; the stall test, renamed `test_the_budget_still_stalls_after_five_rounds`, expects rounds 2 to 5 to exit 0 and round 6 to exit 1, and `status-end` to be `stalled`.
- `tests/test_plan_resume_returned.py`: the first round of the resumed loop prints `round 1 of 5 opened (loop 2)`.

A new `tests/test_plan_rounds_default.py` holds one test, the requirement's "A stalled loop" scenario, on a real repository built on `tests/_preflight_fixture.py`'s `PreflightRepo` with the fixture's `MANIFEST` (no `loop` key) and a full floor from `specs={"widget": <a spec delta holding one `## MODIFIED Requirements` requirement>}`: `gates plan round` prints `round <n> of 5` for n = 1..5, and the sixth exits 1 saying `stalled` on stderr and appends a `stalled` row.

No new test is added for what the change leaves alone: the "An explicit budget is kept" scenario is pinned by `tests/test_plan_preflight_rounds.py`'s existing explicit-`rounds: 2` stall test, and the light tier's budget of 1 by that module's light-budget test; both stay green unchanged. A schema-default assertion is not added (D1).

### D3. Not a contract change; the release note carries the way back

`docs/stability.md` covers subcommands, flags, exit codes, statuses, top-level manifest keys, three `--json` documents, ledger row fields, the oracle tags, the two markers and the `x-gatedloop-*` keys. A default value is none of these, so there is no deprecation and no `### Breaking` entry, and `tests/contract.json` does not change. The schema file is on the `contract` surface (`blast-radius: high`) only because it lives there; its `default` is documentation.

What an adopter does notice is cost: a full-tier loop that would have stalled at 3 now may run two more rounds, each one plan-review run per lens plus the test author and review. So the release that ships this carries one upgrading line: "the plan loop's full-tier budget defaults to 5 rounds; set `loop.plan-preflight.rounds: 3` to keep the earlier budget". `CHANGELOG.md` sections are drafted by `scripts/release cut` and edited by the maintainer before `publish`, so the change does not edit `CHANGELOG.md`; this design is where the cut's editor finds the line.

No new `adoption/catalog.json` entry: `/gatedloop:upgrade` asks about decisions a version newly offers, and this key was already offered in 0.12.0. Its existing question's wording is updated to say 5 (task 2.1).

### D4. The light tier keeps its budget of 1

The light tier's budget does not derive from `rounds`: `gates plan round` uses `rounds` under the full tier and a fixed 1 under light (`budget = ... ["rounds"] if tier == "full" else 1`). It stays 1. The light tier is a single pass by design: one plan-review run through `gatedloop.implementability`, whose findings leave the loop `amended` rather than open (the `plan-preflight` spec: "1 under the light tier"; SETUP.md: "a single pass with a budget of one round"). The maintainer's 5 names the `rounds` threshold, which is the full tier's. A plan that needs several rounds reaches the full tier through its floor, its classifier or `--tier full`. Alternatives considered: derive light from `rounds`, which would turn the light pass into a loop and erase the light/full cost difference; or add a separate light-budget key, which is a new manifest key nobody asked for. Both are rejected. The maintainer can overturn this at review.

## Risks / Trade-offs

- [More usage per stalled plan] → bounded at two extra full rounds per loop; the release line names `rounds: 3` for anyone who wants the old cap.
- [Projects that relied on the default stalling at 3 in a script] → no shipped surface parses the round count; the exit code on stall is unchanged.
