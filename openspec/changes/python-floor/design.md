# Design

## Context

See proposal.md for why. The current state this design works from:

- `bin/gates` is one 19k-line Python file with `#!/usr/bin/env python3`. It has no version check, and it uses no version-dependent code paths. Its `except ImportError` blocks are for PyYAML and `fcntl`, not for Python versions. It starts with `from __future__ import annotations`.
- Python compiles a whole file before running any of it. A check written in the shim's Python cannot report anything on an interpreter that fails to parse the file. Today the file parses on 3.9 only because nobody has used newer syntax.
- The bundled hooks (`hooks/*.sh`) call the shim by path, as `"${GATES}" …` with `GATES` from `${CLAUDE_PLUGIN_ROOT}/bin/gates`, so the shebang picks its interpreter. They also run their own helpers through a plain `python3`: `hooks/_gate_match.py` decides whether a Bash command is one the hook guards, `hooks/_session_brief.py` summarizes `openspec list --json`, and several `python3 -c` one-liners read the hook payload. The git `pre-push` template calls the shim by path too.
- More than 150 test call sites run the shim as `[sys.executable, bin/gates, …]` or as `[bin/gates, …]`, and around 40 modules load it with `SourceFileLoader`. Both must keep working.
- `uv python find --system '>=3.15'` prints the path of a uv-managed or system interpreter in range and skips virtual environments. With none in range it exits 2. Measured locally, it takes about 0.2 s. `uv python install 3.15` (uv 0.8 and later) also puts a `python3.15` executable in uv's bin directory (`~/.local/bin` by default), so a uv install usually lands on `PATH` under its versioned name.
- ci (`.github/workflows/gatedloop.yml`) runs Python 3.9 and 3.13 on `ubuntu-24.04` and `macos-latest`, plus one Ubuntu/3.13 leg on OpenSpec 1.16.0. `PRIMARY` names `ubuntu-24.04` and `3.13`. The push-to-main `record` job has no `setup-python` step, so it runs on the runner's default `python3`. `openspec-latest.yml` uses 3.13.
- `scripts/release status` lists as breaking only the public entries removed from `tests/contract.json` and a raised ledger row version. A raised Python floor would not be reported.

## Goals / Non-Goals

**Goals:**
- One exact floor (3.15), stated once in code and checked against the docs and ci.
- An adopter with any 3.15+ interpreter installed under a versioned name, through `uv` or with `GATEDLOOP_PYTHON`, never has to configure anything. An adopter with none gets one message that says what to run.
- The hooks keep gating on a machine whose default `python3` is old. A guarded command is never let through because the interpreter is missing.

**Non-Goals:**
- Installing Python from the shim itself. It never downloads or installs anything (zero-dep-shim). Only `/gatedloop:gates-init` offers to install, and only after the adopter confirms.
- Rewriting the shim in newer syntax, or adopting new language features in this change.
- A launcher for this repository's own developer scripts (`scripts/*`). They are not shipped. D11 runs them on the floor through the repository's own manifest instead.
- Windows. It is unsupported already: the hooks are bash.
- An exit-78 rule in `agents/merge-runner.md` or `agents/test-author.md`. D12 covers only `skills/tdd-apply/SKILL.md` and `agents/tdd-implementer.md`; the other two are deferred to a later change (a merge that hits exit 78 already fails loud).

## Decisions

### D1. The floor is 3.15, held in one constant

`bin/gates` declares `PYTHON_FLOOR = (3, 15)`. Every other statement of the floor is checked against it by a test: the `- **Python:** 3.15 or later` line in `docs/stability.md`, `Python 3.15+` in `README.md` and `SETUP.md`, the launcher's literal (D2), and the ci matrix's lowest Python (D7).

3.15 is the newest stable CPython minor on python.org on 2026-12-07 (3.15.2). The floor is pinned and never computed. Raising it is a deliberate change under D9.

Alternative considered: 3.13 or 3.14, both still supported. The maintainer chose the newest stable, so the floor does not need raising again for the longest time.

