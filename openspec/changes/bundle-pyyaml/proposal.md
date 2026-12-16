# Proposal

## Why

`bin/gates` reads YAML three ways: PyYAML when it is importable, `_mini_yaml` (a stdlib parser for "the manifest subset") otherwise, and a scoped reader for schema dispatch. 0.15's Python 3.15 floor made interpreters without PyYAML the norm, so `_mini_yaml` became the parser most adopters run. Compared with PyYAML, it silently mis-parses:

- multi-line flow lists (#369);
- zero-indented sequences, so every surface is dropped;
- `|` and `>` block scalars;
- plain multi-line values;
- `#` with no space after it;
- quote escapes;
- anchors and aliases;
- `---`.

This repository's own `openspec/config.yaml` loses its `rules:` block under it. The same manifest therefore means different gates on different machines, and nothing reports the difference. A gate that the manifest declares but the reader drops is a gate that silently does not run.

This change ships one parser to everyone. A pinned, pure-Python copy of PyYAML is bundled inside the plugin and always used, so the manifest is read as written, with no install step. That passes the rejection test as "makes a stated guarantee enforceable": `.gates.yaml` is the contract, and today what a machine reads from it depends on what that machine has installed.

**Supersedes #376 (`mini-yaml-fail-loud`), fixes #369.** #376 would make `_mini_yaml` either equal PyYAML or refuse. That still leaves two parsers, and every adopter without PyYAML would get refusals for valid YAML.

Rejected alternatives:

- **Require PyYAML at runtime.** It breaks `zero-dep-shim`, Homebrew Pythons refuse `pip install` (PEP 668), and the plugin has no install step.
- **uv.** It adds a prerequisite and needs network on the first run inside a commit hook.
- **Port the shim to Node.** About 20k lines of shim plus 61k lines of tests.
- **Fail-loud `_mini_yaml` (#376).** It still leaves two parsers.

## What Changes

- **New `vendor/pyyaml/`.** It holds PyYAML 6.0.5's pure-Python `yaml` package, byte-identical to the release, without `cyaml.py` (the libyaml binding). With it come the upstream `LICENSE`, a `README.md` (version, source and update procedure) and `SHA256SUMS`.
- **One parser.** `bin/gates` loads the bundled package by a path relative to its own file, under a private module name. It never touches `sys.path` or `sys.modules["yaml"]`, so a user's `yaml` cannot shadow it and it cannot shadow theirs. The shim uses it for every YAML read, through the safe loader only, whether or not a system PyYAML exists.
- **Removed:**
  - `_mini_yaml` and its helpers;
  - every PyYAML-or-fallback branch;
  - the scoped dispatch reader (`read_dispatch_blocks` and `_dispatch_*`), since schema-declared-flow D4 existed only because `_mini_yaml` under-read schemas;
  - `gates schema inspect`'s PyYAML requirement.
- **`gates doctor`.** Its `pyyaml` warning row is replaced by an always-ok `yaml` row naming the bundled version.
- **BREAKING, for adopters without PyYAML (now most of them):** a manifest is read as PyYAML reads it. That can make a gate, surface or rule appear that was silently dropped before, or make a manifest that passed now fail `gates validate` with a parse error. For example:
  - a zero-indented `surfaces:` list now counts;
  - `on`/`yes`/`no`/`off` become booleans;
  - a tab in indentation now fails to parse;
  - `openspec/config.yaml`'s `rules:` drift check now runs.

  Adopters who already had PyYAML see no change. The release notes list each difference under `### Breaking`.
- **Convention `zero-dep-shim`** becomes "stdlib plus a pinned, bundled parser; never a runtime install".
- **New convention `vendored-verbatim`:** the files under `vendor/` match their pinned release and are never edited by hand.
- **`.gates.yaml`** gains a `vendor` surface. `scripts/test-parallel` treats `vendor/**` as reaching every test module.
- **Docs.** README, SETUP, AUTOMATION and CLAUDE.md drop the "PyYAML optional" wording and the `_mini_yaml` mentions.

## Capabilities

### New Capabilities

- `yaml-parser`: which YAML parser the shim uses, how it ships and loads, and how it stays pinned.

### Modified Capabilities

- `manifest-parsing`:
  - the fallback-agreement requirements are removed, since there is no fallback;
  - the gate-mapping requirement now reads "one parser";
  - the one-line parse-error requirement drops its two-path wording.
- `onboarding`: the doctor's optional-PyYAML requirement is replaced by one that names the bundled parser.
- `workflow-packs`: the dispatch scenario "needs no third-party dependency" is restated against the bundled parser. The scoped reader's "unrecognised shape fails loud" no longer applies.
- `plan-preflight`: "PyYAML and `_mini_yaml` SHALL read both forms alike" is restated for one parser. `on` is still refused.

## Impact

- **`bin/gates`:**
  - the YAML loading code, `_load`, `_yaml_parse_error`, the dispatch reader, `cmd_schema_inspect` and the doctor's YAML row;
  - `_approval_meta`, which renders a date or datetime value in ISO form;
  - comments at `PLAN_PREFLIGHT_MODES` and `_is_off`.
- **New:** `vendor/pyyaml/` (about 5,700 lines of upstream Python, plus LICENSE, README and SHA256SUMS).
- **Tests.** About 20 modules call `_mini_yaml` directly or hide `yaml` to force the fallback, and they are rewritten. New modules cover the mis-parse corpus, isolation from a foreign `yaml`, and the pin.
- **Gating:** `.gates.yaml`, `scripts/test-parallel` (`EVERYTHING`) and `docs/conventions.md`. `openspec/config.yaml`'s `rules:` block is regenerated and unchanged, since both rules are `Applies to: code`.
- **Unchanged:**
  - the public contract: no subcommand, flag, exit code, manifest key or JSON key changes, so `tests/contract.json` and `docs/stability.md` stay as they are;
  - `claude plugin validate .` and `scripts/release check`.
- **Docs:** README.md, SETUP.md, AUTOMATION.md, CLAUDE.md and `docs/status.md`.
- **Open plan PRs that touch the same ground:**
  - #377 (`python-floor-313`), the floor. The bundled copy must import on 3.13, and planning checked that it does on 3.13, 3.14 and 3.15.
  - #376, which this replaces and which should be closed.
  - #375 (`sync-attempt-charging`), different functions in `bin/gates`.

  design.md D9 has the ordering.
