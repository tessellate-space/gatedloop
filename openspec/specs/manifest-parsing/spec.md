# manifest-parsing Specification

## Purpose
Defines the correctness contract for how the `gates` shim reads a project
manifest: the stdlib YAML fallback must agree with PyYAML on every value the
manifest can hold, and the starter template the plugin ships must validate
unmodified.

## Requirements

### Requirement: Stdlib fallback preserves prose scalars containing colons

The manifest reader SHALL parse a block-list item that is a quoted scalar as a
string, even when that string contains a colon, and SHALL NOT reinterpret it as a
key/value mapping. Every machine reads the manifest with the same bundled parser, so
a manifest that works for one author reads the same for every adopter.

Inline prose rules are a documented alternative to rule-ids; prose routinely
contains colons.

#### Scenario: Block-list prose rule with a colon parses to a string

- **WHEN** a surface declares `rules:` as a block list whose item is the quoted
  scalar `"Prefer composition: avoid deep inheritance"` and the manifest is read
- **THEN** the surface's `rules` is a list of strings whose single element is the
  exact string `Prefer composition: avoid deep inheritance`
- **AND** no element is a mapping

#### Scenario: Inline flow prose rule with a colon parses to a string

- **WHEN** a surface declares `rules: ["Prefer composition: avoid deep inheritance"]`
  as an inline flow list and the manifest is read
- **THEN** the surface's `rules` is a list of strings whose single element is the
  exact string `Prefer composition: avoid deep inheritance`

#### Scenario: Fallback and PyYAML agree

- **WHEN** the same manifest containing prose rules with colons is parsed by the
  shim once where a system PyYAML is importable and once where none is
- **THEN** the two parse results are equal, because both use the bundled parser

#### Scenario: A genuine block-list mapping still parses as a mapping

- **WHEN** a block-list item is an unquoted `key: value` entry (for example a
  `surfaces` entry such as `- name: all`)
- **THEN** the item parses to a mapping, preserving existing manifest behavior

### Requirement: The shipped starter template validates unmodified

The starter manifest template the plugin ships SHALL pass `gates validate` when
copied to a repository without edits. Any rule-id the template references SHALL be
resolvable in the rules-doc the template points at, or the template SHALL ship no
rule-id example at all. This upholds the stated goal of `/gatedloop:gates-init`
that `gates validate` passes after initialization.

#### Scenario: Fresh template validates

- **WHEN** the shipped starter template is dropped into a repository as the
  manifest and `gates validate` is run against it
- **THEN** validation exits 0 with no unresolved rule-id error

#### Scenario: No dangling rule-id reference

- **WHEN** the starter template references a rule-id in a surface's `rules`
- **THEN** that rule-id is defined in the rules-doc the template's `conventions`
  block points at

### Requirement: The gate mapping form parses identically on both YAML paths

The manifest reader SHALL parse the gate/live-check mapping form, both
block form and inline flow form (`{run: "...", requires: "..."}`, including quoted
values holding commas or colons), to a mapping with the same string values. A flow
mapping MUST never parse as a literal string.

#### Scenario: Block mapping form agrees

- **WHEN** a manifest declares a gate in block form (`run:` and `requires:` as nested keys)
- **THEN** the gate is a mapping with those string values

#### Scenario: Inline flow mapping form agrees

- **WHEN** a manifest declares `integration: {run: "just it", requires: "just stack-check"}` (including quoted values containing commas or colons)
- **THEN** the gate is the same mapping with the same string values as the block form

#### Scenario: A flow mapping never degrades to a string

- **WHEN** a manifest declares a `{...}` value that is not valid YAML
- **THEN** the load fails loudly naming the file and position; the text is never returned as a command string

### Requirement: An unparseable manifest fails loud in one line

