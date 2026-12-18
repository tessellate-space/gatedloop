# Spec Delta

## MODIFIED Requirements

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
