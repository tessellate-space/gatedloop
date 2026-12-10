# Proposal

Refs #326.

## Why

The `gates` shim declares Python 3.9+, a version that reached end of life in October 2025. Holding the shim to it keeps ci on a pinned runner image (`ubuntu-24.04`, because newer Ubuntu images ship no 3.9 build) and keeps every line of the shim parseable by an interpreter nobody supports. The maintainer decided on 2026-12-07 to raise the minimum to the newest stable CPython minor, 3.15 (python.org's newest release is 3.15.2, 2026-10-25), and to make getting that interpreter easy. A common default `python3` falls below it: macOS's `/usr/bin/python3` is 3.9.6.

## What Changes

- **BREAKING**: the minimum Python becomes **3.15**, one exact minor stated in `docs/stability.md`, `README.md` and `SETUP.md`, held in one shim constant, and checked by a test. Nothing tracks "latest" dynamically.
- `bin/gates` starts with a POSIX `sh` launcher, written so the file is still a valid Python module. The launcher finds an interpreter at or above the floor before any Python runs: `GATEDLOOP_PYTHON` when set, then a versioned `python3.15` (or a newer minor) on `PATH`, then `python3` when it is new enough, then one `uv` manages. It runs the shim under the interpreter it found. When it finds none, it prints what it needs, what it looked at and how to get one, and exits with a new reserved code, `78`. A Python-side check backs it up for a direct `python3 bin/gates` run.
- The bundled hooks call the shim by path, so they run under the same interpreter. Their small helper scripts keep a 3.9 syntax baseline, so a hook can still recognise a guarded command on a machine with no suitable interpreter. That guarded command then reaches the shim and is denied with the launcher's message. The SessionStart brief reports a missing interpreter.
- `gates doctor` gains a `python` row: the version, the path and how the launcher found it.
- `/gatedloop:gates-init` offers, at its doctor step, to run the install command the launcher's message names, and runs it only after the adopter confirms.
- The loop prompts (`/gatedloop:tdd-apply` and the implementer) treat a `gates` exit of `78` as a halt: they report the message's `install one:` line verbatim, and never retry the call, count it as a red gate or edit code in response. The maintainer decided this on 2026-12-08, and narrowed it the same day to those two prompts. The merge runner's and the test author's exit-78 handling is deferred to a later change: a merge that hits exit 78 already fails loud.
- ci runs the floor and the newest stable Python on Ubuntu and macOS. Today both are 3.15, so each OS runs one Python. The `ubuntu-24.04` pin goes, and the push-to-main `record` job sets up the floor too.
- `docs/stability.md` records the floor and how it rises in future: only in a minor release, announced in the release before it. `scripts/release status` reports a raised floor as breaking, so `cut` drafts a `### Breaking` entry and `publish` refuses until its migration step is written.
- `docs/status.md` says a 1.0 follows 0.15.0, replacing the line saying it waits until a second person has run one loop. The maintainer retired that condition on 2026-11-11.

## Capabilities

### New Capabilities
- `shim-interpreter`: how the shim finds the Python it runs under, how it fails when there is none, and what the bundled hooks rely on.

### Modified Capabilities
- `public-contract`: the supported environment names one exact Python minor, and a test holds the shim, the page and the ci matrix to it. ci's matrix runs the floor and the newest stable. A new requirement says how the floor rises, and the shared exit codes gain `78`.
- `onboarding`: the doctor reports the interpreter, and onboarding offers to install one.
- `plugin-release`: a raised Python floor since the tag is reported as breaking.

## Impact

- `bin/gates`: the launcher, the floor constants, the Python-side check and the doctor row.
- `hooks/session-brief.sh`: the brief's floor line. The other hooks are unchanged: they already call the shim by path.
- `commands/gates-init.md`: the step 0 install offer.
- `skills/tdd-apply/SKILL.md`, `agents/tdd-implementer.md`: the exit-78 halt rule. `agents/merge-runner.md` and `agents/test-author.md` are unchanged.
- `.github/workflows/gatedloop.yml`, `.github/workflows/openspec-latest.yml`: the matrix and the record job.
- `scripts/release`: the floor raise counts as breaking.
- `tests/contract.json` (adds exit code `78`), `docs/stability.md`, `README.md`, `SETUP.md`, `docs/status.md`.
- Adopters whose default `python3` is older than 3.15 must install one. The launcher's message names the command, and `/gatedloop:gates-init` offers to run it.
