# Tasks

## 1. The shared list

- [x] 1.1 Per D1-D3: add `tests/_ledger_fields.py` exporting `LEDGER_FIELDS`, a tuple of every field name in the shim's current `LEDGER_ROW_FIELDS` order, written out literally and carrying the per-field design comments the copies in `tests/test_ledger.py` now have (the copies comment only some fields, so add a comment for each of the first ten fields and for `v`, which they leave bare), with a header comment naming the one-place rule and the `tests/test_cited_defects.py` last-three pin. It must not import `bin/gates`. Verify by `python3 -c "import sys; sys.path.insert(0, 'tests'); import _ledger_fields"` printing nothing, and by task 2.1's tests, which compare it with the shim's rows. [oracle: none] a test-support module with no behaviour of its own, covered by 2.1's tests.

## 2. The four pins use it

- [ ] 2.1 Per D4: in `tests/test_ledger.py`, `tests/test_review_record.py`, `tests/test_task_baseline.py` and `tests/test_audit.py`, delete each file's own copy of the full field set and compare a row's keys with `set(LEDGER_FIELDS)` imported from `_ledger_fields`. Keep every other assertion in those files as it is, including `test_ledger.py`'s two field-order tests. Verify that the four modules pass on the tree before and after, and that dropping one name from `tests/_ledger_fields.py` makes them fail naming it. [oracle: unit characterization rewrites: tests/test_ledger.py, tests/test_review_record.py, tests/test_task_baseline.py, tests/test_audit.py]
