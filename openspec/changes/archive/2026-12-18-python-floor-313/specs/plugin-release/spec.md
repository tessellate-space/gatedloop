# Spec Delta

## MODIFIED Requirements

### Requirement: Contract removals since the tag are reported as breaking

`scripts/release status` SHALL compare `tests/contract.json` at the latest `v*` tag with the one at `HEAD`. It SHALL list each removed `public` entry, and a raised ledger row version, under `breaking`, in text and in `--json`. It SHALL also compare the `- **Python:** X.Y or later` line of `docs/stability.md` at the tag with the one at `HEAD`, and list a raised floor under `breaking` as `Python floor raised from <old> to <new>`. A lowered floor SHALL be reported as the note `Python floor lowered from <old> to <new> (not breaking: support widens)`, in text and in `--json`, and never under `breaking`. It SHALL compare the snapshot's `yaml_parser` at the tag with `HEAD`'s, and list a `HEAD` value that differs as `YAML parser changed from <old> to <new>`, where a tag snapshot with no `yaml_parser` reads as `PyYAML when importable, otherwise _mini_yaml`. A `HEAD` snapshot with no `yaml_parser` SHALL NOT count as breaking. Additions, `internal` entries, a lowered or unchanged floor, a tag that has no snapshot, a tag whose page has no such line, and a `HEAD` whose page has no such line or one that does not parse SHALL NOT count as breaking; each skipped comparison SHALL be reported as skipped. The suggested level SHALL NOT change, so `status` still never suggests `major`.

#### Scenario: A flag was removed since the tag

- **WHEN** a public flag in the snapshot at the latest tag is absent at `HEAD`
- **THEN** `status` reports it under breaking

#### Scenario: Only additions

- **WHEN** the snapshot at `HEAD` only adds entries to the one at the tag
- **THEN** `status` reports nothing as breaking

#### Scenario: The tag predates the snapshot

- **WHEN** the latest tag has no `tests/contract.json`
- **THEN** `status` reports nothing as breaking, and says the comparison was skipped

#### Scenario: The Python floor was raised since the tag

- **WHEN** `docs/stability.md` states `3.9 or later` at the latest tag and `3.15 or later` at `HEAD`
- **THEN** `status` reports `Python floor raised from 3.9 to 3.15` under breaking, and `cut` drafts it as a `### Breaking` entry with a `TODO` migration

#### Scenario: The tag's page states no floor

- **WHEN** the latest tag's `docs/stability.md` has no Python line, or no such file exists at the tag
- **THEN** `status` reports no floor change as breaking, and says the floor comparison was skipped

#### Scenario: HEAD's page states no floor

- **WHEN** `HEAD`'s `docs/stability.md` has no Python line, or one that does not parse as `X.Y`
- **THEN** `status` reports no floor change as breaking, and says the floor comparison was skipped for `HEAD`

#### Scenario: The floor was lowered or left unchanged

- **WHEN** `docs/stability.md` states the same floor at the tag and at `HEAD`, or a lower one at `HEAD`
- **THEN** `status` reports no floor change as breaking, and an unchanged floor gives no floor note

#### Scenario: The floor was lowered since the tag

- **WHEN** `docs/stability.md` states `3.15 or later` at the latest tag and `3.13 or later` at `HEAD`
- **THEN** `status --json` lists nothing under `breaking` for the floor and its `python_floor_note` is `Python floor lowered from 3.15 to 3.13 (not breaking: support widens)`, a due `status` prints that note in text, and `cut` drafts no `### Breaking` entry for it

#### Scenario: The YAML parser changed since the tag

- **WHEN** the latest tag's snapshot has no `yaml_parser` and `HEAD`'s names `PyYAML 6.0.4 (bundled)`
- **THEN** `status` reports `YAML parser changed from PyYAML when importable, otherwise _mini_yaml to PyYAML 6.0.4 (bundled)` under breaking, and `cut` drafts it as a `### Breaking` entry with a `TODO` migration

#### Scenario: The bundled parser's version was bumped

- **WHEN** the tag's snapshot names `PyYAML 6.0.4 (bundled)` and `HEAD`'s names `PyYAML 6.0.5 (bundled)`
- **THEN** `status` reports `YAML parser changed from PyYAML 6.0.4 (bundled) to PyYAML 6.0.5 (bundled)` under breaking

#### Scenario: The parser is unchanged

- **WHEN** the tag's and `HEAD`'s snapshots name the same `yaml_parser`
- **THEN** `status` reports no parser change as breaking
