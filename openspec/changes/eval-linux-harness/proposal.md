# Proposal

## Why

On a Linux host, `scripts/eval-prompts` at v0.16.0 reported five of the seven cases `FAILED` (0 of 3 runs each) when the prompts were fine (#442). Two environment faults caused it: the run's workspace sits under `/tmp`, which the sandbox makes read-only, and `openspec` resolves through a symlink into a directory under `/home` that the sandbox hides. The only `harness-*` grader looks for the macOS `git` fault, so the wrapper reported a broken host as a prompt regression, and the suite cannot be trusted on Linux.

## What Changes

- Every case gains two `harness-*` graders on the trace: one for a read-only workspace (`[Errno 30] Read-only file system: '<path>'`, or a shell's `<file>: Read-only file system`), one for a missing `openspec` (a shell's `openspec: command not found` / `openspec: not found`, or Python's `[Errno 2] No such file or directory: 'openspec'`). Each matches the error as the failing tool prints it, never a bare phrase, so a run that only quotes the text is not a harness run.
- When the temporary directory the runs would get resolves under `/tmp`, `scripts/eval-prompts` gives them a `TMPDIR` outside it (this checkout's ignored `.gatedloop/out/eval-tmp/`, or `GATEDLOOP_EVAL_TMPDIR`), and refuses before starting `claude` when that directory also resolves under `/tmp`.
- On Linux, `scripts/eval-prompts` gives the runs an `openspec` they can reach, in a directory of its own on their `PATH`, as it already does for `git`: a script that execs the host's `openspec` when that lives outside `$HOME`, else a copy of the `@fission-ai/openspec` package started by an absolute `node` outside `$HOME`. It refuses before starting `claude` when there is no `openspec`, when the package or a usable `node` cannot be found, or when the script it wrote does not run.
- `evals/README.md` records the Linux sandbox findings beside the macOS ones.

## Rejection test

This is repository tooling: `scripts/eval-prompts` and `evals/` are never shipped. It authors no artifact and binds no adopter's stack command. It makes a stated guarantee enforceable: the `prompt-evals` spec promises that a run whose environment broke is a harness run, counted neither passed nor failed, and on Linux that promise is broken today. Verdict: ours.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `prompt-evals`: adds the Linux sandbox's two breakages to the harness graders every case carries, a writable temporary directory for the runs, and an `openspec` the runs can reach on Linux, each refused before spending when it cannot be provided.

## Impact

- `scripts/eval-prompts`: two new preflight steps before `claude` starts (temporary directory, Linux `openspec`); `run_path` gains an optional list of extra directories for the runs' `PATH`.
- `evals/*/case.yaml`: two graders each.
- `evals/README.md`: Linux sandbox notes.
- Tests: `tests/test_eval_cases.py` (the new graders), two new modules for the preflight. None needs Linux, bubblewrap, `node`, a model credential or the network.
- No shipped file, no adopter-facing surface: README.md, SETUP.md and AUTOMATION.md are unaffected.
