## MODIFIED Requirements

### Requirement: The public surface is recorded in one checked-in snapshot

The repository SHALL hold `tests/contract.json`, a snapshot of the public surface:
- `gates` subcommands and flags;
- exit codes;
- status contexts;
- manifest keys;
- the `handoff`, `stats` and `approval check --json` document keys;
- ledger fields.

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
- **THEN** it holds the reserved exit codes, every `gatedloop/<gate>` context, the top-level keys of `schema/gates.schema.json`, the top-level keys of `gates handoff --json`, `gates stats --json` and `gates approval check --json`, the ledger row fields and the row version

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

## ADDED Requirements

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
