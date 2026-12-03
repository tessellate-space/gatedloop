# Proposal: ledger-field-pins

## Why

The ledger's full field set is written out as a literal in four test files: `LEDGER_FIELDS` in `tests/test_ledger.py`, `tests/test_review_record.py` and `tests/test_task_baseline.py`, and an inline set in `tests/test_audit.py`. Every new ledger row field therefore rewrites four tests with the same edit. Lanes that each add a field conflict on all four files, and the conflict has nothing to do with what either lane is building. This is a prerequisite for #231, which adds a field, and it removes the collision for every later lane.

Rejection test: this makes no new guarantee and binds no stack command. It lowers the cost of an existing guarantee (that a row carries the full, fixed shape) so that a team gets running faster. It touches tests only.

## What Changes

- **One canonical field list for the suite.** A new test-support module, `tests/_ledger_fields.py`, holds the ledger's full field set as a literal, written out and not derived from `bin/gates`'s `LEDGER_ROW_FIELDS`. A derived list would make the pin tautological: it could never fail when the shim's tuple changed. With a literal, a new field fails the row-shape tests until the one list is updated, which is the pin's job.
- **The four pins import it.** `tests/test_ledger.py`, `tests/test_review_record.py`, `tests/test_task_baseline.py` and `tests/test_audit.py` drop their own copies and compare a row's keys with the shared list. Each keeps whatever it asserts uniquely: the order of `scope, cause, detail, session` and of `session, accepted_by` in `test_ledger.py`, and the `agent_id`/`transcript` membership in `test_review_provenance.py`.
- `tests/test_cited_defects.py` keeps its pin of the last three fields (`v`, `disputes`, `cites`) as it is. That ordering is unique to it, and it is what tells a lane where to add a field.
- No change to `bin/gates`, any prompt, hook, manifest key or ledger field. Adopters see nothing.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `test-discipline`: the suite pins the ledger row's full field set in exactly one place.

## Impact

- New: `tests/_ledger_fields.py`.
- Rewritten tests: `tests/test_ledger.py`, `tests/test_review_record.py`, `tests/test_task_baseline.py`, `tests/test_audit.py`.
- `scripts/test-parallel --affected` treats a `tests/_*.py` change as reaching every module, so a change to the shared list runs the whole suite, which is correct: the list is what every row-shape test compares with.
- No README, SETUP or AUTOMATION change: tests are not an adopter-facing surface (`docs-follow-surface`).
