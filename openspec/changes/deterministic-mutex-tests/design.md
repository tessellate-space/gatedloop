# Design: deterministic-mutex-tests

## Context

See proposal.md for why. `_gate_lock` in `bin/gates` takes an exclusive `fcntl.flock` on `<git-common-dir>/gatedloop/locks/<gate>.lock`. Once the lock is held, it writes the holder metadata (`{"pid", "ts"}`) to the lock file and yields. The gate command runs inside that `with` block. A waiter retries with `LOCK_NB` every `_LOCK_POLL_INTERVAL_SECONDS` (0.2s). It prints `gatedloop: waiting for gate '<gate>' — held by pid <n>…` on its **first** failed attempt (`last_notice is None`), and then again every 30s.

Before taking the lock, `cmd_run` prints `gatedloop: ci[full] — nothing scoped narrower`. That is why the failing run's stderr held that line and no waiting line: the second process reached `flock` before the first one had taken it.

The three tests today:

| Test | Arrangement | Race |
|---|---|---|
| `test_lane_rehearsal_e2e` step 4 | spawn p1 (`start; sleep 1; end`), `sleep(0.3)`, spawn p2 | p1 may not hold the lock at 0.3s |
| `test_gate_mutex` `TestTwoProcessContention` | same | same |
| `test_gate_mutex` `TestKilledHolderFreesTheLock` | spawn a holder importing the shim and entering `_gate_lock`, `sleep(0.5)`, assert the lock file exists, kill -9, time the next run `< 10s` | the holder may not hold the lock, or even have created the file, at 0.5s |

## Goals / Non-Goals

**Goals**

- Each test's outcome depends only on the mutex's behaviour, never on how fast a process starts.
- Every existing assertion is kept, or replaced by a strictly stronger one that has no timing in it.

**Non-Goals**

- Any change to `bin/gates`, including `_gate_lock`'s notice interval or poll interval.
- Other modules' sleeps. `test_plan_preflight_classifier.py`'s `sleep(30)` is a deliberately hung classifier command that a timeout kills, which is not a race.
- A shared fixture module. The two modules each need about ten lines of helper, and each is self-contained today.

## Decisions

### D1. The first run holds the lock until the test releases it

The gate command becomes `echo start >> <order> && while [ ! -e <release> ]; do sleep 0.05; done && echo end >> <order>`. The second run executes the same command. By then the release file exists, so it writes `start` and `end` without waiting.

The sequence:

1. Spawn p1. Poll until `<order>` contains `start`. The command runs only while p1 holds the flock, and `_gate_lock` wrote the holder metadata before yielding, so at this point the lock is held and its pid is readable.
2. Spawn p2, with its stderr sent to a file in the temp directory rather than a pipe. A file can be polled without threads, and without the deadlock a full pipe could cause.
3. Poll p2's stderr file until it contains `waiting for gate 'ci'`. p2 cannot take the lock while p1 blocks, so its first failed attempt prints the notice.
4. Create `<release>`, then wait for both processes (`timeout=60`).
5. Assert as today: both exit 0, `waiting for gate 'ci'` is in p2's stderr (plus `held by pid` in the mutex module), and the order file is exactly `["start", "end", "start", "end"]`.

**Alternative rejected:** a longer `sleep`. It only moves the threshold, and load has no upper bound. **Alternative rejected:** an in-test holder that calls `_gate_lock` directly, as the kill test does. The rehearsal's point is that two real `gates run ci` processes serialize, so both stay real runs.

### D2. The kill test waits for a ready file, and asserts no wait instead of a wall-clock bound

The holder script writes `<ready>` inside `with g._gate_lock(...)`, then sleeps until it is killed. The test polls for `<ready>` instead of `sleep(0.5)` and keeps `assertTrue(lock file exists)`. After `holder.kill()` and `holder.wait()`, the run `gates run ci` must exit 0. Its stderr must not contain `waiting for gate 'ci'`, and it runs with `timeout=60` so that a wedged lock fails the test instead of hanging it.

The new check is stricter than `elapsed < 10`. A freed lock is taken on the first attempt, so no notice is printed. A lock that is still held prints the notice on the first failed attempt, whatever the timing. The old bound passed a run that waited up to 10s. The new check passes only a run that never waited. `flock` is released when the killed process's descriptors close, which happens before `wait()` reaps it, so the check has no window.

### D3. One polling helper per module, failing with a named message

`_wait_until(predicate, what, timeout=60)` polls every 0.05s and calls `self.fail`/raises `AssertionError(f"timed out after {timeout}s waiting for {what}")`. On a pass, the deadline is never reached. It bounds only how long a real defect takes to report, and it names which step never happened. Every spawned process is killed in a `finally`, so a failed wait leaves no orphan holding a lock in a deleted temp directory.

## Risks / Trade-offs

- **A slower failure.** A genuine regression (for example, p2 never printing the notice) now takes up to 60s to fail instead of about 1s. That is acceptable for a red that should be rare, and the message names the step.
- **The rehearsal's order assertion now covers a gated wait, not a 1s sleep.** It still proves the two command bodies never interleave, which is what D6 of `worktree-native-loop` promises.
