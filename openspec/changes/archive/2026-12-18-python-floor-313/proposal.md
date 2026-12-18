# Proposal

## Why

0.15.0 (`python-floor`) set the shim's floor to Python 3.15, the newest stable minor. In practice 3.15 is too new: most hosts get it as a fresh install with no PyYAML, which made the `_mini_yaml` fallback the default path for nearly every adopter and surfaced #369. The maintainer decided after 0.15.0 shipped to lower the floor to 3.13, the newest minor that is widely installed (distribution packages, Homebrew, CI images) and still supported upstream. Measured on 0.15.0 with the floor lowered to 3.13 and the suite run on Python 3.13 without PyYAML: 328 of 334 test modules pass, and the 6 that fail are the ones that pin the literal 3.15.

## What Changes

- The floor becomes **3.13**: `PYTHON_FLOOR`, the launcher's `floor` literal (its versioned search now starts at `python3.13` and still ends at `python3.20`), the backstop's message, `scripts/test-parallel`'s copy, and the floor-pinning tests.
- `docs/stability.md`, `README.md` and `SETUP.md` state `3.13 or later`; `docs/status.md`, `RELEASING.md`, `CLAUDE.md` and this repository's developer commands name `python3.13`.
- ci runs the floor and the newest stable, so the matrix becomes `['3.13', '3.15']` on both operating systems (four legs, plus the OpenSpec 1.16.0 leg). The primary leg, the OpenSpec 1.16.0 leg, the push-to-main `record` job and the weekly OpenSpec-latest job run on the floor, 3.13.
- This repository's `.gates.yaml` runs its gate bodies with `python3.13`.
- Each ci leg runs the suite under its own Python: every leg installs the floor and its own version, the floor legs run `gates run ci`, and the 3.15 legs run `.gates.yaml`'s `ci` body directly with `python3.15`, since the gate bodies name `python3.13` (amended after the first implementation's 3.15 leg died on a missing `python3.13`).
- `docs/stability.md`'s floor policy says how a floor is chosen (the newest widely installed, supported minor, not the newest stable) and how a **lowered** floor is treated: it widens what is supported, is not breaking, may ship in any release without notice beforehand, and is named in that release's changelog. Raising keeps its existing rule.
- `scripts/release status` reports a lowered floor as a note, `Python floor lowered from <old> to <new> (not breaking: support widens)`, so a release that lowers it says so; it is never listed under `breaking`, so `cut` drafts no `### Breaking` entry and `publish` does not refuse over it.
- Not breaking for adopters: every interpreter that ran 0.15.0 still runs this release.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities
- `shim-interpreter`: the scenarios that name the floor name 3.13; the versioned search runs from the floor's name to `python3.20`, a fixed upper end rather than five minors above the floor.
- `public-contract`: the floor policy covers how a floor is chosen and how a lowered floor ships.
- `plugin-release`: a lowered floor since the tag is reported as a note, not as breaking.

## Impact

- `bin/gates` (launcher `floor` literal, `PYTHON_FLOOR`, the comment above them), `scripts/test-parallel`, `scripts/release`.
- `.github/workflows/gatedloop.yml`, `.github/workflows/openspec-latest.yml`, `.gates.yaml`.
- `docs/stability.md`, `README.md`, `SETUP.md`, `docs/status.md`, `RELEASING.md`, `CLAUDE.md`, `evals/README.md`, `.claude/commands/release-docs.md`.
- Tests that pin the floor: `tests/test_doctor_python.py`, `tests/test_hooks_python_floor.py`, `tests/test_launcher.py`, `tests/test_python_floor.py`, `tests/test_stability_doc.py`, `tests/test_test_parallel_floor.py`.
- Untouched: `_mini_yaml` and `gates doctor`'s PyYAML reporting (the in-flight `mini-yaml-fail-loud`, #369), the hooks and their 3.9 helper baseline, the loop prompts, `tests/contract.json` (exit `78` keeps its meaning).
