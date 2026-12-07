# Spec Delta

## MODIFIED Requirements

### Requirement: The supported environment is declared in one place and stated the same everywhere

The repository SHALL declare a minimum Python version as one exact minor (the floor), a supported OpenSpec range (a minimum and the highest version tested), and the supported operating systems. `README.md`, `SETUP.md` and `docs/stability.md` SHALL state the same values. A test SHALL check that the shim's range constants and its Python floor constant match `docs/stability.md`, and that the floor is the lowest Python the pull-request ci matrix runs.

#### Scenario: The page and the code drift

- **WHEN** a change raises the shim's highest tested OpenSpec version without editing `docs/stability.md`
- **THEN** `gates run ci` fails, naming both values

#### Scenario: The floor moves in one place only

- **WHEN** a change sets the shim's Python floor to 3.16 and leaves `docs/stability.md` at 3.15
- **THEN** `gates run ci` fails, naming both values

#### Scenario: The ci matrix runs below or above the floor

- **WHEN** the pull-request workflow's lowest `python` value differs from the shim's floor
- **THEN** `gates run ci` fails, naming both values

### Requirement: ci runs on the declared environment, and a scheduled run watches OpenSpec's latest

The pull-request ci SHALL run `gates run ci` on each supported OS, with the Python floor and the newest stable Python, as one leg when they are the same minor, and with the OpenSpec minimum and highest tested version. The OpenSpec minimum SHALL run on every OS and Python leg. The highest tested version, when it differs from the minimum, SHALL run on at least one leg. Only one leg, on the OpenSpec minimum, SHALL publish the `gatedloop/ci` and `gatedloop/tests` statuses. Every workflow job that runs the shim SHALL set up a Python at or above the floor. A scheduled job SHALL run the same `ci` against OpenSpec's latest release. It SHALL NOT be a required status.

#### Scenario: A construct the minimum Python lacks

- **WHEN** a change uses syntax the declared minimum Python cannot parse
- **THEN** the minimum-Python leg of the pull-request ci fails

#### Scenario: OpenSpec ships a breaking release

- **WHEN** a new OpenSpec release changes a JSON shape the shim reads
- **THEN** the scheduled job fails within a week, while pull-request ci on the declared range stays green

#### Scenario: The highest tested OpenSpec breaks the suite

- **WHEN** a change passes on the OpenSpec minimum but fails `gates run ci` on the highest tested version
- **THEN** the highest-tested leg fails the workflow run, and it publishes no `gatedloop/ci` or `gatedloop/tests` status

#### Scenario: The record job on push to main

- **WHEN** the push-to-main job runs `gates record-merged` on a runner whose default `python3` is below the floor
- **THEN** it runs under the Python the job set up, not the runner's default

## ADDED Requirements

### Requirement: The Python floor rises only in a minor release, with notice

`docs/stability.md` SHALL say that the floor is one exact minor, that it rises only in a minor release, and that a raise is announced in the release before it, in that release's changelog section and on the page. It SHALL say that a raise ships under a `### Breaking` changelog entry with a migration step. The shared exit codes SHALL include `78`, for a run that found no Python at or above the floor and ran nothing.

#### Scenario: An adopter checks how long their Python is supported

- **WHEN** an adopter reads `docs/stability.md`
- **THEN** it names the floor, and says that a raise comes only in a minor release announced in the release before

#### Scenario: The exit code is in the snapshot

- **WHEN** `tests/contract.json` is regenerated
- **THEN** its shared exit codes include `78`
