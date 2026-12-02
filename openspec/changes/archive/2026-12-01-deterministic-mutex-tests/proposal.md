# Proposal

## Why

Three gate-mutex tests set up a lock holder and then `time.sleep()` for a fixed time, assuming the holder has taken the lock by then. Under parallel load, with several worktrees each running the full suite at a load average around 30, the holder's Python start-up plus the 14k-line shim import takes longer than the sleep. The second process then gets a free lock and the test goes red, even though the mutex behaves correctly (#228). These reds have used up an implementing lane's attempt budget on a task whose own oracle was green. They also make every red `ci` suspect. Nothing in the product changes: the test arranges its own race and loses it.

## What Changes

- `tests/test_lane_rehearsal_e2e.py::test_full_rehearsal` step 4 and `tests/test_gate_mutex.py::TestTwoProcessContention` no longer sleep and hope. The first `gates run ci` runs a gate command that writes `start` and then blocks on a release file. The test waits until `start` is on disk, which proves the first run holds the lock, because the command runs strictly inside it. It then spawns the second run and waits until that run's stderr shows the waiting notice. Only then does it create the release file. The assertions stay the same: both runs exit 0, the waiting notice names the gate (and, in the mutex module, the holder's pid), and the order file reads `start, end, start, end`.
- `tests/test_gate_mutex.py::TestKilledHolderFreesTheLock` waits for a ready file that the holder writes inside `_gate_lock`, instead of sleeping 0.5s. The wall-clock bound `elapsed < 10` becomes a deterministic, stricter check: after the kill, the next `gates run ci` exits 0 and prints no `waiting for gate 'ci'` notice at all. Its first `flock` attempt succeeded, so the OS had already freed the lock.
- Every wait is a poll with a generous deadline (60s) that fails with a named message. The deadline only bounds how long a real failure takes to report; a passing run never depends on it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Only tests change. No requirement or shim behaviour moves (`skip_specs: true`).

## Impact

- `tests/test_gate_mutex.py`, `tests/test_lane_rehearsal_e2e.py`. No change to `bin/gates`, the hooks, the prompts or the docs.
- Not in scope: #213 (a way to grant an attempt back after an unrelated red). This change removes one source of such reds, not the budget gap.