### D2. `bin/gates` starts with a `sh` launcher that is also valid Python

The file's first lines become:

```
#!/bin/sh
"""":
<the launcher, POSIX sh>
exec "$py" "$0" "$@"
"""
```

To `sh`, `"""":` is the no-op command `:`. The launcher runs and `exec` replaces the process, so `sh` never reads past it. To Python, `""""` opens a triple-quoted string that ends at the closing `"""`, so the whole launcher is one string expression. That string is not raw, so the `sh` block holds no `"""` and no backslash other than a valid Python escape; otherwise every run would print a `SyntaxWarning`, and a test compiles the file with warnings as errors. The module's existing docstring becomes `#` comment lines directly after the closing `"""`. It cannot stay a string: only one docstring, comments and blank lines may precede `from __future__ import annotations`, so a second string there is a SyntaxError. The launcher string becomes the module docstring, and nothing reads `__doc__`. `python3 bin/gates …` and `SourceFileLoader` both still work, because Python ignores the shebang.

The launcher picks the first match from this list, and only `command -v` and one optional `python3` run are spent before the `exec`:

1. `GATEDLOOP_PYTHON`, when set and non-empty (an empty value counts as unset). The check is `[ -f "$GATEDLOOP_PYTHON" ] && [ -x "$GATEDLOOP_PYTHON" ]`: the value is a path, never looked up on `PATH`, so a bare name such as `python3.15` does not count. If the check fails, the launcher fails (D3) and says so: an explicit choice that is wrong is reported, not silently replaced.
2. `python3.15`, then `python3.16` to `python3.20`, the first `command -v` finds. Checking the versioned names first costs no process.
3. `python3`, when one run of `python3 -c 'import sys; print("%d.%d.%d" % sys.version_info[:3]); sys.exit(sys.version_info < (3, 15))'` exits 0. The version it prints is kept for D3's message, so one process both tests the interpreter and reports it. Any other exit code, or an exit 0 with no version printed, does not match, and D3 renders that entry as `python3 (no version reported)`.
4. When `uv` is on `PATH`, the path `uv python find --system '>=3.15'` prints, if it exits 0.

It exports `GATEDLOOP_PYTHON_SOURCE` (`env`, `python3.<n>`, `python3` or `uv`) for the doctor (D5) and runs `exec "$py" "$0" "$@"`. `$0` is the path `sh` was started with, which is a full path whenever `gates` is resolved on `PATH`.

The launcher also answers one internal argument, before any Python runs: `gates --python` prints the chosen interpreter and its source on one line and exits 0, or fails as D3 says. The session brief uses it (D4). It never reaches argparse, so it is not part of `tests/contract.json`.

The Python side keeps a backstop. `PYTHON_FLOOR_EXIT_CODE` sits beside `PRECONDITION_EXIT_CODE` and `PYTHON_FLOOR` beside `OPENSPEC_MIN`. The two helpers, `_python_floor_message` and `_python_floor_problem`, are defined directly after the `OPENSPEC_*` constants block. The check is the first statement after those two definitions, before any other top-level code with side effects: with `__name__ == "__main__"`, it checks `sys.version_info >= PYTHON_FLOOR` and, below it, prints D3's message, naming `sys.executable`, and exits 78. This catches `python3.14 bin/gates`, which bypasses the launcher, for as long as the file still parses on that interpreter. A test loading the module with `SourceFileLoader` is not `__main__`, so the check never fires there.

Alternatives considered:
- *Keep the check in Python and hold `bin/gates` to 3.9 syntax forever.* This contradicts raising the floor. `ast.parse(feature_version=(3, 9))` cannot enforce it either: tried here, it accepts a PEP 701 f-string and a parenthesized `with`, both of which 3.9 rejects.
- *Split the shim into a small launcher file and a module.* This changes the path of the module that around 40 test modules load, and the path `gates hook install` records, for no gain over a polyglot.
- *Try newer minors first.* The floor is the version ci proves, so it is tried first.

### D3. No suitable interpreter: one message, exit 78

