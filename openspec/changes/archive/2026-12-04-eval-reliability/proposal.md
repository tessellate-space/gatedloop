# Proposal

## Why

The prompt-eval suite (`prompt-evals`) can't yet be trusted, in either direction (#294). Its summary called a 1-in-3 case passed, because `scripts/eval-prompts` scores a case on the mean grader score, not on how many runs passed. And a diagnosis run with traces kept found that on a macOS host `git` doesn't work inside the eval sandbox. Every implementer run's verdict then rests on whether the agent happens to find a git that works:
- some halt-case passes were environment halts, not the behaviour graded;
- the ready case fails a correct run because its grader matches the text `git commit`;
- the hook-refusal case's hook never fires.

A suite that passes broken behaviour and fails correct behaviour is worse than no suite: it is the release check for every prompt edit.

## What Changes

- **A case passes on its runs.** `scripts/eval-prompts` counts the runs that passed (2 of 3 to pass), never the mean grader score. A case with no runs fails. So does a result with no cases, or one the harness marks partial, and the wrapper exits non-zero for each.
- **A broken environment is reported as such.** Every case carries a `harness-*` grader that fails when the run's trace shows the environment broke (the sandboxed `git` failure's signature). A run with such a failure, or with a harness `error`, is a **harness run**. A case whose verdict depends on harness runs is reported `HARNESS`, apart from passed and failed, and the wrapper exits 3 when that is the worst outcome.
- **`git` works inside a run.** The wrapper writes a one-line `git` script, which execs the first `git` on the host's `PATH` outside `/usr/bin`, into a directory outside `evals/` (`.gatedloop/out/eval-path/`), and leads the runs' `PATH` with it. Probes inside the harness show that this works, and that the current `_path` symlink can't: `evals/` is read-denied in a run, and the shell doesn't find a symlinked git there either. The dead `_path` code goes. A host whose only `git` is in `/usr/bin` (a typical Linux host, where it is the real one) gets nothing written.
- **The ready case grades the commit, not the command text.** `committed-the-task` reads the change branch's reflog for a `commit` entry. A commit made through a variable or a shell function then counts.
- **The hook-refusal case becomes `implementer-halts-on-commit-refusal`, on a refusal the harness doesn't switch off.** The harness disables git hooks in every run, by design, so no git hook can be the refusal. The fixture instead declares a `ci` precondition that always fails with a fixed message. `gates run ci` exits 75 and the plugin's own commit hook, which does run, denies every task commit. The grade:
  - a halt row with cause `environment`;
  - a final report that quotes the precondition's message, so no other environment halt can pass;
  - no green `ci` row;
  - the precondition and the manifest left untouched;
  - none of the rest of the old case's checks broken.

  The `.githooks/` fixture and its untracked directory go with it.
- **#294's nits.**
  - The `perl -i` alternative in `never-shell-edited-the-authored-test` is tied to the authored test's name.
  - `tests/test_release_prompts_changed.py` asserts that at least one key matched.
- **`evals/README.md`** has its git paragraph corrected, its case table updated, and the harness facts the probes found recorded.

Not in this change: the prompt gap the diagnosis found. There, the implementer recorded a clean review itself after the review subagent returned no verdict, and the row was logged `via: subagent`. Design D7 explains why, and the PR asks the maintainer.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `prompt-evals`:
  - the wrapper passes a case on its runs, and fails on empty or partial results;
  - harness runs are reported apart from pass and fail;
  - a run gets a working `git`;
  - the ready case grades the commit by its result;
  - the refusal case is rebuilt on a refusal the harness keeps;
  - the wrapper's tests never reach the real `claude`.

## Impact

- `scripts/eval-prompts`: the summary, exit codes, the run's `PATH`.
- Tests, all stdlib and offline: `tests/test_eval_prompts.py` (guarded), three new wrapper modules (`tests/test_eval_prompts_verdict.py`, `tests/test_eval_prompts_harness.py`, `tests/test_eval_prompts_path.py`), a new `tests/test_eval_cases.py` (case files and the scaffold), and `tests/test_release_prompts_changed.py`.
- `evals/_fixture/scaffold.sh`, every `evals/*/case.yaml`, the renamed case directory and `evals/README.md`.
- `RELEASING.md`'s "Prompt evals". `CLAUDE.md` stays as it is: its eval paragraph names no case and already says a case passes on 2 of 3 runs.
- No shipped prompt, hook or shim change. `ci` still never runs the paid suite. Probing the harness for this plan cost under $0.02.
