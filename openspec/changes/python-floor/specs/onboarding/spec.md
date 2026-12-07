# Spec Delta

## ADDED Requirements

### Requirement: The doctor reports the interpreter the shim runs under

`gates doctor` SHALL report the Python version the shim runs under, its path, and how it was found: `GATEDLOOP_PYTHON`, a versioned name on `PATH`, `python3`, `uv`, or run directly without the launcher. The row SHALL be ok, except when the interpreter was found through `uv`. Then it SHALL warn, advisory only, that every call pays for the lookup, and name the remedy: the interpreter on `PATH` under its versioned name, or `GATEDLOOP_PYTHON` set to the path shown.

#### Scenario: Found as a versioned name

- **WHEN** `gates doctor` runs under an interpreter the launcher found as `python3.15`
- **THEN** its `python` row is ok and names the version, the path and `python3.15`

#### Scenario: Found through uv

- **WHEN** `gates doctor` runs under an interpreter the launcher found through `uv`
- **THEN** its `python` row warns and names `GATEDLOOP_PYTHON` with that interpreter's path

#### Scenario: Run directly

- **WHEN** `bin/gates doctor` runs with an explicit interpreter, bypassing the launcher
- **THEN** its `python` row is ok and says the shim was run directly

### Requirement: Onboarding offers to install a Python the shim can run under

When `gates doctor` exits 78 at `/gatedloop:gates-init`'s first step, the command SHALL offer to run the command on the message's `install one:` line. When `uv` is absent, it SHALL first offer uv's installer or a manual install from python.org. It SHALL install nothing without explicit confirmation, and SHALL take the version only from the message. On a decline, or a second exit 78, it SHALL stop without writing anything.

#### Scenario: The adopter accepts the install

- **WHEN** `gates doctor` exits 78, `uv` is on `PATH` and the adopter confirms
- **THEN** the command runs the install line's command, re-runs `gates doctor` and continues onboarding

#### Scenario: The adopter declines

- **WHEN** `gates doctor` exits 78 and the adopter declines the install
- **THEN** the command says gatedloop cannot run without it and stops, with no `.gates.yaml` or rules-doc written