When nothing in D2's list matches, the launcher writes to stderr, and exits 78:

```
gatedloop: gates needs Python 3.15 or later and found none.
  looked for: GATEDLOOP_PYTHON (unset), python3.15 to python3.20 on PATH, python3 (<its version, "not found" or "no version reported">), uv (<"not on PATH" or "no 3.15+ interpreter">)
  install one:   uv python install 3.15
  without uv:    https://docs.astral.sh/uv/getting-started/installation/ or https://www.python.org/downloads/
  or point gatedloop at one: export GATEDLOOP_PYTHON=/path/to/python3.15
```

The `looked for:` line lists `<place> (<what>)` entries joined by `, `. The launcher lists its four places as shown. A `GATEDLOOP_PYTHON` that is set but not executable renders as `GATEDLOOP_PYTHON (<path>: not executable)`, and the launcher stops there without trying the rest. The Python backstop lists one entry, `this interpreter (<version> at <executable>)`. An empty list renders as `looked for: (nothing)`. The first line and the `install one:`, `without uv:` and `or point gatedloop at one:` lines are fixed and identical in the launcher and the backstop; only the `looked for:` line differs. The `install one:` line is fixed, so `/gatedloop:gates-init` (D6) can offer exactly that command without the prompt naming a version. 78 is `EX_CONFIG` from BSD `sysexits`, the same family `75` comes from. It is distinct from every code a subcommand returns, including `gates hook git-cwd`'s 3, which the hooks read specially. The shim declares `PYTHON_FLOOR_EXIT_CODE = 78`. `tests/test_contract.py` reads it the way it reads `PRECONDITION_EXIT_CODE`, so the snapshot's shared exit codes gain `"78": "no Python at or above the floor was found; nothing ran"`. That is an addition, not a breaking change.

### D4. The hooks: the shim's interpreter by path, helpers on a 3.9 baseline

Every hook that calls the shim does so by path, so the launcher picks its interpreter. The hooks need no change for that.

The helpers stay on any `python3`, and they keep a 3.9 syntax and stdlib baseline. Their job is to decide whether a command is guarded at all. If they required the floor, a machine with no suitable interpreter would leave `matched=0` in `eval` and let a `git commit` through ungated, which is the silent skip `fail-loud-gates` forbids. On the 3.9 baseline the matcher still works, the guarded path calls the shim, and the launcher's exit 78 denies the command with D3's message. `gate-commit.sh`, for example, passes `check-worktree`'s output through and exits 2. Unguarded commands pass, so the adopter can still run the install. A test holds the baseline (task 1.4).

The SessionStart brief runs `"$GATES" --python`. On exit 78 it adds one line to the brief, literally `<the launcher's first stderr line> /gatedloop:gates-init can install one.`: the two parts joined by one space. This costs a `sh` start and a few `command -v` lookups, so the adopter hears about the problem before the first denied commit.

Alternative considered: a shared `hooks/_python.sh` resolver that the helpers also run under. It would duplicate D2's search in a second place that could drift, and it would make the matcher depend on the very interpreter whose absence it must survive.

### D5. `gates doctor` reports the interpreter

`doctor_checks` gains a `python` row, its first row (before the OpenSpec row), filled from `sys.version_info`, `sys.executable` and `GATEDLOOP_PYTHON_SOURCE`:

- **ok**: `3.15.2 at <path> (found as python3.15)`. The source reads `GATEDLOOP_PYTHON` for `env`, `python3`, or `run directly` when the variable is unset because the launcher was bypassed.
- **warn** when the source is `uv`: every `gates` call pays a `uv python find` (about 0.2 s, and the hooks call the shim on every guarded command). The remedy is to put the interpreter on `PATH` under its versioned name, or to set `GATEDLOOP_PYTHON` to the path shown.

The row is advisory like every doctor row. Doctor cannot report a missing interpreter, because it does not run without one: that case is D3's message, which D6 acts on. The PyYAML row is unchanged. It already reports for the running interpreter, and a uv-managed interpreter usually has no PyYAML, which `_mini_yaml` covers.

