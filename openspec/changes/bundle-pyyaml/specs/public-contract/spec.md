# Spec Delta

## MODIFIED Requirements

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
