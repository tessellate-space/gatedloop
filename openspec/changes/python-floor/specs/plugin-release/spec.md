# Spec Delta

## MODIFIED Requirements

### Requirement: Contract removals since the tag are reported as breaking

`scripts/release status` SHALL compare `tests/contract.json` at the latest `v*` tag with the one at `HEAD`. It SHALL list each removed `public` entry, and a raised ledger row version, under `breaking`, in text and in `--json`. It SHALL also compare the `- **Python:** X.Y or later` line of `docs/stability.md` at the tag with the one at `HEAD`, and list a raised floor under `breaking` as `Python floor raised from <old> to <new>`. Additions, `internal` entries, a lowered or unchanged floor, a tag that has no snapshot, a tag whose page has no such line, and a `HEAD` whose page has no such line or one that does not parse SHALL NOT count as breaking; each skipped comparison SHALL be reported as skipped. The suggested level SHALL NOT change, so `status` still never suggests `major`.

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
- **THEN** `status` reports no floor change as breaking
