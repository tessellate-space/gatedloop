# Spec Delta

## MODIFIED Requirements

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

When `.gates.yaml` cannot be parsed, every subcommand SHALL exit 1 with one message naming the file and the line and column of the error, and SHALL print no traceback. When the file holds a line starting with `<<<<<<<`, `=======` or `>>>>>>>`, the message SHALL say it holds merge-conflict markers.

#### Scenario: A manifest with conflict markers

- **WHEN** `.gates.yaml` holds an unresolved merge conflict and any `gates` subcommand runs
- **THEN** it exits 1 with one `gatedloop:` line naming `.gates.yaml`, the position, and the conflict markers, and no traceback

#### Scenario: Both parse paths agree

- **WHEN** the same unparseable manifest is read where a system PyYAML is importable and where none is
- **THEN** both runs exit 1 with the same message

#### Scenario: A tab in indentation

- **WHEN** `.gates.yaml` indents a key with a tab and any `gates` subcommand runs
- **THEN** it exits 1 with one `gatedloop:` line naming `.gates.yaml` and the line and column, and no traceback
