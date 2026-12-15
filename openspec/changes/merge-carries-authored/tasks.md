# Tasks

## 1. The merge carries its own change's authored files

- [ ] 1.1 In `bin/gates`, add `_merge_carries_authored(root, held)` per design D1/D2 and call it from the `change is None` branch of `_tests_check`. While a live `gates merge <change>` record exists on a detached HEAD, staged `authored/<change>/` paths whose staged blob equals `refs/heads/<change>:<path>` are allowed. Every other path keeps today's refusal, naming it. Verify with a new `tests/test_merge_carries_authored.py`: `gates merge` under `local-squash-merge`, with `CLAUDECODE=1` and the hook installed by `gates hook install --commit-only`, merges a change whose branch carries `.gatedloop/authored/<CHANGE>/1.1/tests/test_widget.py.authored` and `.gatedloop/authored/<CHANGE>/1.2/NO-TESTS`. It exits 0, and the pushed target holds both paths. Also verify that `gates tests check` on a detached HEAD exits 1 naming the path for each of: another change's path under a live record for `<CHANGE>`; a `<CHANGE>` path whose staged content differs from the branch; a record whose `pid` is not running; and no record at all. The existing `tests/test_plan_preflight_backstop.py` must pass unchanged. [oracle: unit]

## 2. Documentation

- [ ] 2.1 In `SETUP.md`'s authored-tests lock paragraph, extend the sentence "Off a change branch (…) held tests are committed only on their change's branch." with the exception: during `gates merge <change>`, the squash may carry that change's own `authored/<change>/` files unchanged, and never another change's. Verify by reading the paragraph back and checking that `python3.15 scripts/release docs` reports no gap. [oracle: none]
