# Spec Delta

## ADDED Requirements

### Requirement: Refusing a commit that stales completion evidence is offered to every project

The catalogue SHALL hold a `stale-markers` item, introduced in 0.15.0, that applies to every project and counts as acted on when the manifest declares `loop.stale-markers`. Its question SHALL say that under `refuse` a commit after the final gates that changes more than ledger rows is denied until `gates ledger ack-stale` records why, and that under `allow` it is reported and allowed. Its options SHALL be `allow`, `refuse`, and declining.

#### Scenario: Listed until decided

- **WHEN** the installed plugin is 0.15.0 or later and the manifest does not declare `loop.stale-markers`
- **THEN** `gates adoption status` lists `stale-markers`

#### Scenario: Decided

- **WHEN** the manifest declares `loop.stale-markers: refuse`
- **THEN** `stale-markers` is not listed
