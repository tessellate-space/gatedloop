# Design

## Context

See proposal.md for why. This change moves a value the archived `python-floor` design (`openspec/changes/archive/2026-12-10-python-floor/design.md`) built the machinery for; it builds no new machinery. Where the floor lives today, all at 3.15:

- `bin/gates`: `PYTHON_FLOOR = (3, 15)` (python-floor D1), the backstop helpers `_python_floor_message` / `_python_floor_problem` that read it, and `PYTHON_FLOOR_EXIT_CODE = 78`. The `sh` launcher at the top of the file holds its own literal, `floor=15`, used for the versioned search (`python3.$floor` up to the fixed `python3.20`), the `python3` version probe (`sys.version_info < (3, $floor)`), `uv python find --system ">=3.$floor"` and the message (D2, D3). The comment under the launcher names "the `15`".
- `scripts/test-parallel`: its own `PYTHON_FLOOR = (3, 15)`, pinned to the shim's by `tests/test_test_parallel_floor.py` (D11).
- `.gates.yaml`: every gate body runs `python3.15` (D11); `tests/test_stability_doc.py` requires the gates to name `python3.<floor minor>` and no bare `python3`.
- `.github/workflows/gatedloop.yml`: `python: ['3.15']`, the OpenSpec 1.16.0 `include` leg on `'3.15'`, `PRIMARY` comparing `matrix.python == '3.15'`, and the `record` job's `setup-python` at `'3.15'`. `.github/workflows/openspec-latest.yml` at `'3.15'`. `tests/test_stability_doc.py` requires the matrix's lowest value to equal the floor and every literal `python-version` to equal the floor (python-floor D7).
- `docs/stability.md`: the `- **Python:** 3.15 or later` line (read by the test and by `scripts/release`) and D9's policy paragraph ("the newest stable release when it was set", rises only in a minor release, announced the release before).
- `README.md`, `SETUP.md`: `Python 3.15+` (tested), and SETUP's launcher list and install line.
- Developer docs: `docs/status.md`, `RELEASING.md`, `CLAUDE.md`, `evals/README.md`, `.claude/commands/release-docs.md`.
- `scripts/release`: `python_floor_breaking` lists a raise under `breaking`; a lowered floor returns `([], None)` today, so it ships silently.
- Tests that pin 3.15: `tests/test_doctor_python.py`, `tests/test_hooks_python_floor.py`, `tests/test_launcher.py`, `tests/test_python_floor.py`, `tests/test_stability_doc.py`, `tests/test_test_parallel_floor.py`. The other 328 modules pass on 3.13 without PyYAML with only the constants lowered (measured on 0.15.0).

How the tests reach a below-the-floor interpreter: `tests/_python_floor_fixture.py`'s `old_interpreter(floor)` probes `/usr/bin/python3` and `python3.9` to `python3.14` on `PATH`, and returns the first whose version is below the `floor` it is given (or `None`, and the test skips with `NO_OLD_INTERPRETER`); `floor_interpreter_dir(parent, floor)` builds a directory exposing the running interpreter as `python3.<floor minor>`. The launcher tests use fake `#!/bin/sh` interpreters that print a version and record their argv. All three take the floor as an argument, so they keep working at 3.13: a below-floor interpreter is now anything up to 3.12 (macOS's `/usr/bin/python3` is 3.9.6, Ubuntu 24.04's is 3.12), and a fake reporting `3.12.x` stands in where one reported `3.14.x`.

## Goals / Non-Goals

**Goals:**
- One floor, 3.13, everywhere the archived design states it, with the existing consistency tests still holding them together.
- A lowered floor is a documented, non-breaking kind of release, and `scripts/release` says so instead of saying nothing.