### D6. `/gatedloop:gates-init` offers the install

Step 0 already runs `gates doctor`. When the command exits 78, the prompt:

1. Quotes the launcher's message. When `uv` is on `PATH`, it offers, via AskUserQuestion, to run the command on its `install one:` line. When `uv` is not installed, it never runs a downloaded installer: it shows the two pages on the message's `without uv:` line (uv's installer, python.org) and asks via AskUserQuestion with two options, `Installed — check again` and `Stop`. `Stop` is a decline (item 3); `Installed — check again` re-runs `gates doctor`. If that still exits 78 and `uv` is now on `PATH`, it offers the `install one:` line as in the uv-present case (maintainer decision, 2026-12-07). If the re-run does not exit 78, step 0 continues with its result as when `gates doctor` first succeeds. Naming `uv` here is an offer, never an invocation of a project command, under the same `stack-agnostic-prompts` carve-out that lets step 1 offer `npm install -g @fission-ai/openspec`. The version comes from the message, never from the prompt.
2. After a confirmed install, runs `gates doctor` again and continues.
3. On a decline, or a `gates doctor` that still exits 78 with no install left to offer (after the `install one:` command ran, or with `uv` still absent), says that gatedloop cannot run without it and stops without writing anything, the same rule as step 1's declined OpenSpec install.

`gates init`, the shim subcommand, gains nothing: it needs the interpreter to run at all.

### D7. ci: the floor and the newest stable, on both operating systems

The matrix's `python` list holds the floor and the newest stable minor, de-duplicated. Today that is `['3.15']`, so each OS has one leg. When 3.16 ships, adding it is the "newest" end, the same way the OpenSpec range widens. `os` becomes `[ubuntu-latest, macos-latest]`, dropping the 3.9 pin. The OpenSpec 1.16.0 leg moves to `ubuntu-latest`/`3.15`, and `PRIMARY` names `ubuntu-latest`/`3.15`. The `record` job gains `actions/setup-python` with the floor, since it runs `./bin/gates` on push to main. `openspec-latest.yml` moves to `3.15`.

A test reads the workflow: its lowest `python` value equals `PYTHON_FLOOR`, and `PRIMARY` names a value in the matrix.

A pre-release leg (3.16 alphas) is not added. It would fail for reasons that are not gatedloop's, and the matrix tracks stable releases only.

### D8. Compatibility code: the ci pin goes, the shim keeps what it has

- **Dropped**: the `ubuntu-24.04` pin and its comment, and the `3.9`/`3.13` legs.
- **Kept**: `from __future__ import annotations` in `bin/gates`. On 3.14 and later, annotations are lazy by default (PEP 649/749), so dropping the import would change how class-level annotations such as `NamedTuple` fields are evaluated, and it gains nothing. Removing it is not clearly safe, so it stays. PEP 749 keeps the import working well past this floor.
- **Kept**: `hooks/_session_brief.py`'s quoted `"str | None"` annotation, under D4's baseline.
- **Kept**: the version normalisations in `tests/test_parser_characterization.py`. They are harmless, and removing them would regenerate `tests/parser-structure.json` for nothing.

The shim has no other version-dependent code: its `ImportError` fallbacks are for PyYAML and `fcntl`.

### D9. The contract: how the floor rises, and the release check

`docs/stability.md`'s environment list states `- **Python:** 3.15 or later`. A new paragraph says:

- the floor is one exact minor, the newest stable at the time it was set;
- it rises only in a minor release;
- a raise is announced in the release before it: that release's `CHANGELOG.md` section and this page name the next floor;
- the raise itself ships under `### Breaking` with a migration step.

0.15.0's raise is the exception: it was decided with no earlier release to announce it in. The page says so once.

`scripts/release status` reads the `- **Python:** X.Y or later` line from `docs/stability.md` at the latest tag and at `HEAD`. When `HEAD`'s is higher, it appends `Python floor raised from X.Y to A.B` to `breaking`, in text and in `--json`. A tag with no such line, or a `HEAD` with none or with one that does not parse, skips the comparison and says so in a note naming which side lacks it, the way a tag with no snapshot does. The text header over the breaking entries becomes `Breaking since <tag> (<n>):`, since a raise is not a removal. A `status` that is not due prints neither in text, as with `contract_note` today; `--json` carries both. The note is its own `status --json` key, `python_floor_note`, and the text output prints it in parentheses after `contract_note`, as it prints that one. `cut` already drafts each `breaking` entry with a `TODO` migration, and `publish` already refuses while one remains. For 0.15.0 the maintainer writes: "Install Python 3.15 or later (`uv python install 3.15`, or python.org), or set `GATEDLOOP_PYTHON` to one; then run `gates doctor`".

### D10. The 1.0 line in `docs/status.md`

"A 1.0, and any support promise, waits until a second person has run one loop end to end; until then the plugin stays 0.x, …" becomes: "1.0 follows 0.15.0. Until then the plugin stays 0.x, and a removal may ship in a minor release with its migration steps." The page's other Python mentions (the header, the stability-contract row, the ci paragraph) move to 3.15. `docs/stability.md`'s pointer ("`status.md`'s 'What's next' says what it waits on") becomes "says when". The spec still forbids the stability page itself from stating when 1.0 comes.

### D11. The suite runs under the floor, whatever PATH a test builds

Once the launcher lands, a test that runs the shim by path (`[bin/gates, …]`, or a hook calling `"${GATES}"`) starts `sh`, which searches `PATH`. Most fixtures build `PATH` around `dirname(sys.executable)` (`tests/_hook_fixture.py`'s `gate_free_path`), so the suite's own interpreter is found there. A fixture that builds a narrower `PATH` would make the launcher fail with 78 for a reason unrelated to the test.

This repository's own `.gates.yaml` runs every gate body that calls Python (the top-level `ci` and `unit`, and each surface's scoped `ci`) with `python3.15` rather than `python3`, so the suite and `scripts/release check` run on the floor on every machine, not on whatever the default `python3` is. ci's `setup-python` puts `python3.15` on `PATH`. A test holds the manifest's interpreter name to `PYTHON_FLOOR`. `scripts/test-parallel` exports `GATEDLOOP_PYTHON=sys.executable` to its child processes when the variable is unset or empty. Every shim run in the suite then uses the suite's interpreter, which is the documented override doing its job. `test-parallel` also refuses to start below `PYTHON_FLOOR`, with one line naming the floor (its own `PYTHON_FLOOR` constant, pinned to the shim's by a test), so a contributor who runs it on an old `python3` sees why. The launcher's own tests (task 1.3) build their environment from scratch, with `GATEDLOOP_PYTHON` unset or set as each case needs. These two `test-parallel` behaviours and the manifest's `python3.15` are this repository's developer tooling, which is not shipped, so no spec scenario states them; task 1.1's tests pin them. A serial `python3 -m unittest discover` run gets no export. It still works when started with a floor interpreter, because the fixtures keep that interpreter's directory on `PATH`.

