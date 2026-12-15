## ADDED Requirements

### Requirement: The stdlib fallback agrees with PyYAML or refuses

When PyYAML is not importable, the shim reads YAML with its stdlib fallback. For any
input text, the fallback SHALL either return a value equal to the one PyYAML's
`safe_load` returns for that text, or refuse with a parse error. It SHALL NOT return a
different value, and SHALL NOT drop a line it did not read. This holds for every YAML
file the shim reads through the fallback: the manifest, `openspec/config.yaml`, and a
change's `.openspec.yaml`.

#### Scenario: Nothing is silently dropped

- **WHEN** a line follows a complete value at an indentation that places it in no
  structure, and the text is read through the fallback
- **THEN** the fallback refuses naming that line, and never returns a value without it

#### Scenario: OpenSpec's own config reads whole

- **WHEN** an `openspec/config.yaml` holds `schema: spec-driven`, then `context: |`
  over indented lines including a blank line, then a `rules:` mapping, and is read
  through the fallback
- **THEN** `context` is the indented text with its blank line, and `rules` is the
  mapping, exactly as PyYAML reads them

### Requirement: The fallback reads document structure exactly

The fallback SHALL read a leading `---` document marker (alone on the first line that
is not blank or a comment) as no content, and SHALL read a block sequence written at
the same indentation as the mapping key that owns it as that key's value, at any depth.

#### Scenario: A leading document marker is not a key

- **WHEN** the manifest's first line is `---` and the next is `gatesVersion: 1`
- **THEN** the fallback reads `{gatesVersion: 1}` and no `---` key

#### Scenario: A zero-indented sequence keeps every surface

- **WHEN** the manifest holds `surfaces:` followed by `- name: a` and `  match: "a/**"`
  at the key's own indentation, and is read through the fallback
- **THEN** `surfaces` is a list holding one mapping `{name: a, match: "a/**"}`

### Requirement: The fallback reads flow collections exactly

The fallback SHALL read a flow list or flow mapping whose closing bracket is on a later
line as the text up to the line where the brackets balance. In a flow list it SHALL
drop one trailing comma and SHALL NOT split on a comma inside quotes.

#### Scenario: A multi-line flow list is read whole

- **WHEN** a surface declares `match: ["a/**", "b/**",` followed by a line
  `        "c/**"]`, and the manifest is read through the fallback
- **THEN** the surface's `match` is the list `["a/**", "b/**", "c/**"]`
- **AND** the surface has no other key

#### Scenario: Commas read as PyYAML reads them

- **WHEN** the fallback reads `a: [x, y,]` and `b: ["x, y", z]`
- **THEN** `a` is `["x", "y"]` and `b` is `["x, y", "z"]`

### Requirement: The fallback reads quotes and comments exactly

The fallback SHALL read `''` inside a single-quoted scalar as one `'`, SHALL process
the backslash escapes YAML defines inside a double-quoted scalar, and SHALL treat `#`
as the start of a comment only at the start of a line or after whitespace.

#### Scenario: A `#` with no space before it is text

- **WHEN** a gate is declared `ci: make test#fast`
- **THEN** the fallback reads `"make test#fast"`, and `ci: make test #fast` reads
  `"make test"`

#### Scenario: Quote escapes are processed

- **WHEN** a gate is declared `ci: 'echo ''hi'''`, or `ci: "echo \"hi\""`
- **THEN** the fallback reads `echo 'hi'`, or `echo "hi"`

### Requirement: The fallback reads literal and folded block scalars exactly

The fallback SHALL read the block scalars `|`, `|-`, `>` and `>-`, with an optional
comment after the indicator, keeping blank lines and `#` characters in their content
as text.

#### Scenario: Block scalars are read as PyYAML reads them

- **WHEN** a gate is declared `ci: |` followed by the lines `  make test` and
  `  make lint`, and the manifest is read through the fallback
- **THEN** `ci` is the string `"make test\nmake lint\n"`
- **AND** `ci: |-` over the line `  make test` reads `"make test"`, `ci: >` over
  `  make`, `  test`, a blank line and `  again` reads `"make test\nagain\n"`, and
  `ci: >-` over `  a` and `  b` reads `"a b"`

### Requirement: The fallback resolves plain scalars as PyYAML does

The fallback SHALL resolve an unquoted value or key by PyYAML's YAML 1.1 rules: null,
the boolean words in their three cases, integers in decimal, octal, hex, binary and
sexagesimal form with `_` ignored, floats including `.inf` and `.nan`, a `YYYY-MM-DD`
date as a date, and any other text as a string.

#### Scenario: Scalars resolve as PyYAML resolves them

- **WHEN** the fallback reads the flow list
  `[yes, No, ON, off, y, ~, Null, 012, 0x1F, 0b101, 1_000, 1:30, 09, 0o12, 1.5, 1e3, 1.0e+3, 6., .inf, 0.7.0]`
- **THEN** it reads `[True, False, True, False, "y", None, None, 10, 31, 5, 1000, 90, "09", "0o12", 1.5, "1e3", 1000.0, 6.0, inf, "0.7.0"]`
- **AND** `created: 2026-12-07` reads the date 2026-12-07, as PyYAML reads it

### Requirement: The fallback refuses YAML features outside its subset

The fallback SHALL refuse, and SHALL NOT read as a string: anchors, aliases, tags and
merge keys; directives, a second document and `...`; complex keys; block scalars with
keep chomping or an indentation indicator, and folded ones with more-indented lines;
timestamps other than a valid `YYYY-MM-DD` date; and values starting with a reserved
indicator.

#### Scenario: An anchor refuses

- **WHEN** the fallback reads `a: &c x` followed by `b: *c`
- **THEN** it refuses naming line 1 and the anchor, and returns no value

### Requirement: The fallback refuses layouts it cannot read exactly

The fallback SHALL refuse, and SHALL NOT read as a string or drop: plain or quoted
scalars continued on a later line; unterminated quotes; nested flow collections; a
mapping inside a flow list; an empty flow entry; a `: ` inside a value; a bare or
nested `-` entry; tabs in indentation; and trailing text after a closed scalar or
collection.

#### Scenario: An unsupported construct refuses, naming the line and the construct

- **WHEN** the manifest read through the fallback holds an anchor and alias
  (`a: &c x` then `b: *c`), a plain scalar continued on the next line, a quoted scalar
  closed on a later line, `|+`, a nested flow list, a flow-list item `x: y`, a value
  `b: c` after a key, a full timestamp, a tab in indentation, a misaligned key under a
  list item, a second `---`, or a `...` line
- **THEN** every subcommand that reads the manifest exits 1 with one `gatedloop:` line
  naming the file, the line number, and the construct
- **AND** the line tells the adopter to install PyYAML or rewrite that line
- **AND** no traceback is printed

### Requirement: A differential test holds the invariant on every run

The test suite SHALL check a fixed corpus covering every construct these requirements
name as read or refused against the value PyYAML 6.0.3 returns for it, recorded in the
test, on every run, and SHALL compare against PyYAML live wherever it is importable.

#### Scenario: The corpus runs without PyYAML

- **WHEN** the test suite runs with PyYAML not importable
- **THEN** each corpus entry's fallback result equals its recorded PyYAML value, or
  the fallback raises the parse error for an entry recorded as refused

#### Scenario: The corpus runs against PyYAML where it exists

- **WHEN** the test suite runs with PyYAML importable
- **THEN** for each corpus entry, the fallback equals PyYAML's result for the same
  text or raises the parse error, and each recorded value equals PyYAML's
