## ADDED Requirements

### Requirement: Plan checks report what the approval attestation would refuse

`gates plan check <change>` SHALL report an `attest-absent` finding for each file that an approval writer legitimate under the declared `approval.plan` policy requires and the change directory lacks, naming the file (or the change directory for a missing plan artifact) and the writer that would refuse. `gates plan round` SHALL open no round while such a finding stands.

#### Scenario: A self-policy plan without a proposal

- **WHEN** `approval.plan` is `self` and the change has `design.md`, `tasks.md`, specs and `.openspec.yaml` but no `proposal.md`
- **THEN** `gates plan check <change>` exits 1 with an `attest-absent` finding whose path is `openspec/changes/<change>/proposal.md` and whose detail names `--merged`
- **AND** `gates plan round <change>` opens no round and counts none

#### Scenario: The merged writer refuses what the check flagged

- **WHEN** that plan is committed and merged through a plan PR as it stands
- **THEN** `gates approval attest <change> --merged <pr>` refuses, naming `proposal.md`, as it does today

#### Scenario: A review-policy plan without a proposal

- **WHEN** the policy is `review` and the change has `design.md`, specs and `.openspec.yaml` but no `proposal.md`
- **THEN** `gates plan check <change>` reports no `attest-absent` finding

#### Scenario: A plan with nothing to hash

- **WHEN** the policy is `review` and the change has `tasks.md` and `.openspec.yaml` and no plan artifact
- **THEN** `gates plan check <change>` exits 1 with one `attest-absent` finding whose path is the change directory and whose detail names `--pr`

#### Scenario: A plan without its `.openspec.yaml`

- **WHEN** the change has every plan artifact but no `.openspec.yaml`, under either policy
- **THEN** `gates plan check <change>` exits 1 with an `attest-absent` finding whose path is `openspec/changes/<change>/.openspec.yaml`

#### Scenario: Two files missing

- **WHEN** the policy is `self` and the change lacks both `.openspec.yaml` and `proposal.md`
- **THEN** `gates plan check <change> --json` lists the `.openspec.yaml` finding before the `proposal.md` one, after the plan's other static findings and before any `drift` finding that `--against` adds

#### Scenario: A complete plan

- **WHEN** the change has `proposal.md` and `.openspec.yaml`, under either policy
- **THEN** `gates plan check <change>` reports no `attest-absent` finding

#### Scenario: The JSON form

- **WHEN** `gates plan check <change> --json` runs on a self-policy plan without `proposal.md`
- **THEN** its `findings` hold `{kind: "attest-absent", task: null, path: "openspec/changes/<change>/proposal.md", detail}`

### Requirement: The approval writers and the plan check share one list of required files

Under `self`, whose writers are `gates approval attest --local` and `--merged`, the required files SHALL be `.openspec.yaml` and `proposal.md`. Under `review`, whose writer is `--pr`, they SHALL be `.openspec.yaml` and at least one plan artifact (`proposal.md`, `design.md` or a `specs/**/*.md` file). The check SHALL read these from one list, and `--merged` SHALL read its `proposal.md` requirement from the same list. `--local` and `--pr` SHALL refuse exactly what the list names for them, through their existing checks. No writer's refusal or message SHALL change.

#### Scenario: The local writer refuses what the check flagged

- **WHEN** the policy is `self` and the change has no plan artifact
- **THEN** `gates plan check <change>` reports `attest-absent` and `gates approval attest <change> --local` refuses as it does today

### Requirement: The dry-run checker records a missing approval file

`gates plan record <change> --checker dry-run` SHALL, before running the dry run, check the same requirement. When a required file is missing it SHALL record the checker's verdict as `findings`, keep a report naming each missing file, and exit 1. `gates tests handoff --dry-run` run on its own SHALL be unchanged.

#### Scenario: `.openspec.yaml` removed after the round opened

- **WHEN** a round is open and the change's `.openspec.yaml` is then removed
- **THEN** `gates plan record <change> --checker dry-run` exits 1, records `dry-run: findings`, and its report names `.openspec.yaml`
- **AND** its stdout holds an `attest-absent: <path>: <detail>` line carrying the same path and detail `gates plan check` reports for `.openspec.yaml`, then the `recorded dry-run: findings` line, and the dry run itself does not run

#### Scenario: A given report still wins

- **WHEN** a round is open, `.openspec.yaml` is removed, and `gates plan record <change> --checker dry-run --report <file>` runs
- **THEN** the stored report is that file's contents and the recorded verdict is still `findings`

#### Scenario: The existing refusals come first

- **WHEN** `--verdict` is passed with `--checker dry-run`, or no round is open, and a required file is also missing
- **THEN** `gates plan record` refuses with today's message and records nothing
