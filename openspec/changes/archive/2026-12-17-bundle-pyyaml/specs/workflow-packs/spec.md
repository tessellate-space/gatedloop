# Spec Delta

## MODIFIED Requirements

### Requirement: The apply flow dispatches on the change's schema
`/gatedloop:tdd-apply` SHALL read the selected schema from the change's `.openspec.yaml` and route to the flow that schema declares, rather than assuming feature work. The route SHALL be decided from the schema's structure and its declared flow, never from the schema's name, so that a project's fork of a pack keeps the pack's flow.

#### Scenario: A feature change runs the feature loop
- **WHEN** a change whose schema declares an implementation phase that tracks a file, and declares no flow, is applied
- **THEN** the standard per-task TDD loop runs: red, green, `gates run ci`, convention review, atomic commit

#### Scenario: A bugfix change runs the bugfix loop
- **WHEN** a change whose schema declares the regression-first flow is applied
- **THEN** the regression-first flow runs, in which the recorded repro is the first thing executed

#### Scenario: A project's fork of the bugfix pack keeps its flow
- **WHEN** a change uses a project-local schema with a different name that declares the regression-first flow
- **THEN** it is routed to the regression-first flow exactly as the shipped `bugfix` pack is

#### Scenario: A schema named bugfix that declares no flow
- **WHEN** a change uses a schema named `bugfix` that does not declare the regression-first flow
- **THEN** it is routed by its structure alone, because the name carries no meaning to dispatch

#### Scenario: An unknown flow is declared
- **WHEN** a schema declares a flow value gatedloop does not know
- **THEN** dispatch fails loud naming the value and the known flows, and does not fall back to the default loop

#### Scenario: A change whose schema has no implementation phase
- **WHEN** a change using a schema with no `apply` block is passed to the apply flow
- **THEN** the flow refuses cleanly, explains that this workflow ends at its final artifact, and does not improvise a task list

#### Scenario: An implementation phase that tracks nothing
- **WHEN** a change uses a schema whose `apply` block declares no `tracks`
- **THEN** the flow refuses it exactly as it refuses a schema with no `apply` block, because there is nothing to tick off

#### Scenario: The refusal does not depend on interpreting an instruction response
- **WHEN** the flow determines whether a change has an implementation phase
- **THEN** it decides from the resolved schema's own structure, so a plausible-looking but empty instruction response cannot be mistaken for permission to proceed

#### Scenario: The dispatch decision needs no third-party dependency
- **WHEN** the route is decided on a machine with no YAML library installed
- **THEN** it is decided correctly from the schema's `apply` and flow declarations as the bundled parser reads them, whatever YAML style the schema uses for them

#### Scenario: A schema that is not valid YAML
- **WHEN** the selected schema's `schema.yaml` cannot be parsed
- **THEN** dispatch fails loud naming the file and the position, and does not fall back to the default loop

#### Scenario: A schema that repeats a dispatch key
- **WHEN** the selected schema's `schema.yaml` declares `apply:` twice
- **THEN** dispatch fails loud with one line naming the repeated key and its position, and does not route on either block
