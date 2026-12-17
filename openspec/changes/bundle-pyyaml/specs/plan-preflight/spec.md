# Spec Delta

## MODIFIED Requirements

### Requirement: The plan preflight is opt-in

`loop.plan-preflight` SHALL accept `run` or `skip`, or a mapping with `mode` (`run` or `skip`), `rounds`, `full-at` (`tasks`, `files`, `surfaces`), `classifier`, `classifier-timeout`, `classifier-input-limit` and `dimensions`, and SHALL default to `skip`. The shim's one YAML parser reads both forms. `gates validate` SHALL refuse any other mode, an unknown key, a non-positive or boolean integer, and `run` together with `loop.test-author: inline`, naming both keys.

#### Scenario: A boolean-looking value

- **WHEN** `.gates.yaml` declares `loop.plan-preflight: on`
- **THEN** `gates validate` exits 1 naming the key and the accepted values `run` and `skip`

#### Scenario: The mapping form

- **WHEN** `.gates.yaml` declares `loop.plan-preflight` as `{mode: run, full-at: {tasks: 5}}`
- **THEN** `gates plan tier` uses 5 as the task threshold and the defaults for the rest

#### Scenario: Preflight with an inline author

- **WHEN** the manifest declares `loop.plan-preflight: run` and `loop.test-author: inline`
- **THEN** `gates validate` exits 1 naming both keys