### D12. The loop halts on exit 78 and reports the install line

A `gates` call that exits 78 ran nothing: the launcher (or the backstop) found no interpreter at or above the floor (D3). That is neither a red gate nor a failed `requires` precondition (75), and nothing the loop can do in the code fixes it. The maintainer decided on 2026-12-08 that the loop prompts say so: on exit 78 the loop stops and reports the message's `install one:` line verbatim, and never retries the call, counts it as a failed attempt, edits code or tests in response, or runs the shim another way (an explicit interpreter, a different path), which is the rephrasing `loop-enforcement` already forbids.

The rule goes into the two prompts that run the loop itself: `skills/tdd-apply/SKILL.md` and `agents/tdd-implementer.md`. The maintainer narrowed it to those two on 2026-12-08 (see the last paragraph of this decision). It names only `exit 78` and the shim's own message. Neither prompt names an install command, a version or a tool: the `install one:` line is the shim's text, quoted, so the prompts stay stack-agnostic (`stack-agnostic-prompts`), the same way D6 takes the version only from that line.

- **Attended** (`tdd-apply` run by a person): the loop stops, shows the user the `install one:` line, and re-runs the same call only after the user says an interpreter is installed.
- **Unattended** (`tdd-implementer`): the agent makes no further `gates` call, since every one would exit 78 too. It skips `gates task changed` and discards only what `git status` shows uncommitted, records no halt row, makes no commit (the commit hook denies one when the shim cannot run, D4), and skips the acceptance brief and policy. It ends with its `HALTED` report, cause `environment`, quoting the `install one:` line in the reason: the task is the one in progress, or before any started the first unchecked one; `gates` is `null`, since the ledger cannot be read; and `acceptance` is `"required"`, since the policy cannot be read and the safe default is that a human decides. The report is then the only record, the one exception to the agent's rule that a report echoes a recorded halt; the implementer's final-report section says so where it names the brief, the `gates` field, `acceptance` and `cause`. The Stop hook lets the stop through, because its `gates discipline check-continue` call exits non-zero, so a halt nobody could record is not re-entered.

