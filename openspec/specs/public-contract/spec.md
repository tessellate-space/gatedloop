# public-contract Specification

## Purpose
TBD - created by archiving change stability-contract. Update Purpose after archive.

## Requirements

### Requirement: The public surface is recorded in one checked-in snapshot

The repository SHALL hold `tests/contract.json`, a snapshot of the public surface:
- `gates` subcommands and flags;
- exit codes;
- status contexts;
- manifest keys;
- the `handoff`, `stats` and `approval check --json` document keys;
- ledger fields;
- the YAML parser the shim reads every file with, and its version.

Each subcommand SHALL be marked `public`, `internal` or `unstable`. It is `internal` only when it is listed, with a reason, as invoked solely by bundled hooks or prompts. It is `unstable` only when it is listed, with a reason, as a subcommand that works but that nothing bundled calls and no release promises. A subcommand takes the class of the longest listed path that is it or a parent of it, and a path listed as both `internal` and `unstable` SHALL fail the snapshot's generation.

#### Scenario: The snapshot names an internal subcommand

- **WHEN** `tests/contract.json` is generated
- **THEN** `discipline` is recorded as `internal`, with its reason, and `run` as `public`

#### Scenario: The snapshot names an unstable subcommand

- **WHEN** `tests/contract.json` is generated
- **THEN** `marker check-remote`, `usage show`, `approval policy` and `gate-marker clear` are recorded as `unstable`, each with its reason, while `marker publish`, `usage record` and `approval sha` are `public` and `gate-marker check` and `audit` are `internal`

#### Scenario: A path classified twice

- **WHEN** a subcommand path is listed both as `internal` and as `unstable`
- **THEN** generating the snapshot fails, naming the path

#### Scenario: The snapshot names every listed surface

- **WHEN** `tests/contract.json` is generated
- **THEN** it holds the reserved exit codes, every `gatedloop/<gate>` context, the top-level keys of `schema/gates.schema.json`, the top-level keys of `gates handoff --json`, `gates stats --json` and `gates approval check --json`, the ledger row fields and the row version, and `yaml_parser` naming the bundled PyYAML and its version

### Requirement: ci fails when the code and the snapshot disagree

A test module SHALL regenerate the snapshot from the code and compare it with `tests/contract.json`. On any difference, it SHALL fail, printing the difference and the command that rewrites the snapshot. An addition fails as well as a removal, so no surface enters the contract unreviewed.

#### Scenario: A flag is renamed

- **WHEN** a change renames a `gates` flag and does not update `tests/contract.json`
- **THEN** `gates run ci` fails, naming the removed flag and the added one

#### Scenario: The snapshot is updated deliberately

- **WHEN** the same change also rewrites the snapshot with the printed command
- **THEN** the test passes, and the PR's diff shows the rename in `tests/contract.json`

#### Scenario: A subcommand is added unreviewed

- **WHEN** a change adds a `gates` subcommand without updating the snapshot
- **THEN** the test fails, naming the new subcommand

### Requirement: Every ledger row carries a row version

Every row the shim appends SHALL carry `v`, an integer starting at `1`. The shim sets it itself, so no caller can omit or forge it. A row without `v` SHALL be read as version 1, the version every row written before the field had.

#### Scenario: New rows are versioned

- **WHEN** any gate run appends a row
- **THEN** the row carries `"v": 1`

#### Scenario: A ledger written before versioning

- **WHEN** `gates stats` reads a ledger whose rows have no `v`
- **THEN** it reports them exactly as before this change

### Requirement: A reader refuses a ledger row newer than it knows

Every ledger reader SHALL go through one shared check. A row whose `v` is greater than the highest version the shim reads SHALL make the command exit non-zero, naming the ledger file and both versions, and saying to update the plugin. Such a row SHALL NOT be skipped silently, and SHALL NOT be read as an older one.

#### Scenario: A ledger written by a newer plugin

- **WHEN** a teammate on a newer plugin commits a ledger row with `v: 2`, and `gates merge` runs on a plugin that reads version 1
- **THEN** the merge exits non-zero, naming the file and both versions, and no merge row is written

#### Scenario: A committed row read from a tree

- **WHEN** a `v: 2` row is read out of a commit's ledger blobs rather than the working tree
- **THEN** the same refusal applies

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

The pull-request ci SHALL run `gates run ci` on each supported OS, with the Python floor and the newest stable Python, as one leg when they are the same minor, and with the OpenSpec minimum and highest tested version. The OpenSpec minimum SHALL run on every OS and Python leg. The highest tested version, when it differs from the minimum, SHALL run on at least one leg. Only one leg, on the OpenSpec minimum, SHALL publish the `gatedloop/ci` and `gatedloop/tests` statuses. Every workflow job that runs the shim SHALL set up a Python at or above the floor. A scheduled job SHALL run the same `ci` against OpenSpec's latest release. It SHALL NOT be a required status. When the scheduled job fails, it SHALL open one GitHub issue labelled `openspec-canary`, or comment on the open one, naming the run and the OpenSpec version; when it passes, it SHALL close the open one.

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

#### Scenario: The scheduled job fails for the first time

- **WHEN** the scheduled job fails and no open issue carries the `openspec-canary` label
- **THEN** it opens one, labelled `openspec-canary`, naming the run and the OpenSpec version

