# Stability

What an adopter of gatedloop can rely on across versions, and how a part of it is
retired. When gatedloop reaches 1.0 is not decided here; [`status.md`](./status.md)'s
"What's next" says when.

## Supported environment

- **OpenSpec CLI:** `1.14.3` (minimum) to `1.16.0` (highest tested)
- **Python:** 3.13 or later
- **Operating systems:** macOS and Linux

Windows is not supported: the hooks are bash.

The Python floor is one exact minor, the newest minor that is widely installed and still
supported upstream when it was set. It rises only in a minor release. A raise is announced
in the release before it, in that release's `CHANGELOG.md` section and on this page, and
the raise itself ships under `### Breaking` with a migration step. A lowered floor widens
what is supported, so it is not breaking: it may ship in any release without earlier
notice, needs nothing from an adopter whose interpreter met the old floor, and is named in
that release's `CHANGELOG.md` section. 0.15.0's raise from 3.9 to 3.15 is the exception to
the raise rule: it was decided with no earlier release to announce it in. The release after
it lowered the floor to 3.13 under this rule (`python-floor-313`).

Pull-request ci runs the suite, each leg under its own Python, on the operating systems with the floor and the
newest stable Python (one leg each while they are the same minor; today the floor is 3.13
and the newest stable is 3.15, so two per operating system), all against the minimum OpenSpec (`1.14.3`). One further
leg runs the highest tested OpenSpec (`1.16.0`) on Ubuntu with Python 3.13 only, so
that end of the range is not crossed with the other operating system or Python. A weekly job runs
the same `ci` against OpenSpec's latest release, outside the range, as an early
warning. It is not a required check. `gates doctor` warns, without failing, when the
installed OpenSpec is outside the range. The range widens when ci proves a new end;
`OPENSPEC_MIN` and `OPENSPEC_MAX_TESTED` in `bin/gates` and the line above change
together, and a test fails if they don't.

## What the contract covers

The contract is recorded in [`tests/contract.json`](../tests/contract.json), and ci
fails when the code and that file disagree, so no change to it lands unreviewed:

- every public `gates` subcommand, with its flags and positionals;
- the exit codes, including `75` for a failed precondition, `78` for no Python at
  or above the floor, and `gates merge`'s per-step codes;
- the `gatedloop/<gate>` commit status contexts;
- the top-level keys of `.gates.yaml`;
- the top-level keys of `gates handoff --json`, `gates stats --json` and
  `gates approval check --json`;
- the ledger row fields, and the row version `v`;
- the YAML parser the shim reads every file with, and its version (`yaml_parser` in
  `tests/contract.json`): a change of either ships under `### Breaking`.

Three things outside that file are covered too: the `tasks.md` oracle tag syntax
(`[oracle: <gate>]`, `[oracle: <gate> characterization]`, `[oracle: none]`, from
0.11.1 a gate tag's trailing `rewrites: <path>[, <path>]...` clause, and from 0.14.0
`[oracle: <gate> preserve]`), the
`NO-TESTS` and `CHARACTERIZATION` markers, and the `x-gatedloop-*` keys in
`.openspec.yaml`.

### Ledger rows

Every ledger row carries `v`, its row version, starting at `1`. A row without `v` was
written before the field existed and reads as version 1. A plugin that finds a row
newer than it knows refuses with exit 1, naming the file and both versions, and never
skips the row or reads it as an older one. Adding a field keeps the version; renaming
or removing one, or changing what a value means, raises it.

## What it does not cover

- a prompt's wording, or what a prompt makes a model do;
- a human-readable line the shim prints (the bundled hooks read exit codes, and the
  few outputs they parse come from `internal` subcommands that ship with them);
- an `internal` subcommand: one the bundled hooks or skills call, listed with its
  reason in `tests/test_contract.py`;
- an `unstable` subcommand: one that works but that nothing bundled calls, so no
  release promises its flags, output or exit codes. They change without a
  deprecation. `CONTRACT_UNSTABLE` in `tests/test_contract.py` is the list of record:
  `gates marker check-remote` (no bundled caller; the CI workflows call `marker
  publish` only), `gates usage show` (no bundled caller; the hooks call `usage record`
  only), `gates approval policy` (no bundled caller) and `gates gate-marker clear` (no
  bundled caller; the hooks call `gate-marker check` only);
- any `--json` document other than `handoff`, `stats` and `approval check`.

These change without a deprecation.

## Deprecation policy

1. A covered surface is **deprecated with a warning** on use, naming its replacement.
2. It is kept for **at least one further release**.
3. It is removed under a `### Breaking` entry in `CHANGELOG.md`, with a **migration
   step** for each removal.

`scripts/release status` lists each public entry removed from `tests/contract.json`
since the latest tag, and a raised row version, as breaking. `cut` drafts the
`### Breaking` entries, and `publish` refuses while one still lacks its migration step.

While the version is 0.x, a removal may ship in a minor release. From 1.0, a removal
may ship only in a major release.

### Deprecated

These subcommands still work and stay in the contract until the release that removes
them. Each prints a warning on stderr on every use.

- `gates migrate-name`: removed in 1.0.0; nothing replaces it.
- `gates approval migrate`: removed in 1.0.0; nothing replaces it.