**Deferred: the merge runner and the test author.** `agents/merge-runner.md` and `agents/test-author.md` gain no exit-78 rule in this change, and no requirement or scenario covers them; their handling is a non-goal deferred to a later change. Neither is left unsafe. A `gates merge` (or `gates integration`) that exits 78 ran nothing: the launcher printed its message and exited before any Python ran, so nothing is squashed, pushed or archived, and the merge fails loud with the launcher's message on stderr. A test author whose `gates` call exits 78 cannot complete `gates tests handoff`, so nothing is handed off, and its dispatcher's next `gates` call on the same machine exits 78 too. What this change leaves unspecified is only how those two agents word and classify that stop (the verbatim `install one:` line, cause `environment`, the merge runner's clean-up of a checkout §3's conflict route moved); merge-runner.md's exit tables keep no `78` row. The later change adds that.

The prompts are not part of the oracle (`ci` does not grade prompt wording). Task 2.3 is `[oracle: none]` and checks the wording by grep, and convention review is its gate. The plan loop's own prompts (`commands/propose.md`, `commands/planner.md`) are not changed: a planner runs attended and reads the shim's message like any other failed command.

## Risks / Trade-offs

- [The suite has never run on 3.15, so a stdlib change could break a test or the shim] → Before task 1.1, the implementer runs the suite on a 3.15 interpreter. Any break the suite shows is fixed in the task whose test fails, or under task 1.1 when the cause is the interpreter itself. ci then proves 3.15 on every PR from task 1.1 on. 3.15 made UTF-8 mode the default (PEP 686), which only removes a locale dependency.
- [A uv too old to know 3.15 finds no interpreter] → The message names `uv python install 3.15`, and uv says when it does not know the version. Upgrading uv is the adopter's step, and the python.org link is the alternative.
- [`#!/bin/sh` as the shim's shebang reads oddly in a Python file] → A comment directly under the launcher explains the polyglot, and a test proves both readings: the file runs as `sh` and loads as Python.
- [A broken `python3.15` on `PATH`, such as a dangling link, is picked over a working `python3`] → `command -v` finds only executables. A broken interpreter fails loudly when run. Doctor names its path, and `GATEDLOOP_PYTHON` overrides it.
- [The `uv` fallback adds about 0.2 s to every hook call] → It is a fallback only, and doctor warns when it is in use (D5).
- [A Mac adopter upgrades and every guarded command is denied until an install] → That is the intended loud failure. The SessionStart brief says so first (D4), and the 0.15.0 `### Breaking` entry carries the migration step.

## Migration Plan

Adopters: install Python 3.15 or later (`uv python install 3.15`, Homebrew's `python@3.15` or python.org), or set `GATEDLOOP_PYTHON`, then run `gates doctor`. No manifest or ledger changes. Rollback is installing 0.14.x. Nothing written by 0.15.0 is unreadable to 0.14.x, because no ledger, manifest or document shape changes.
