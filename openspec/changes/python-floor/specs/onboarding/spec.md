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

When `gates doctor` exits 78 at `/gatedloop:gates-init`'s first step and `uv` is on `PATH`, it SHALL offer to run the message's `install one:` line. With `uv` absent, it SHALL run no installer, show the `without uv:` pages, wait, and re-run `gates doctor`; if that exits 78 with `uv` now on `PATH`, it SHALL make that offer. It SHALL install nothing unconfirmed and take the version only from the message. On a decline, or an exit 78 with nothing left to offer, it SHALL stop and write nothing.

#### Scenario: The adopter accepts the install

- **WHEN** `gates doctor` exits 78, `uv` is on `PATH` and the adopter confirms
- **THEN** the command runs the install line's command, re-runs `gates doctor` and continues onboarding

#### Scenario: uv is absent and the adopter installs one

- **WHEN** `gates doctor` exits 78, `uv` is not on `PATH`, and the adopter says they have installed uv or Python from the pages shown
- **THEN** the command runs no installer itself and re-runs `gates doctor`; if that exits 78 and `uv` is now on `PATH`, it offers the `install one:` line as when `uv` was present, if it does not exit 78, onboarding continues as when `gates doctor` first succeeds; and if it exits 78 with `uv` still absent, it stops and writes nothing

#### Scenario: The adopter declines

- **WHEN** `gates doctor` exits 78 and the adopter declines the install
- **THEN** the command says gatedloop cannot run without it and stops, with no `.gates.yaml` or rules-doc written
