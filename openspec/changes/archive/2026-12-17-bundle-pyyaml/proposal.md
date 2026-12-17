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

- **New `vendor/pyyaml/`.** It holds PyYAML 6.0.4's pure-Python `yaml` package, byte-identical to the release, without `cyaml.py` (the libyaml binding). With it come the upstream `LICENSE`, a `README.md` (version, source and update procedure) and `SHA256SUMS`. 6.0.4 rather than 6.0.5 is a reviewer decision (design D1).
- **One parser.** `bin/gates` loads the bundled package by a path relative to its own file, under a private module name. It never touches `sys.path` or `sys.modules["yaml"]`, so a user's `yaml` cannot shadow it and it cannot shadow theirs. The shim uses it for every YAML read, through a subclass of its safe loader only, whether or not a system PyYAML exists.
- **A repeated key is refused.** The safe-loader subclass raises on a key repeated in one mapping, where stock PyYAML silently keeps the last one. A merge key (`<<`) is read as YAML defines it. The scoped dispatch reader refused both; this keeps the duplicate refusal for every YAML file and drops the `<<` one (design D11).
- **Quoting help.** A parse error that an unquoted value causes (an alias, anchor or tag character, `: ` inside a value, a reserved first character, a bad escape in double quotes) ends with a "quote the value" hint, and a tab error says to indent with spaces. `gates validate` and every command that loads the manifest refuse a mapping key, surface name, glob or rule that YAML read as something other than text, naming where it is and what it became (design D12).
- **Removed:**
  - `_mini_yaml` and its helpers;
  - every PyYAML-or-fallback branch;
  - the scoped dispatch reader (`read_dispatch_blocks` and `_dispatch_*`), since schema-declared-flow D4 existed only because `_mini_yaml` under-read schemas;
  - `gates schema inspect`'s PyYAML requirement.
- **`gates doctor`.** Its `pyyaml` warning row is replaced by an always-ok `yaml` row naming the bundled version.
- **The contract records the parser.** `tests/contract.json` gains `yaml_parser` (`PyYAML 6.0.4 (bundled)`), and `scripts/release status` reports a parser that differs from the tag's as breaking, so `cut` drafts a `### Breaking` entry and `publish` refuses until its migration step is written (design D13).
- **BREAKING, for adopters without PyYAML (now most of them):** a manifest is read as PyYAML reads it. A gate, surface or rule that was silently dropped can appear, a manifest that passed can now fail `gates validate` with a parse error, and some values silently change type. Design D5 has the full table. In short:
  - **now read:** a zero-indented `surfaces:` list, multi-line flow lists, `|`/`>` blocks (so `openspec/config.yaml`'s `rules:` drift check now runs);
  - **now refused with a parse error:** a tab in indentation; an unquoted glob that starts with `*` or `!` (`match: **/*.py`, `[*.md, docs/**]`, `!vendor/**`); a command holding `: ` (`ci: npm test && echo "status: ok"`), starting with `[`, `&`, `@`, `%` or a backtick, or starting with a quoted word and going on (`ci: "make" test`); a double-quoted value with an escape YAML does not define (`"grep '\d+'"`); a repeated key;
  - **now a different value:** `on`/`off`/`yes`/`no` become booleans (as a key, too: `on:` is the key `True`); `1:30` becomes 90 and `12:30:00` 45000 (base 60); `010` becomes 8; a key `1.1` becomes a float. Where gatedloop expects text, `gates validate` now names each of these.

  An adopter who upgrades mid-lane gets a manifest that every command refuses until it is fixed: the lane halts at its next gate with the one line naming the position. The migration step is "quote the value; run `gates validate`". Adopters who already had PyYAML see only the repeated-key refusal. The release notes list each difference under `### Breaking`, which D13 forces.
- **Convention `zero-dep-shim`** becomes "stdlib plus a pinned, bundled parser; never a runtime install".
- **New convention `vendored-verbatim`:** the files under `vendor/` match their pinned release and are never edited by hand.
- **`.gates.yaml`** gains a `vendor` surface. `scripts/test-parallel` treats `vendor/**` as reaching every test module.
- **Docs.** README, SETUP, AUTOMATION and CLAUDE.md drop the "PyYAML optional" wording and the `_mini_yaml` mentions. SETUP gains "How the shim reads YAML" (the D5 table) and "Quoting values in YAML". Any `Applies to: tests` convention that names `_mini_yaml` or `HAVE_PYYAML` is updated.

## Capabilities

### New Capabilities

- `yaml-parser`: which YAML parser the shim uses, how it ships and loads, and how it stays pinned.

### Modified Capabilities

- `manifest-parsing`:
  - the fallback-agreement requirements are removed, since there is no fallback;
  - the gate-mapping requirement now reads "one parser";
  - the one-line parse-error requirement drops its two-path wording and gains the quoting hint;
  - new: a repeated key fails loud, and a key, name, glob or rule read as a non-string fails validation.
- `onboarding`: the doctor's optional-PyYAML requirement is replaced by one that names the bundled parser.
- `workflow-packs`: the dispatch scenario "needs no third-party dependency" is restated against the bundled parser. The scoped reader's "unrecognised shape fails loud" no longer applies; a repeated key in a schema still fails loud.
- `plan-preflight`: "PyYAML and `_mini_yaml` SHALL read both forms alike" is restated for one parser. `on` is still refused.
- `public-contract`: the snapshot names the bundled YAML parser and its version.
- `plugin-release`: a changed YAML parser since the tag is reported as breaking.

## Impact

- **`bin/gates`:**
  - the YAML loading code, `_load`, `_yaml_parse_error`, the dispatch reader, `cmd_schema_inspect` and the doctor's YAML row;
  - `load_manifest` and `_errors`, which gain the non-string check, and `_validate_gate_spec`, whose non-string message gains the quoting hint;
  - `_approval_meta`, which renders a date or datetime value in ISO form;
  - comments at `PLAN_PREFLIGHT_MODES` and `_is_off`.
- **New:** `vendor/pyyaml/` (about 5,700 lines of upstream Python, plus LICENSE, README and SHA256SUMS).
- **Tests.** About 20 modules call `_mini_yaml` directly or hide `yaml` to force the fallback, and they are rewritten. New modules cover the mis-parse corpus, isolation from a foreign `yaml`, the pin, quoting, and the release's parser entry.
- **Gating:** `.gates.yaml`, `scripts/test-parallel` (`EVERYTHING`) and `docs/conventions.md`. `openspec/config.yaml`'s `rules:` block is regenerated and unchanged, since both rules are `Applies to: code` and the tests rules are review-only.
- **The contract:** `tests/contract.json` gains one top-level key, `yaml_parser`; `docs/stability.md` says the parser and its version are covered; `scripts/release`'s `contract_breaking` compares it. No subcommand, flag, exit code, manifest key or JSON key changes.
- **Unchanged:** `claude plugin validate .` and `scripts/release check`.
- **Docs:** README.md, SETUP.md, AUTOMATION.md, CLAUDE.md, `docs/stability.md`, `docs/conventions.md` and `docs/status.md`.
- **Ordering against open plan PRs** (design D9):
  - **#377 (`python-floor-313`) must land in the same release as this change, and after it.** On its own, #377 makes #369 worse: the launcher tries `python3.13` first, and that interpreter usually lacks PyYAML, so more machines would fall to `_mini_yaml`. After this change, no interpreter needs PyYAML, and the bundled copy imports and parses on 3.13, 3.14 and 3.15 (checked).
  - **#376 stays closed.** This change replaces it.
  - #375 (`sync-attempt-charging`) is merged, and touched different functions in `bin/gates`.
