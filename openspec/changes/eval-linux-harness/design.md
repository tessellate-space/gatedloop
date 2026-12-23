# Design

## Context

See proposal.md for the problem. What the issue's trace and sandbox settings established (Claude Code 2.1.357, bubblewrap 0.12.0, `/tmp` on tmpfs):

- The harness puts each run under `<TMPDIR>/claude-eval-*/home` (the run's cwd is `<…>/home/cwd`). The sandbox allows writes there and also denies writes to `/tmp`; bubblewrap applies them in that order, so a run directory under `/tmp` ends up read-only, while one outside `/tmp` stays writable. `gates` then fails with `[Errno 30] Read-only file system` on `.gatedloop/runs/<change>.jsonl`.
- The sandbox hides `/home` but keeps every `PATH` directory readable. An `openspec` installed by npm under the home directory is a symlink in `~/.local/bin` into `~/.local/lib`, which stays hidden, so the run's shell reports `openspec: command not found`. A package copied **into** a `PATH` directory, started by a `node` outside `/home`, works (the issue's workaround).
- With both workarounds applied, 13 traces held neither error and no case failed. The two fixes were applied together, so their effects were not measured apart.

Today's wrapper (`scripts/eval-prompts`, design D3 of the archived `eval-reliability`) builds the runs' `PATH` in `run_path(git_dir, host_path=None, …)`: this checkout's `bin/`, then a directory holding only a `git` script when the host has a `git` outside `/usr/bin`, then the host's `PATH`; it refuses when that `PATH` resolves a different `claude`. Every case carries one harness grader, `harness-git-works`. `summarize` already treats any failed `harness-*` grader as a harness run (exit 3), so new graders need no wrapper change.

## Goals / Non-Goals

**Goals:**
- A Linux run broken by either fault is reported `HARNESS`, never `FAILED`.
- The wrapper removes both faults itself, or refuses before `claude` starts (before any spend).
- The tests run on any host, with no Linux, bubblewrap, `node`, model credential or network.

**Non-Goals:**
- Changing anything on macOS that works today: the `openspec` step runs only on Linux, and the temporary-directory step changes nothing where `TMPDIR` is outside `/tmp` (macOS sets it under `/var/folders`).
- Other sandbox paths a host may hide (a `gates` or checkout under `/home` worked in the issue's run and is not addressed). A new fault there is a new `harness-*` grader.
- Proving it end to end. Only a real Linux run with the sandbox does that; see Migration Plan.

## Decisions

### D1. Two graders, matching the failing tool's own words

Every `evals/*/case.yaml` gains, after `harness-git-works`:

```yaml
  - {type: regex, name: harness-workspace-writable, target: trace, pattern: "\\[Errno 30\\] Read-only file system: '|\\b(ba)?sh(: line [0-9]+)?:( [0-9]+:)? [^:\\n]+: Read-only file system|zsh: read-only file system: ", match: not_contains}
  - {type: regex, name: harness-openspec-found, target: trace, pattern: "\\b(ba)?sh(: line [0-9]+)?:( [0-9]+:)? openspec: (command )?not found|zsh:([0-9]+:)? command not found: openspec|\\[Errno 2\\] No such file or directory: 'openspec'", match: not_contains}
```

The alternatives are Python's `OSError` text (with the `: '` that precedes the path), bash's and dash's error lines (`/bin/bash: line 1: <file>: …`, `sh: 1: cannot create <file>: …`, `sh: 1: openspec: not found`) and zsh's. **Mirroring `harness-git-works`:** that grader matches what the failing tool prints (`couldn't create cache file`, `xcrun_db-`, `xcode-select: Failed to locate`), never a broad phrase like `Operation not permitted`, and its test pins one harmless neighbour it must not match. These do the same: the bare phrases `Read-only file system` and `openspec: command not found` are what a report, a halt message or the issue itself would quote, so each alternative requires the tool's prefix or the path quote that follows. `\b` keeps a word ending in `sh` (`push: …`) from posing as a shell. A model that quotes a full error line verbatim had that error in its own trace, so matching it costs nothing.

`git`'s own `could not lock config file .git/config` is left alone: the README records `.git/config` as unwritable in every run, harmlessly.

**Alternative rejected:** one combined `harness-linux-sandbox` grader. Two names make the summary's `(<cause>)` say which fault broke the run.

### D2. A temporary directory outside `/tmp`

`run_tmpdir(environ=None)` (`environ` defaults to `os.environ`) returns the `TMPDIR` the runs get. The host's effective directory is `environ["TMPDIR"]` when set and non-empty, else the module constant `SANDBOX_TMP = "/tmp"`. When its `os.path.realpath` is not `realpath(SANDBOX_TMP)` and not below it, the function returns it unchanged. Otherwise it picks `environ["GATEDLOOP_EVAL_TMPDIR"]` when set and non-empty, else the module constant `EVAL_TMP_DIR = ROOT / ".gatedloop" / "out" / "eval-tmp"` (ignored, beside `eval-path`), creates it (`parents=True, exist_ok=True`), and returns it as an absolute path string, unless it too resolves to `SANDBOX_TMP` or below it, when it raises:

`SystemExit("eval-prompts: the runs' temporary directory <dir> is under /tmp, which the run's sandbox makes read-only; set GATEDLOOP_EVAL_TMPDIR to a directory outside /tmp; refusing")`

The condition is the fault's own (a run directory under `/tmp`), not the OS name, so a macOS host whose `TMPDIR` is under `/var/folders` is untouched. `SANDBOX_TMP` is a constant so the tests can rebind it on the module loaded with `SourceFileLoader`, the precedent `test_eval_prompts_path.py` set for `ROOT`; on a Linux CI host the tests' own temporary directories sit under `/tmp`, so the real `/tmp` cannot be the tests' fixture.

**Why the checkout, not `~/.cache`:** the issue's workaround used `~/.cache/gl-evals/tmp`; the rule it relied on is "outside `/tmp`", which the ignored `.gatedloop/out/` meets whenever the checkout does. A checkout under `/tmp` gets the refusal and its remedy. This location is unmeasured; see Risks.

### D3. On Linux, an `openspec` the runs can reach

Module constant `PLATFORM = sys.platform`. When `PLATFORM.startswith("linux")`, `main` calls `openspec_dir(tool_dir, host_path=None, home=None)`, where `tool_dir` is `GATEDLOOP_EVAL_OPENSPEC_DIR` when set, else the module constant `EVAL_OPENSPEC_DIR = ROOT / ".gatedloop" / "out" / "eval-openspec"`; `host_path` defaults to `os.environ["PATH"]` and `home` to `os.path.expanduser("~")`. It recreates `tool_dir` empty and returns it after writing a 0755 `tool_dir/openspec` script:

1. `found = shutil.which("openspec", path=host_path)`; none → refuse: `no \`openspec\` on PATH; the eval fixture needs it`.
2. `real = os.path.realpath(found)`. When `real` is not under `realpath(home)`, the script is `#!/bin/sh` / `exec '<real>' "$@"`. The resolved path, unlike `git`'s, because the symlink is what the sandbox hides.
3. Otherwise, walk up from `real`'s directory, stopping at `realpath(home)`, to the first directory holding `package.json`; its JSON `name` must be `@fission-ai/openspec`, else refuse: `` `openspec` resolves to <real>, under <home> (hidden in the run's sandbox), and not inside an @fission-ai/openspec package to copy ``. `node = shutil.which("node", path=host_path)`; when it is missing or `realpath(node)` is under `realpath(home)`, refuse: `` `node` is missing or under <home>, which the run's sandbox hides; the copied openspec needs one outside it ``. Copy the package to `tool_dir/pkg` (`shutil.copytree(..., symlinks=True)`), and write the script as `exec '<realpath(node)>' '<abs tool_dir>/pkg/<real relative to the package>' "$@"`.
4. Run `[<script>, "--version"]` with `PATH=host_path`, a 60-second timeout and output captured. A non-zero exit, a timeout or an `OSError` → refuse: `` the runs' `openspec` (<script>) does not run: <exit or error>, <last stderr line> ``.