When `.gates.yaml` cannot be parsed, every subcommand SHALL exit 1 with one message naming the file and the line and column of the error, and SHALL print no traceback. When the file holds a line starting with `<<<<<<<`, `=======` or `>>>>>>>`, the message SHALL say it holds merge-conflict markers. When the error is one an unquoted value causes (an alias, anchor or tag character, `: ` inside a value, a character that cannot start a token, an unknown escape in double quotes, or a quoted word followed by more text), the line SHALL end with a hint to put the value in single quotes that names SETUP.md's "Quoting values in YAML"; when the error is a tab, it SHALL end with a hint to indent with spaces.

#### Scenario: A manifest with conflict markers

- **WHEN** `.gates.yaml` holds an unresolved merge conflict and any `gates` subcommand runs
- **THEN** it exits 1 with one `gatedloop:` line naming `.gates.yaml`, the position, and the conflict markers, and no traceback

#### Scenario: Both parse paths agree

- **WHEN** the same unparseable manifest is read where a system PyYAML is importable and where none is
- **THEN** both runs exit 1 with the same message

#### Scenario: A tab in indentation

- **WHEN** `.gates.yaml` indents a key with a tab and any `gates` subcommand runs
- **THEN** it exits 1 with one `gatedloop:` line naming `.gates.yaml` and the line and column, and no traceback

#### Scenario: An unquoted glob that YAML reads as an alias

- **WHEN** a surface declares `match: **/*.py` and `gates validate` runs
- **THEN** it exits 1 with one `gatedloop:` line naming `.gates.yaml`, the line and column, and a hint to put the value in single quotes, and no traceback

#### Scenario: A command holding `: `

- **WHEN** a gate declares `ci: npm test && echo "status: ok"` and any `gates` subcommand runs
- **THEN** it exits 1 with one line naming the position and ending with the quoting hint

#### Scenario: An error the hint does not cover

- **WHEN** `.gates.yaml` holds an unterminated flow list
- **THEN** the one line names the position and carries no quoting hint

### Requirement: A key repeated in one mapping fails loud

The shim SHALL refuse a YAML file in which one mapping holds the same key twice, with one line naming the file, the line and column of the second occurrence and the key, and no traceback. A merge key (`<<`) and an explicit key beside it that overrides a merged one SHALL NOT count as a repeat. This SHALL hold for every YAML file the shim reads.

#### Scenario: A repeated top-level block

- **WHEN** `.gates.yaml` declares `gates:` twice and `gates validate` runs
- **THEN** it exits 1 with one line naming `.gates.yaml`, the second `gates:`'s position and `found duplicate key 'gates'`, and does not read either block as the manifest's gates

#### Scenario: A merge key with an override

- **WHEN** a mapping holds `<<: *base` and an explicit `ci:` that `base` also defines
- **THEN** the file is read, and `ci` holds the explicit value

### Requirement: A value YAML reads as something other than text is refused where text is expected

`gates validate`, and every subcommand that loads the manifest, SHALL refuse a manifest in which a mapping key, a surface's `name`, a surface's `match` value or entry, or a surface's `rules` entry is not a string. Each error SHALL name where the value is, what YAML read it as, and that quoting it fixes it, and no traceback SHALL be printed. A gate or live-check command that is not a string SHALL be refused with the same quoting advice.

#### Scenario: Colon-separated digits as a glob

- **WHEN** a surface declares `match: 1:30` and `gates validate` runs
- **THEN** it exits 1 naming `surfaces[0].match`, the value `90` and that YAML read it as a number, and saying to quote it

#### Scenario: The same manifest reaches another subcommand

- **WHEN** that manifest is read by `gates surfaces --changed x`
- **THEN** it exits 1 with the same error and no traceback, and matches no file

#### Scenario: `on` as a key

- **WHEN** `.gates.yaml` holds a top-level key `on:`
- **THEN** `gates validate` exits 1 naming the key `True` and that YAML read it as a boolean

#### Scenario: A quoted value

- **WHEN** a surface declares `match: '1:30'`
- **THEN** the manifest validates, and the glob is the text `1:30`
