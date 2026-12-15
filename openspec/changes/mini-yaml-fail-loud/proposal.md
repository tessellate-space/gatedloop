# Proposal

Fixes #369, and the class of defect it belongs to.

## Why

When PyYAML is not importable, `bin/gates` reads every YAML file it parses (`.gates.yaml`, `openspec/config.yaml`, each change's `.openspec.yaml`) with its built-in fallback, `_mini_yaml`. That fallback returns a different value than PyYAML for common constructs, with no error, and `gates validate` passes on the wrong value. Issue #369 is one case: a flow list that spans two lines turns a surface's `match` into a string no path matches, so the surface is never hot and its rules, gates and live-checks silently drop out. A differential run against PyYAML 6.0.3 over 18 common manifest constructs found 10 silent differences: multi-line flow lists, zero-indented block sequences (every surface dropped), block scalars `|` and `>` (the command becomes the literal `|`), plain scalars continued on the next line, `#` with no space before it, quote escapes, anchors and aliases, and a leading `---`. A check on this repository found an eleventh: `openspec/config.yaml` opens with `context: |`, so the fallback reads `context` as `"|"` and drops everything after it, the generated `rules:` block included.

The 0.15 Python floor makes this the default path on many hosts, because a freshly installed interpreter has no PyYAML. A manifest that meant one thing under 0.14 now means another, with no warning. That breaks `fail-loud-gates` at its root: a gate's selection is decided by a parse nobody can see.

## What Changes

- **The fallback never disagrees with PyYAML.** For every input, `_mini_yaml` either returns exactly the value `yaml.safe_load` returns, or raises `ManifestParseError`. There is no third outcome.
- **Constructs it now reads exactly** (cheap to get right, and common): a leading `---`; zero-indented block sequences; flow lists and flow mappings that span several lines (joined until the bracket balances); trailing commas and quoted commas in flow lists; `''` in single-quoted and backslash escapes in double-quoted scalars; `#` as a comment only after whitespace or at the start of a line; block scalars `|`, `|-`, `>` and `>-` (OpenSpec's own `config.yaml` writes `context: |`); and YAML 1.1 scalar resolution as PyYAML does it (`yes`/`no`/`on`/`off` and their case variants, `Null`, `~`, octal, hex, binary and sexagesimal ints, underscores in numbers, `.inf`/`.nan`, `YYYY-MM-DD` dates), for values and unquoted keys alike.
- **Constructs it refuses**, each with a one-line `ManifestParseError` naming the file, the line, the construct and the two remedies (install PyYAML, or rewrite the line): anchors, aliases, tags and merge keys; plain or quoted scalars that continue on a later line; block scalars with `+` chomping or an indentation indicator, and folded scalars with more-indented lines; directives, a second document, `...`; complex keys (`? `); nested flow collections; a mapping or `: ` inside a flow-list item; a value holding `: ` after its key; full timestamps; tabs in indentation; a line whose indentation places it nowhere; and an unterminated quote. Anything the parser does not consume refuses rather than being dropped.
- **BREAKING (for the better)**: on a host without PyYAML, a manifest using a refused construct now fails `gates validate` and every manifest-reading subcommand with exit 1, where before it passed with a wrong value. The message says how to fix it.
- **A differential test**: a fixed corpus of constructs, each pinned to the value PyYAML 6.0.3 returns (or to "refuses"), asserted on every run, and compared live against `yaml.safe_load` wherever PyYAML is importable. The invariant it checks is the requirement: per construct, the fallback equals PyYAML or raises.
- **`gates doctor`'s `pyyaml` row** keeps its advisory warning when PyYAML is absent, and now also says the manifest and `openspec/config.yaml` are then read by the built-in parser, which refuses any line outside its subset.
- README and SETUP say the same.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `manifest-parsing`: a new requirement that the stdlib fallback agrees with PyYAML or refuses, naming the line and construct; its scenarios cover each supported and each refused construct, and the differential test.
- `onboarding`: the doctor's PyYAML requirement now says the absence warning names the fallback's refusals.

## Impact

- `bin/gates`: `_mini_yaml`, `_scalar`, `_strip_comment`, the quote-aware helpers, `_flow_mapping`, `_yaml_parse_error`, and `PYYAML_ABSENT_HINT`. The Python floor is untouched (another change in flight lowers it).
- `tests/`: a new `tests/test_mini_yaml_differential.py`, and new cases in `tests/test_doctor.py`.
- `README.md`, `SETUP.md`.
- No new dependency: the shim stays stdlib-only (`zero-dep-shim`), and the test stays stdlib-only, using PyYAML only when it happens to be importable.
- Adopters without PyYAML whose manifests use a refused construct see a new, explicit failure. Adopters with PyYAML see no change.