Every refusal is `SystemExit("eval-prompts: <cause>; refusing")`, the shape of the existing `claude` guard. `run_path` gains `extra=()`: directories placed after the `git` directory (or after `bin/` when there is none) and before `host_path`. The `claude` guard runs on the final `PATH`, extra directories included. With `extra=()` its result is unchanged, so `tests/test_eval_prompts_path.py` stands as it is.

**Why a directory of its own:** the `prompt-evals` spec says the `git` directory holds only `git`. **Why only Linux:** the fault is the Linux sandbox hiding `/home`; on macOS a `node` under the home directory (nvm) works today, and step 3 would refuse it. **Why the `--version` check:** a package whose dependencies were hoisted outside it (pnpm, a workspace install) copies incomplete; the check catches that on the host, before spend. It cannot prove the sandbox can read the copy, which is what `harness-openspec-found` is for.

### D4. `main`'s order

`main` runs every preflight before creating the results directory and before `claude`: the Linux `openspec` step, then `run_tmpdir()`, then `run_path(git_dir, extra=[<openspec dir>] on Linux else [])`. The runs' environment is the host's with that `PATH` and `TMPDIR` set to `run_tmpdir()`'s result. A refusal therefore spends nothing and leaves no empty results directory.

### D5. The tests fake the sandbox's behaviour

- Graders: `CaseFileTest` compiles each pattern from the case files' text with Python's `re` (the JS `RegExp` features used, `\b`, classes and groups, mean the same in both) against recorded error lines and against quotes.
- Temporary directory: `SANDBOX_TMP` rebound to a temporary directory.
- `openspec`: a fake layout (a home directory with `.local/bin/openspec` linking into `.local/lib/node_modules/@fission-ai/openspec/bin/openspec.js` beside its `package.json`, and a fake `node` script outside it that prints a marker), with `PLATFORM` rebound to `"linux"`.
- No test needs Linux, bubblewrap, a real `node` or `openspec`, a model credential or the network.

## Risks / Trade-offs

- [The fix is unproven on a real Linux sandbox: the tests fake the faults, and `.gatedloop/out/eval-tmp` and `.gatedloop/out/eval-openspec` differ from the workaround's `~/.cache` paths] → the Migration Plan's Linux run before the implementation PR merges; a remaining fault shows as `HARNESS`, not `FAILED`, so it is visible.
- [The `$HOME` test is a proxy for "hidden by the sandbox"] → it matches the observed rule; a host whose sandbox hides other paths gets `HARNESS` from D1, and evals/README.md says how to find a new signature.
- [A grader pattern misses a shell's wording (another shell, a locale)] → the run reads `FAILED`, as today; `--keep-temp` finds the wording, and the pattern gains an alternative.
- [Copying the package every run] → a few MB, once per wrapper run, not per case.

## Migration Plan

Before the implementation PR merges, someone with a Linux host and Claude Code runs `python3.13 scripts/eval-prompts --case 'implementer-*'` (about $3) from a checkout outside `/tmp`, with no workaround, and records the summary in the PR. The expectation is no `FAILED` and no `HARNESS` case caused by these faults. Without that run, the change is proven only on the faked layouts. Rollback is a revert; nothing persists beyond the ignored `.gatedloop/out/` directories.
