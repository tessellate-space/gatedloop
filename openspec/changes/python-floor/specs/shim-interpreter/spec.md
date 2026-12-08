# Spec Delta

## Purpose

How the `gates` shim finds a Python at or above the declared floor before any of its Python runs, how it fails when there is none, and what the bundled hooks rely on.

## ADDED Requirements

### Requirement: The shim finds an interpreter at or above the floor before running

Run as a command, `gates` SHALL choose an interpreter at or above the floor before any Python runs. It SHALL try, in order: a non-empty `GATEDLOOP_PYTHON`; the versioned names from `python3.<floor minor>` to five minors above it on `PATH`; `python3` when new enough; and the interpreter `uv` reports outside any virtual environment. It SHALL run the first match with the same arguments. Loading `bin/gates` as a Python module, or running it with an explicit interpreter, SHALL keep working.

#### Scenario: A versioned interpreter is on PATH

- **WHEN** `gates validate` runs and `PATH` holds `python3.15` and a `python3` older than 3.15
- **THEN** the shim runs under `python3.15` with the argument `validate`

#### Scenario: Only a newer minor is on PATH

- **WHEN** `PATH` holds `python3.17` and no `python3.15`
- **THEN** the shim runs under `python3.17`

#### Scenario: The default python3 is new enough

- **WHEN** `PATH` holds no versioned interpreter and `python3` reports a version at or above the floor
- **THEN** the shim runs under `python3`

#### Scenario: Only uv knows a suitable interpreter

- **WHEN** no interpreter on `PATH` is at or above the floor and `uv` reports one
- **THEN** the shim runs under the interpreter `uv` reported

#### Scenario: An explicit interpreter wins

- **WHEN** `GATEDLOOP_PYTHON` names an executable and `python3.15` is also on `PATH`
- **THEN** the shim runs under the interpreter `GATEDLOOP_PYTHON` names

#### Scenario: An empty explicit interpreter counts as unset

- **WHEN** `GATEDLOOP_PYTHON` is the empty string and `python3.15` is on `PATH`
- **THEN** the shim runs under `python3.15`, as if the variable were unset

#### Scenario: The internal interpreter probe

- **WHEN** `gates --python` runs and a suitable interpreter is found
- **THEN** it prints that interpreter's path and its source on one line and exits 0 without running the shim's Python

### Requirement: The shim fails loud when no interpreter meets the floor

When no candidate matches, or `GATEDLOOP_PYTHON` is set but names no executable, `gates` SHALL exit 78. It SHALL print the floor, each place it looked with what it found there, the line `install one:   uv python install <floor>` and the `GATEDLOOP_PYTHON` override. Run directly by an interpreter below the floor that can parse the file, it SHALL print the same message and exit 78 before any subcommand runs.

#### Scenario: No interpreter anywhere

- **WHEN** `gates doctor` runs with no `GATEDLOOP_PYTHON`, no versioned interpreter, a `python3` below the floor and no `uv` on `PATH`
- **THEN** it exits 78, and stderr names Python 3.15, the old `python3`'s version, `uv python install 3.15` and `GATEDLOOP_PYTHON`

#### Scenario: A wrong explicit interpreter

- **WHEN** `GATEDLOOP_PYTHON` is set to a path that does not exist and `python3.15` is on `PATH`
- **THEN** `gates` exits 78 and its message names that path

#### Scenario: A bare name as the explicit interpreter

- **WHEN** `GATEDLOOP_PYTHON` is `python3.15`, a name rather than a path, and no file of that name is in the working directory
- **THEN** it exits 78 and names `GATEDLOOP_PYTHON` as not executable, without looking the name up on `PATH`

#### Scenario: Run directly by an old interpreter

- **WHEN** an interpreter below the floor runs `bin/gates` directly and parses it
- **THEN** it exits 78 with the message naming that interpreter, and no subcommand runs

### Requirement: The bundled hooks gate under the shim's interpreter and never skip for want of one

Every bundled hook SHALL call the shim by its path, so that the shim's own interpreter choice applies. The hooks' helper scripts SHALL run on any `python3` from 3.9 on, so that a hook still recognises a guarded command when no interpreter meets the floor. A guarded command SHALL then be denied with the shim's message, never allowed. The SessionStart brief SHALL say when no interpreter meets the floor and point to `/gatedloop:gates-init`.

#### Scenario: A commit with no suitable interpreter

- **WHEN** the commit hook sees `git commit -m x` and the shim exits 78
- **THEN** the hook denies the commit and its message names the floor

#### Scenario: An unguarded command with no suitable interpreter

- **WHEN** the commit hook sees `ls` and no interpreter meets the floor
- **THEN** the hook allows it

#### Scenario: The brief on a machine with no suitable interpreter

- **WHEN** a session starts and `gates --python` exits 78
- **THEN** the brief's context names the floor and `/gatedloop:gates-init`

#### Scenario: A helper uses syntax 3.9 cannot parse

- **WHEN** a change adds a `match` statement to `hooks/_gate_match.py` or `hooks/_session_brief.py`
- **THEN** `gates run ci` fails, naming the file

### Requirement: The loop halts on a missing interpreter and reports the install line

When a `gates` call exits 78, the tdd-apply loop and the agents it dispatches SHALL treat it as a missing interpreter: not a red gate, not a failed precondition, and not a failed attempt. They SHALL NOT retry the call, edit code or tests in response, or run the shim another way, and SHALL report the message's `install one:` line verbatim. An unattended agent SHALL halt with a clean tree and cause `environment`, and SHALL NOT try to record the halt or commit, since both need the same interpreter.

#### Scenario: An unattended implementer meets exit 78

- **WHEN** the tdd-implementer runs `gates run unit` and it exits 78
- **THEN** it discards the task's partial work, edits no code, does not re-run the gate, and ends with a `HALTED` report whose cause is `environment` and whose reason quotes the `install one:` line

#### Scenario: The attended loop meets exit 78

- **WHEN** the tdd-apply skill runs a `gates` command that exits 78
- **THEN** it stops, shows the user the `install one:` line, and re-runs the command only after the user says an interpreter is installed

#### Scenario: The merge runner meets exit 78

- **WHEN** the merge runner runs `gates merge <change>` and it exits 78
- **THEN** it halts with cause `environment`, quoting the `install one:` line, without re-running the merge
