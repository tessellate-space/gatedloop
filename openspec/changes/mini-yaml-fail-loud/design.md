# Design

## Context

`_parse_yaml_text` (`bin/gates`) reads YAML with PyYAML when it is importable and with `_mini_yaml` otherwise. `_load` routes every YAML file the shim reads from disk through it: the manifest (`load_manifest`, `_errors` via `cmd_validate`, the adoption and agent-env readers), `openspec/config.yaml` (`_conventions_generation_inputs` and `cmd_conventions_sync`, around lines 3489 and 3535), and each change's `.openspec.yaml` (approval, stage and epic readers). `_openspec_yaml_at_ref` and the batch reader parse `git show` output through `_parse_yaml_text` directly and already treat any exception as "no data".

`_mini_yaml` builds `rows` of `(indent, stripped text)` after `_strip_comment`, drops blank lines, then recurses with `parse_map`/`parse_list`. Three properties make it disagree silently:

1. **It forgets what it did not read.** `parse(rows[0][0])` returns when the top-level loop meets a row at an unexpected indent, and the remaining rows are discarded. That is why `context: |` in this repository's own `openspec/config.yaml` returns `{'schema': 'spec-driven', 'context': '|'}` and drops `rules:` (checked on `origin/main` with Python 3.15 and no PyYAML), and why a zero-indented sequence gives `surfaces: None`.
2. **It reads one line at a time.** A value is `_scalar(rest of line)`, so a multi-line flow list or a block scalar becomes the text of its first line.
3. **Its scalar rules are looser than YAML's.** `_strip_comment` cuts at any unquoted `#`; quotes are stripped without processing escapes; `int(v)` accepts `0012` (PyYAML: octal, 10) and does not accept `0x1F`; `on`/`yes` stay strings.

`_yaml_parse_error` already turns an exception carrying `problem_mark` (0-based `line`, `column`) and `problem` into the one-line `gatedloop: <file> could not be parsed at line N, column C: <reason>` message (`loop-hardening` D6), and `_load` sends every parser exception through it, so a refusal from `_mini_yaml` that carries those two attributes reaches the adopter as one line with no traceback, with no change to `_load`.

PyYAML 6.0.3 values quoted below were taken from a throwaway virtualenv during planning; nothing in the repository depends on it.

## Goals / Non-Goals

**Goals:** the equal-or-refuse invariant for every input; exact support for the constructs that are common in manifests or written by OpenSpec itself; a refusal that names the line, the construct and both remedies; a differential test that runs on every machine; the doctor row says what the fallback does.

**Non-goals:** a full YAML parser; changing which parser is used when PyYAML is importable; the Python floor (a separate change lowers it to 3.13, so nothing here may use syntax or stdlib API newer than 3.13); `gates schema dispatch`'s scoped reader (`_dispatch_scalar`), which is its own parser with its own tests; `gates schema inspect`, which already requires PyYAML.

## Decisions

### D1. One invariant: equal to PyYAML, or refuse

For any text, `_mini_yaml(text)` returns a value equal to `yaml.safe_load(text) or {}`, or raises. A construct is supported only when its semantics fit in a few lines and the differential corpus pins them; every other construct refuses. When in doubt, refuse: a refusal costs the adopter one rewritten line or one `pip install`, a silent difference costs a gate.

