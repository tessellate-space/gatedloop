# yaml-parser Specification

## Purpose
Defines the one YAML parser the `gates` shim reads every YAML file with: a pinned, pure-Python PyYAML bundled inside the plugin, so a manifest means the same thing on every machine with nothing to install.

## Requirements

### Requirement: One bundled parser reads every YAML file

The shim SHALL read every YAML file and YAML text with the PyYAML copy bundled inside the plugin, through a subclass of its safe loader, on every supported Python. It SHALL use that copy even when a different PyYAML is installed, and SHALL keep no other YAML reader. A parse SHALL equal what PyYAML's `safe_load` of the pinned version returns, with an empty document read as an empty mapping, except that a key repeated in one mapping is refused (manifest-parsing).

#### Scenario: A multi-line flow list

- **WHEN** a surface declares `match: ["a/**", "b/**",` and continues `"c/**"]` on the next line
- **THEN** the surface's `match` is the list `a/**`, `b/**`, `c/**`, and `gates surfaces --changed a/x` reports that surface as hot

#### Scenario: A zero-indented sequence

- **WHEN** `.gates.yaml` writes `surfaces:` followed by `- name: ...` items at column 0
- **THEN** every surface is read, and none is dropped

#### Scenario: Block scalars

- **WHEN** `openspec/config.yaml` holds `context: |` followed by an indented block, and then a `rules:` mapping
- **THEN** `context` is the block's text and `rules` is read as a mapping, so the conventions drift check sees it

#### Scenario: Plain multi-line values, comments, escapes, anchors and the document marker

- **WHEN** a manifest holds a plain value continued on an indented line, `b#c` (a `#` with no space before it), a double-quoted value with `\t`, a single-quoted value with `''`, an anchor `&A` and its alias `*A`, and a leading `---`
- **THEN** each value equals PyYAML's reading: `one two`, `b#c`, a tab, a single quote, the anchored value at both keys, and the document read normally

#### Scenario: Values YAML 1.1 retypes

- **WHEN** a file holds `a: 1:30`, `b: 12:30:00`, `on: x` and `1.1: y`
- **THEN** the parse is `a` = 90, `b` = 45000, the key `True` holding `x` and the key `1.1` (a number) holding `y`, as the pinned PyYAML reads them

#### Scenario: A system PyYAML is installed

- **WHEN** the shim runs where an importable `yaml` package of another version, or a package named `yaml` that is not PyYAML, is on `sys.path` (including through `PYTHONPATH`) or already imported
- **THEN** the shim parses with the bundled copy, and the user's `yaml` module is neither replaced nor imported by the shim

### Requirement: The bundled copy is isolated from the user's Python environment

The bundled package SHALL load from a path relative to the shim's own file, under a module name private to the shim. Loading it SHALL NOT change `sys.path` and SHALL NOT bind `yaml` in `sys.modules`. The libyaml C binding SHALL NOT be bundled, so the copy never imports a compiled module.

#### Scenario: Loading leaves `yaml` unbound

- **WHEN** a fresh interpreter loads the shim and parses a manifest
- **THEN** `yaml` is not a key of `sys.modules` and `sys.path` is unchanged

#### Scenario: The plugin is copied elsewhere

- **WHEN** the plugin directory is copied to another path, as the plugin cache does on install, and the shim runs from there
- **THEN** it loads the bundled copy from the new location

### Requirement: The bundled copy is pinned and licensed

The plugin SHALL ship the bundled package with its upstream licence, a statement of its exact version and source, a checksum for each bundled file, and the procedure for updating it. The bundled files SHALL equal the pinned release's files byte for byte.

#### Scenario: Pin, licence and checksums are present

- **WHEN** the test suite runs
- **THEN** the bundled package reports the pinned version, the licence file is present and is the upstream MIT text, and every bundled file's SHA-256 matches its recorded checksum, with no file present that the checksum list does not name

#### Scenario: A hand edit to a bundled file

- **WHEN** a bundled file is changed without updating its checksum through the update procedure
- **THEN** `ci` fails, naming the file