**Non-Goals:**
- Any syntax or stdlib change in the shim. It already parses on 3.9 (python-floor non-goals); `from __future__ import annotations` stays (python-floor D8).
- `_mini_yaml`, and any PyYAML row in `gates doctor`: the in-flight `mini-yaml-fail-loud` (#369) owns them.
- The hooks and their helpers: they call the shim by path and keep the 3.9 baseline (python-floor D4), which 3.13 does not touch.
- The loop prompts and `commands/gates-init.md`: they take the version only from the shim's message (python-floor D6, D12), so they need no edit.
- `tests/contract.json`: exit `78` keeps its meaning.
- `tests/_python_floor_fixture.py`: it is floor-parameterised and its candidate list (`python3.9` to `python3.14`) still covers every minor below 3.13.

## Decisions

### D1. The floor is 3.13

`PYTHON_FLOOR = (3, 13)`, the launcher's `floor=13`, and `scripts/test-parallel`'s copy. 3.13 is the maintainer's decision: the newest minor that distribution packages, Homebrew and CI images widely carry, and supported upstream until 2029-10.

Alternative considered: 3.14. It is newer than most distribution defaults and would bring back the fresh-install-without-PyYAML problem this change exists to fix, on fewer hosts but the same kind.

### D2. The launcher's versioned search: floor first, upper end stays `python3.20`

The search keeps its shape: `python3.$floor` up to `python3.20`, the first `command -v` finds. With the floor at 13, a host with both `python3.13` and `python3.15` runs the shim under 3.13, the version ci proves as the floor (python-floor D2's "the floor is tried first"). The upper end stays the fixed `20` so no interpreter found by name today stops being found. The `shim-interpreter` requirement said "to five minors above it" (which was 20 at a floor of 15); the delta states `python3.20` instead.

Alternatives considered: computing the upper end as the floor plus five (`python3.18`), which keeps the spec's old wording but stops finding a `python3.19` or `python3.20` installed under its versioned name; and searching newest first, which python-floor D2 already rejected.

### D3. ci: `['3.13', '3.15']`; the primary leg, the 1.16.0 leg, `record` and the weekly job on the floor

The matrix's `python` list is the floor and the newest stable (python-floor D7), now two values, so each OS runs two legs. `PRIMARY` becomes `matrix.python == '3.13'`, the OpenSpec 1.16.0 `include` leg runs `'3.13'`, and `record`'s and `openspec-latest.yml`'s `setup-python` use `'3.13'`. `tests/test_stability_doc.py` already demands that every literal `python-version` equal the floor, so these follow from the existing contract rather than a new choice.

D7 amends how each leg runs the suite: a leg off the floor cannot run `gates run ci` as is, because the gate bodies name `python3.13`.

Alternative considered: the primary leg on the newest stable (3.15). The statuses it publishes would then never come from the floor, the interpreter adopters are most likely to have, and the test would need loosening.

### D4. A lowered floor is not breaking

`docs/stability.md`'s policy paragraph is rewritten: the floor is one exact minor, the newest minor that is widely installed and supported upstream when it was set (replacing "the newest stable release"); a raise keeps its rule (a minor release, announced the release before, `### Breaking` with a migration step); a lowered floor widens what is supported, is not breaking, may ship in any release without earlier notice, and is named in that release's `CHANGELOG.md` section. The sentence about 0.15.0's unannounced raise stays as history, followed by one saying the next release lowered the floor to 3.13 under this rule.

Alternative considered: treating any move of the floor like a raise (minor release only, announced the release before). An adopter loses nothing when the floor drops, so a notice protects nobody and would only delay the fix for #369's hosts.

### D5. `scripts/release status` reports a lowered floor as a note

`python_floor_breaking(root, tag)` returns, when the tag's floor is higher than `HEAD`'s, `([], "Python floor lowered from X.Y to A.B (not breaking: support widens)")`. The note rides the existing `python_floor_note` key and is printed in text, in parentheses, exactly as the skipped-comparison notes are (and, like them, not in a `status` that is not due). It is never in `breaking`, so `cut` drafts no `### Breaking` entry and `publish` has no `TODO` to refuse over. The changelog still names the change: `cut` lists each archived change with its proposal's `## Why`, and this change's says the floor went to 3.13.

Alternatives considered: a new `status --json` key (`python_floor_change`) or a `cut`-drafted `### Changed` entry. Each adds surface to a developer script for one sentence the archived change's line already carries; the note is the place `status` already uses for "not breaking, but you should know".

### D6. The rewritten tests and the ones left alone

The six tests named in tasks.md are the only existing tests the change rewrites: each pins 3.15 by literal (`(3, 15)`, `"3.15"`, `python3.15`, a `3.14.9` too-old version, `old_interpreter((3, 15))`), or, for `tests/test_stability_doc.py`, ties docs and workflows to the constant so that it goes red until they move together. A below-the-floor case uses a version below 3.13 (for example `3.12.9`), and tests that need a real older interpreter keep calling `old_interpreter(gates.PYTHON_FLOOR)` rather than a literal. `tests/test_release_python_floor.py` is not rewritten: its lowered-floor case asserts only that `breaking` is empty, which still holds; task 1.2's new assertions go in a new test module.

### D7. Every ci leg installs the floor and runs the suite under its own Python

Added after implementation, from PR #394's ci: D3's 3.15 legs install only 3.15, and `./bin/gates run ci` runs `.gates.yaml`'s `ci` body, which names `python3.13` (python-floor D11, required by `tests/test_stability_doc.py`), so the leg exits 127 (`python3.13: not found`) before any test runs. The 3.15 legs exist to prove the suite on 3.15, so the fix must keep the suite on the leg's own interpreter, not merely make `python3.13` resolvable.

The `ci` job's `setup-python` installs two versions, the floor first and the leg's own last (`python-version: |` with the lines `3.13` and `${{ matrix.python }}`; setup-python puts every listed version on `PATH` under its versioned name and makes the last one `python3`). A leg on the floor (`matrix.python == '3.13'`: both floor legs and the OpenSpec 1.16.0 leg) runs `./bin/gates run ci` as before, and `PRIMARY`, which is one of them, still publishes the `gatedloop/*` statuses. A leg off the floor (`matrix.python != '3.13'`) runs `.gates.yaml`'s top-level `ci` body directly with the interpreter swapped: `python${{ matrix.python }} scripts/test-parallel && python${{ matrix.python }} scripts/release check && claude plugin validate .`. A test pins that step to the gate body with only the interpreter replaced, so the two cannot drift. The floor is installed on every leg so that anything on the leg that goes through the launcher (which tries `python3.13` first) finds it, the same as an adopter's host with both.

Alternatives considered: installing both versions and running `./bin/gates run ci` on every leg. The suite would then run under 3.13 on the 3.15 legs, which proves nothing about 3.15: a green leg that never ran the interpreter it is named for. Gate bodies naming a bare `python3`, which the existing test forbids (python-floor D11) because a host's `python3` may be below the floor. Dropping the 3.15 legs, which gives up proving the newest stable (python-floor D7).

## Risks / Trade-offs

- [Code written for 3.15 since 0.15.0 uses a 3.14+ feature] → Nothing does (every file compiles on 3.14, and the suite passes on 3.13 with only the constants lowered); the 3.13 ci legs catch any future use, which is what the floor leg is for.
- [A host with both 3.13 and 3.15 runs the slower-to-get-PyYAML interpreter] → The launcher picks the floor first by design (D2); `GATEDLOOP_PYTHON` chooses any other, and `gates doctor` names the one in use.
- [The 3.15 legs do not run `gates run ci`] → They run the same body (D7, held to it by a test); what they skip is the shim's gate bookkeeping, which the floor legs exercise and the primary leg publishes.
- [Twice the ci legs] → Two more legs per pull request; the matrix already runs in parallel with `fail-fast: false`.
- [The implementer needs `python3.13` on `PATH`] → From task 1.1 this repository's gates run `python3.13`; tasks.md says so up front.

## Migration Plan

Adopters: nothing to do. Every interpreter that ran 0.15.0 still runs. Hosts with 3.13 or 3.14 and no 3.15 now run gatedloop without an install. Rollback is installing 0.15.0, which needs 3.15 again.
