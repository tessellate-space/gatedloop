# Spec Delta

## MODIFIED Requirements

### Requirement: The shim finds an interpreter at or above the floor before running

Run as a command, `gates` SHALL choose an interpreter at or above the floor before any Python runs. It SHALL try, in order: a non-empty `GATEDLOOP_PYTHON`; the versioned names from `python3.<floor minor>` to `python3.20` on `PATH`; `python3` when new enough; and the interpreter `uv` reports outside any virtual environment. It SHALL run the first match with the same arguments. Loading `bin/gates` as a Python module, or running it with an explicit interpreter, SHALL keep working.

#### Scenario: A versioned interpreter is on PATH

- **WHEN** `gates validate` runs and `PATH` holds `python3.13` and a `python3` older than 3.13
- **THEN** the shim runs under `python3.13` with the argument `validate`

#### Scenario: Only a newer minor is on PATH

- **WHEN** `PATH` holds `python3.15` and no `python3.13` or `python3.14`
- **THEN** the shim runs under `python3.15`

#### Scenario: The floor's own name is tried first

- **WHEN** `PATH` holds both `python3.13` and `python3.15`
- **THEN** the shim runs under `python3.13`

#### Scenario: The default python3 is new enough

- **WHEN** `PATH` holds no versioned interpreter and `python3` reports a version at or above the floor
- **THEN** the shim runs under `python3`

#### Scenario: Only uv knows a suitable interpreter

- **WHEN** no interpreter on `PATH` is at or above the floor and `uv` reports one
- **THEN** the shim runs under the interpreter `uv` reported

#### Scenario: An explicit interpreter wins

- **WHEN** `GATEDLOOP_PYTHON` names an executable and `python3.13` is also on `PATH`
- **THEN** the shim runs under the interpreter `GATEDLOOP_PYTHON` names

#### Scenario: An empty explicit interpreter counts as unset

- **WHEN** `GATEDLOOP_PYTHON` is the empty string and `python3.13` is on `PATH`
- **THEN** the shim runs under `python3.13`, as if the variable were unset

#### Scenario: The internal interpreter probe

- **WHEN** `gates --python` runs and a suitable interpreter is found
- **THEN** it prints that interpreter's path and its source on one line and exits 0 without running the shim's Python

### Requirement: The shim fails loud when no interpreter meets the floor

When no candidate matches, or `GATEDLOOP_PYTHON` is set but names no executable, `gates` SHALL exit 78. It SHALL print the floor, each place it looked with what it found there, the line `install one:   uv python install <floor>` and the `GATEDLOOP_PYTHON` override. Run directly by an interpreter below the floor that can parse the file, it SHALL print the same message and exit 78 before any subcommand runs.

#### Scenario: No interpreter anywhere

- **WHEN** `gates doctor` runs with no `GATEDLOOP_PYTHON`, no versioned interpreter, a `python3` below the floor and no `uv` on `PATH`
- **THEN** it exits 78, and stderr names Python 3.13, the old `python3`'s version, `uv python install 3.13` and `GATEDLOOP_PYTHON`

#### Scenario: A wrong explicit interpreter

- **WHEN** `GATEDLOOP_PYTHON` is set to a path that does not exist and `python3.13` is on `PATH`
- **THEN** `gates` exits 78 and its message names that path

#### Scenario: A bare name as the explicit interpreter

- **WHEN** `GATEDLOOP_PYTHON` is `python3.13`, a name rather than a path, and no file of that name is in the working directory
- **THEN** it exits 78 and names `GATEDLOOP_PYTHON` as not executable, without looking the name up on `PATH`

#### Scenario: Run directly by an old interpreter

- **WHEN** an interpreter below the floor runs `bin/gates` directly and parses it
- **THEN** it exits 78 with the message naming that interpreter, and no subcommand runs