*Rejected:* warn-and-continue (the issue's second suggestion for `validate`). On a PyYAML-less host the warning would sit beside a wrong value that every later command acts on, which is the failure this change exists to remove.

### D2. The refusal

A new `class MiniYamlUnsupported(ManifestParseError)` carries `problem_mark` (an object with 0-based `line` and `column`, column `0` when the construct has no better column) and `problem`, so `_yaml_parse_error` formats it unchanged. `problem` reads:

`<construct> is outside the built-in YAML parser's subset (PyYAML is not installed): install PyYAML (python3 -m pip install --user pyyaml, or pipx/uv under PEP 668) or rewrite line <N>`

where `<construct>` is a short noun phrase per refused construct, fixed in the code: `an anchor`, `an alias`, `a tag`, `a merge key`, `a multi-line plain scalar`, `a multi-line quoted scalar`, `an unterminated quoted scalar`, `a block scalar with keep chomping or an indentation indicator`, `a folded block scalar with more-indented lines`, `a directive`, `a second document`, `a document end marker`, `a complex key`, `a nested flow collection`, `a mapping inside a flow list`, `an empty flow entry`, `a mapping value inside a value`, `a bare or nested sequence entry`, `a timestamp`, `an invalid date`, `a tab in indentation`, `a reserved indicator`, `text after a closed scalar or collection`, `an unterminated flow collection`, `unexpected indentation`. The message names the line twice on purpose: `_yaml_parse_error` names it as a position, and the remedy names it as the thing to rewrite.

`_mini_yaml` keeps raising `ValueError` subclasses only, so every caller that treats a parse failure as "cannot decide" (`_openspec_yaml_at_ref`, the batch reader, `_read_approved_by`) is unchanged. `_scalar` and `_flow_mapping` called without a line (as `tests/test_gate_preconditions.py` does) raise the same class with line `0`.

### D3. A line model that remembers raw text

`rows` becomes `(lineno, indent, text, raw)` with 1-based `lineno`, and the raw lines stay available. A block-scalar header consumes raw lines until the first non-blank line indented at or below its key, so blank lines and `#` inside it stay text; `i` then moves past every row inside the consumed range. After the top-level `parse` returns, any row left (`i < n`) refuses with `unexpected indentation` at that row's line. Inside `parse_map` and the list-item mapping loop, a row indented deeper than the mapping's own keys that no value consumed refuses the same way; a key under a list item must sit at exactly the item's key column (`dash indent + 2 + spaces after the dash`), and any other indent refuses (PyYAML rejects it). A tab anywhere in a line's leading whitespace refuses.

### D4. What is read exactly (the supported additions)

- **`---`.** Allowed once, as the first non-blank, non-comment row, alone (a trailing comment allowed); skipped. A later `---`, any `...` row, and any row starting with `%` refuse.
- **Zero-indented sequences.** When a key's value is empty and the next row is at the key's own column and starts with `- `, the value is the sequence at that column. The key's column is its real column, also for the first key of a list item.
- **Multi-line flow collections.** When a value starts with `[` or `{` and its brackets (counted outside quotes) do not balance on the line, the following rows' comment-stripped texts are appended, each joined with one space, until they balance; end of input first refuses `an unterminated flow collection`. The joined text is then parsed as a one-line flow collection.
- **Flow lists.** Split on commas outside quotes (`_split_quote_aware`, made escape-aware per below). One trailing empty entry is dropped; any other empty entry refuses. An item holding a bare `[` or `{` refuses (nested); an item holding a bare `: ` or ending in a bare `:` refuses (PyYAML reads it as a mapping). Each item is resolved as a scalar (D5). Text after the closing bracket other than whitespace and a comment refuses.
- **Flow mappings.** As today (single level, scalar values), with the entry separator being the first bare `:` followed by whitespace or the end of the entry, or the first `:` directly after a quoted key; an entry with no such separator refuses as `a mapping value inside a value` (PyYAML reads `{run:x}` as `{'run:x': None}`, which no manifest means).
- **Quotes.** Quote scanning in `_strip_comment`, `_has_bare_char`, `_split_quote_aware` and `_partition_quote_aware` treats `\"` inside double quotes and `''` inside single quotes as content, not a closing quote. A single-quoted scalar's `''` reads `'`. A double-quoted scalar's escapes follow the YAML 1.1 table: `\0 \a \b \t \<TAB> \n \v \f \r \e \<space> \" \\ \/ \N \_ \L \P`, plus `\x` (2 hex), `\u` (4), `\U` (8); any other escape refuses (`a reserved indicator`), as PyYAML rejects it. A quote not closed on its line refuses (`a multi-line quoted scalar` when a later row exists, else `an unterminated quoted scalar`); text after the closing quote other than whitespace and a comment refuses.
- **Comments.** `#` starts a comment only at the start of the text or when the character before it is a space or a tab, outside quotes.
- **Block scalars.** Headers `|`, `|-`, `>`, `>-`, optionally followed by whitespace and a comment. The block's indentation is the first non-blank content line's indent, which must exceed the key's column. Literal: each content line minus that indentation, joined with `\n`; blank lines inside are empty lines (a whitespace-only line longer than the indentation keeps its excess). Folded: runs of non-blank lines are joined with one space, and each blank line between runs contributes one `\n` (a single line break between two runs becomes one `\n` per blank line, with no space), leading blank lines each contribute `\n`; a content line indented beyond the block's indentation, or a whitespace-only line longer than it, refuses. PyYAML: `>` over `a`, two blank lines, `b` is `"a\n\nb\n"`; `>` over two blank lines then `x` is `"\n\nx\n"`; `|` with a whitespace-only line of 5 spaces at indentation 2 keeps `"   "`. Chomping: clip ends a non-empty result with exactly one `\n`, strip with none; an empty block is `""`. `+` and an explicit indentation digit refuse. Planning checked the four forms against PyYAML: `|` over `make test`/`make lint` is `"make test\nmake lint\n"`; `|` with a blank and a `# not comment` line keeps both; `>` over `make`,`test`,blank,`again` is `"make test\nagain\n"`; `>` with a leading blank line is `"\nx y\n"`.

*Rejected:* refusing block scalars. OpenSpec writes `context: |` into `openspec/config.yaml` itself, so refusing them would turn every PyYAML-less OpenSpec project with a context into a refusal from `gates validate` and `gates conventions sync`. Supporting `+` and indentation indicators was rejected as rare and fiddly.

### D5. Scalar resolution is PyYAML's YAML 1.1 table

A plain (unquoted) scalar resolves, in this order, by full-match regexes equal to the implicit resolvers PyYAML 6 registers for the safe loader:

- null: `~|null|Null|NULL|` (empty);
- bool: `yes|Yes|YES|no|No|NO|true|True|TRUE|false|False|FALSE|on|On|ON|off|Off|OFF`;
- int: `[-+]?0b[0-1_]+` (binary), `[-+]?0[0-7_]+` (octal), `[-+]?(?:0|[1-9][0-9_]*)` (decimal), `[-+]?0x[0-9a-fA-F_]+` (hex), `[-+]?[1-9][0-9_]*(?::[0-5]?[0-9])+` (sexagesimal), `_` removed before conversion;
- float: `[-+]?(?:[0-9][0-9_]*)\.[0-9_]*(?:[eE][-+][0-9]+)?`, `\.[0-9][0-9_]*(?:[eE][-+][0-9]+)?`, `[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+\.[0-9_]*`, `[-+]?\.(?:inf|Inf|INF)`, `\.(?:nan|NaN|NAN)`;
- date: `[0-9]{4}-[0-9]{2}-[0-9]{2}` gives a `datetime.date` (an invalid one refuses `an invalid date`); the longer timestamp form `[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}(?:[Tt]|[ \t]+)…` refuses `a timestamp`;
- a value that is `=`, or `<<` as a key or value, refuses (`a merge key`; PyYAML has no safe constructor for `=`);
- anything else is the string. The existing `_DECIMAL_RE` rule is subsumed by the float table.

The same function resolves unquoted keys (PyYAML resolves keys too). A plain scalar starting with `&`, `*`, `!`, `@`, `` ` ``, `%`, `,`, `]`, `}`, `- `, `? `, `|` or `>` (outside a block-scalar header) refuses with the matching construct; a block value holding a bare `: ` after its key's separator refuses (`a mapping value inside a value`); a bare `-` row and a `- -` row refuse (`a bare or nested sequence entry`).

This changes one documented behaviour: the fallback now reads `on`/`off`/`yes`/`no` as booleans, as PyYAML does. `loop.plan-preflight` and `loop.plan-returns` already refuse `on` under both readings (`tests/test_plan_returns_key.py` asserts it), and `_is_off` accepts `False` and `"off"`, so both still hold; the comments at the `PLAN_PREFLIGHT_MODES` and `_is_off` definitions that describe the old fallback reading are updated to say both parsers now agree. `.openspec.yaml`'s `created: YYYY-MM-DD` now reads as a date on both paths; no shim code reads `created`.

*Rejected:* keeping the loose rules and refusing only the scalars that differ. That needs the same regexes to know which scalars differ, so it costs as much and supports less.

### D6. The differential test runs everywhere

`tests/test_mini_yaml_differential.py` holds a corpus of `(name, text, expected)` entries, where `expected` is the value PyYAML 6.0.3 returns, or the marker `REFUSES` for a construct the fallback refuses (whether PyYAML reads it or rejects it). It asserts, per entry: when `expected` is a value, `_mini_yaml(text) == expected` (NaN compared with `math.isnan`); when `REFUSES`, `_mini_yaml` raises `MiniYamlUnsupported`. When PyYAML is importable it also asserts, per entry, that `_mini_yaml(text)` raises `ManifestParseError` or equals `yaml.safe_load(text) or {}`, and that every non-`REFUSES` entry's recorded value equals PyYAML's (so a stale pin is caught on any machine that has it). A second test reads this repository's `.gates.yaml`, `openspec/config.yaml` and `templates/gates.yaml.template` through the fallback and asserts none refuses, and that `openspec/config.yaml`'s `rules` is a mapping with a `tasks` key.

The corpus covers every construct named in the spec delta, both sides: each supported construct with at least one entry, each refused construct with at least one entry, and the cases the orchestrator found identical (inline flow maps, quoted value with trailing comment, colon inside a value, unquoted URL, ints/bools/`~`, `[]`, indented block lists of maps).

*Rejected:* running the differential only where PyYAML is importable. Neither this repository's CI (`.github/workflows/gatedloop.yml` installs no PyYAML) nor the maintainer's Python 3.15 has it, so that test would never run. *Rejected:* installing PyYAML in a CI leg. `tests/` is stdlib-only by design, and the pinned values check the same invariant on every leg.

### D7. Doctor

The `pyyaml` row already warns (advisory, exit 0) when PyYAML is absent, with `PYYAML_ABSENT_HINT`. A second constant, `PYYAML_FALLBACK_NOTE`, is appended to the row's detail only: `Without it, .gates.yaml and openspec/config.yaml are read by a built-in parser that refuses, naming the line, any YAML construct outside its subset (anchors, multi-line plain or quoted scalars, and others; SETUP.md lists them).` `gates schema inspect`'s message keeps using `PYYAML_ABSENT_HINT` alone. The existing assertions in `tests/test_doctor.py` (`gates schema inspect`, `gates schema dispatch`, `--user`, `PEP 668`) keep holding.

*Rejected for now:* the issue's other suggestion, a `gates validate` warning on a PyYAML host when the manifest uses syntax the fallback would refuse. It would protect a mixed team before the PyYAML-less member hits the refusal, and it is cheap (run `_mini_yaml` beside PyYAML and compare). It is left out to keep this change to the defect; it is a candidate for `docs/candidates.md`.

### D8. Documentation

`SETUP.md`'s prerequisites bullet and `README.md`'s requirements bullet say the built-in parser refuses constructs outside its subset, with the remedy. `SETUP.md` gains a short subsection under the prerequisites, "Reading YAML without PyYAML", listing what the fallback reads and what it refuses (the lists in the spec delta), linked from the bullet. `AUTOMATION.md` is unchanged: no hook, marker or denial changes.

## Risks / Trade-offs

- **A manifest that passed now fails** on a PyYAML-less host. That is the intended effect; the message names the line and the remedy. The release notes call it out.
- **Dates.** `created:` becomes a `datetime.date` on the fallback path, as on the PyYAML path. A PyYAML-less code path that serialised the whole `.openspec.yaml` to JSON would now fail; none does today (no shim code reads `created`), and the PyYAML path already behaves this way.
- **The rewrite of a core reader.** Every manifest read goes through it. The corpus plus the full existing suite (which already runs on the fallback on the maintainer's machine and in CI) is the guard.
