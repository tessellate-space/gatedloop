# Spec Delta

## ADDED Requirements

### Requirement: The doctor preflight names the bundled YAML parser

`gates doctor` SHALL report, as an ok row, the YAML parser the shim uses: the bundled PyYAML and its pinned version. It SHALL NOT report a system PyYAML or ask for one to be installed, because nothing in gatedloop needs one. When the bundled parser is missing from the plugin, the row SHALL warn, name the path it looked in and say to reinstall the plugin.

#### Scenario: The bundled parser is present

- **WHEN** `gates doctor` runs from an installed plugin
- **THEN** it reports an ok `yaml` row naming the bundled PyYAML version, whether or not a system PyYAML is importable

#### Scenario: The bundled parser is missing

- **WHEN** `gates doctor` runs from a plugin copy whose bundled parser directory is absent
- **THEN** the `yaml` row warns, naming the missing path and saying to reinstall the plugin, and the doctor still exits 0

#### Scenario: The prerequisite is documented

- **WHEN** an adopter reads the setup prerequisites
- **THEN** they list Python and no YAML library, and say the plugin bundles its YAML parser

## REMOVED Requirements

### Requirement: The doctor preflight reports the optional YAML dependency
**Reason**: PyYAML is no longer optional or external: the plugin bundles it and always uses it, so whether a system PyYAML is importable decides nothing.
**Migration**: None for adopters. `gates doctor`'s `pyyaml` row is replaced by the `yaml` row (doctor output is not part of the public contract). A system PyYAML installed only for gatedloop can be removed.
