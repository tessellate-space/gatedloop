# Proposal

## Why

1.0 fixes the public contract: from then on, a removal ships only in a major release
(`docs/stability.md`). 0.15.0 is the last minor before it, so it is the last chance to
promise only what adopters use (#325). Two subcommands exist only to migrate projects
across renames whose windows have closed, and several others are public although
nothing calls them: no shipped prompt, hook or workflow, and no adopter we know of.
Each one carried into 1.0 as public is a promise the project then has to keep for a
whole major version.

## What Changes

- **Two migration commands are deprecated.** `gates migrate-name` (the plugin rename,
  expired in 0.9.0) and `gates approval migrate` (the 0.5.0 approval-key spelling) print
  a deprecation warning on stderr on every use. The warning says the command is removed
  in 1.0.0 and that nothing replaces it, because the migration window has closed. What
  each command does, its stdout and its exit code are unchanged. Both stay in 0.15.x,
  the one further release the deprecation policy requires.
- **The removal is recorded, not made.** `design.md` lists the compatibility code that
  goes with each command in 1.0.0, and what still reads it today. The removal is a
  separate 1.0.0 change.
- **A third visibility: `unstable`.** A subcommand in `tests/contract.json` is now
  `public`, `internal` (a bundled hook or prompt calls it) or `unstable` (it works, and
  nothing promises its shape). `unstable` entries carry their reason, like `internal`
  ones, and `docs/stability.md` lists them as outside the contract.
- **Three public subcommands become `unstable`:** `gates marker check-remote`,
  `gates usage show` and `gates approval policy`. **BREAKING** for the contract only:
  they keep working, but `scripts/release status` reports each one as leaving the public
  contract at the 0.15.0 cut, and its migration step is "still works; no longer covered by the contract (docs/stability.md); nothing to migrate".
- **Three of the six named in #325 stay where they are, for a stated reason:**
  - `gates gate-marker clear` is already outside the contract (under the `internal`
    `gate-marker`). It is reclassified `unstable`, since no hook calls `clear`, only
    `check`.
  - `gates audit` is already `internal`, and two bundled hooks call it
    (`hooks/continue-loop.sh`, `hooks/gate-merge.sh`). It stays `internal`, and its
    recorded reason names both hooks.
  - `gates approval sha` stays **public**. The plan-check job in
    `docs/running-at-scale.md` calls it, SETUP presents it as the way to compute an
    approval, and the `plan-preflight` spec names its output as an observable.
- **The contract records deprecations.** A deprecated subcommand's entry in
  `tests/contract.json` carries the release that removes it, read from the same table
  the shim warns from, so the warning and the record cannot disagree.
- **The docs follow.** README, SETUP, AUTOMATION and `docs/running-at-scale.md` mark
  `check-remote` and `usage show` as outside the contract, and the passages on the two
  migration commands say they are deprecated. `docs/stability.md` adds the `unstable`
  class and a list of deprecated subcommands. RELEASING.md's `## Breaking changes`
  gains the route for taking a surface out of the contract without removing it.
- **Untouched:** `gates epics`, `gates stats` (every flag) and pull-request mode.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `public-contract`: the snapshot's visibility gains `unstable`; a deprecated subcommand
  warns on every use and its entry records the removing release; `docs/stability.md`
  lists `unstable` subcommands and deprecated ones.

## Impact

- `bin/gates`: one table of deprecated subcommands and the warning it drives, at the two
  commands' entry points. No parser change, so `tests/parser-structure.json` is
  unchanged.
- `tests/test_contract.py` (an `unstable` map beside `CONTRACT_INTERNAL`, and the
  `deprecated` field) and a regenerated `tests/contract.json`.
- Docs: `docs/stability.md`, RELEASING.md, README.md, SETUP.md, AUTOMATION.md,
  `docs/running-at-scale.md`.
- Adopters: nothing changes in behaviour. A script that calls one of the two
  deprecated commands sees one extra stderr line.
- Release: at the 0.15.0 cut, `scripts/release status` lists the three subcommands moved
  to `unstable` under breaking; each needs its migration step written before `publish`.