#### Scenario: The scheduled job keeps failing

- **WHEN** the scheduled job fails and an open issue carries the `openspec-canary` label
- **THEN** it comments on that issue and opens no other

#### Scenario: The scheduled job passes again

- **WHEN** the scheduled job passes and an open issue carries the `openspec-canary` label
- **THEN** it closes that issue, naming the passing run

### Requirement: The contract and its deprecation policy are written down

`docs/stability.md` SHALL state what the contract covers and what it does not. It SHALL also state the deprecation policy:
1. a surface is deprecated with a warning on use;
2. it is kept for at least one further release;
3. it is removed under a `### Breaking` changelog entry with a migration step.

The page SHALL list each deprecated subcommand with the release that removes it, and SHALL say that an `unstable` subcommand is outside the contract. The page SHALL NOT state when the project reaches 1.0.

#### Scenario: A removal while the version is 0.x

- **WHEN** a maintainer reads the policy before removing a deprecated flag on a 0.x version
- **THEN** it says that the removal may ship in a minor release, and that from 1.0 it may ship only in a major

#### Scenario: What is outside the contract

- **WHEN** an adopter checks whether a prompt's wording or a human-readable line is covered
- **THEN** the page says that neither is covered, and neither is an `internal` or an `unstable` subcommand

#### Scenario: What is deprecated

- **WHEN** an adopter checks whether `gates migrate-name` will stay
- **THEN** the page lists it as deprecated and removed in 1.0.0, with nothing replacing it

### Requirement: A deprecated subcommand warns on every use

The shim SHALL keep one table of deprecated subcommands, each with the release that removes it. Each listed subcommand SHALL print one line on stderr before any other output, naming the subcommand, the removing release and its replacement or that nothing replaces it. Its stdout, exit code and effects SHALL be unchanged. No unlisted subcommand SHALL print the line.

In 0.15.0 the table SHALL list `migrate-name` and `approval migrate`, both removed in 1.0.0 with nothing replacing them.

#### Scenario: Running a deprecated command

- **WHEN** `gates migrate-name` runs in a project that already uses only the new names
- **THEN** stderr's first line names `gates migrate-name`, `1.0.0` and that nothing replaces it, stdout says there is nothing to migrate, and the exit code is 0

#### Scenario: A deprecated command that refuses

- **WHEN** `gates approval migrate no-such-change` runs
- **THEN** stderr's first line is the deprecation warning, the refusal naming `no-such-change` follows it, and the exit code is 1

#### Scenario: A deprecated command in a project still holding the earlier state directory

- **WHEN** `gates migrate-name` runs in a project holding the earlier state directory
- **THEN** it warns, then moves the directory to `.gatedloop/` as before, and exits 0

#### Scenario: Any other subcommand

- **WHEN** `gates validate` or `gates approval check` runs
- **THEN** no deprecation line is printed

### Requirement: The snapshot records each deprecation

A deprecated subcommand's entry in `tests/contract.json` SHALL carry the release that removes it, read from the shim's table of deprecations, and SHALL stay `public` until the removal.

#### Scenario: The snapshot records the deprecation

- **WHEN** `tests/contract.json` is generated
- **THEN** the `migrate-name` and `approval migrate` entries are `public` and carry `"deprecated": "1.0.0"`, and no other entry carries `deprecated`

### Requirement: The Python floor rises only in a minor release, with notice

`docs/stability.md` SHALL say that the floor is one exact minor, the newest minor that is widely installed and still supported upstream when it was set, that it rises only in a minor release, and that a raise is announced in the release before it, in that release's changelog section and on the page. It SHALL say that a raise ships under a `### Breaking` changelog entry with a migration step. It SHALL say that a lowered floor widens support, is not breaking, may ship in any release without earlier notice, and is named in that release's changelog section. The shared exit codes SHALL include `78`, for a run that found no Python at or above the floor and ran nothing.

#### Scenario: An adopter checks how long their Python is supported

- **WHEN** an adopter reads `docs/stability.md`
- **THEN** it names the floor, and says that a raise comes only in a minor release announced in the release before

#### Scenario: An adopter reads what a lowered floor means

- **WHEN** an adopter reads `docs/stability.md` after a release that lowered the floor
- **THEN** it says that a lowered floor is not breaking and needs no action from an adopter whose interpreter met the old floor

#### Scenario: The exit code is in the snapshot

- **WHEN** `tests/contract.json` is regenerated
- **THEN** its shared exit codes include `78`

### Requirement: Tests that run OpenSpec never write outside a temporary home

Every test that starts the real `openspec init` or `openspec update` SHALL run it with
`HOME`, `XDG_CONFIG_HOME` and `XDG_DATA_HOME` pointed into a temporary directory, and
SHALL run whatever it then checks under the same environment. A test SHALL fail when
any test module starts either command without that environment.

#### Scenario: A 2.x global install during the suite

- **WHEN** the suite runs with OpenSpec 2.4.1 on `PATH`, whose `init --tools claude` installs skills into the home directory
- **THEN** the skills land in the temporary home, and the developer's `~/.agents` and `~/.claude` are untouched

#### Scenario: A new test forgets the isolation

- **WHEN** a test module starts `openspec init` without the temporary-home environment
- **THEN** `gates run ci` fails, naming the module
