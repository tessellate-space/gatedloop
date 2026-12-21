## MODIFIED Requirements

### Requirement: The bootstrapper covers the OpenSpec prerequisite chain

`/gatedloop:gates-init` SHALL detect whether the OpenSpec CLI is installed and, if
not, offer to install it. It SHALL then run the `openspec init` line for the
installed CLI (subject to the local-edit confirmation gate below) before proceeding
to gate binding, rather than requiring the adopter to have already run these steps
by hand. The line SHALL be `openspec init --tools claude --scope project` for
OpenSpec 2.1.0 and later, and `openspec init --tools claude` otherwise. Where the
project holds OpenSpec 1.x command files and the installed CLI is 2.0.0 or later,
it SHALL say before running the line that the run deletes those files and that the
skills replace them.

#### Scenario: The OpenSpec CLI is missing

- **WHEN** onboarding starts in a project with no OpenSpec CLI available
- **THEN** it offers to install it
- **AND** it waits for the adopter's confirmation before doing so

#### Scenario: OpenSpec is not yet initialized in the project

- **WHEN** onboarding starts in a project with the OpenSpec CLI present but no
  `openspec/` directory
- **THEN** it runs the `openspec init` line for the installed CLI (subject to the
  local-edit confirmation gate) rather than stopping and telling the adopter to run
  it manually

#### Scenario: OpenSpec 2.x initializes a new project

- **WHEN** onboarding runs with OpenSpec 2.4.1 installed in a project with no
  `openspec/` directory
- **THEN** it runs `openspec init --tools claude --scope project`, so the skills are
  installed in the project rather than in the adopter's home

#### Scenario: OpenSpec 2.x would delete 1.x command files

- **WHEN** onboarding runs with OpenSpec 2.4.1 installed in a project holding
  `.claude/commands/opsx/`
- **THEN** it says, before running init, that the run deletes those command files
  and that gatedloop uses the skills instead

### Requirement: The OpenSpec contract version is probed, not assumed

The shim SHALL record the OpenSpec CLI range it supports, as a minimum and the highest version it was verified against. The values SHALL match the range `docs/stability.md` declares. A doctor check SHALL compare the installed `openspec --version` against that range. It SHALL warn loudly when the version is below the minimum or above the highest verified, saying that versions outside the range are untested. A version outside the range SHALL NOT fail `gates validate` or block onboarding. The warning SHALL NOT describe OpenSpec as a pre-1.0 CLI.

#### Scenario: The installed OpenSpec CLI matches the tested version

- **WHEN** the doctor check runs and the installed OpenSpec CLI version is between the recorded minimum and the highest verified version, inclusive
- **THEN** no warning is produced

#### Scenario: OpenSpec 2.4.1 is in the range

- **WHEN** the doctor check runs with OpenSpec 2.4.1 installed
- **THEN** the version check is ok

#### Scenario: The installed OpenSpec CLI version differs

- **WHEN** the doctor check runs and the installed version is above the highest verified version
- **THEN** it warns loudly, naming the installed version and the range
- **AND** it does not fail `gates validate` or stop onboarding on that basis alone

#### Scenario: The installed OpenSpec CLI is older than the minimum

- **WHEN** the doctor check runs and the installed version is below the recorded minimum
- **THEN** it warns loudly, naming the installed version and the range

## ADDED Requirements

### Requirement: The doctor checks that OpenSpec's authoring steps resolve

`gates doctor` SHALL report whether each of the five authoring steps gatedloop's
prompts name resolves for Claude Code, by the same check onboarding uses, warning
with a remedy for each step that does not. The check SHALL stay advisory: it never
fails the doctor, `gates validate` or onboarding.

#### Scenario: Every step resolves

- **WHEN** `gates doctor` runs in a project where all five steps resolve
- **THEN** the check is ok and says how they resolve

#### Scenario: A step is missing

- **WHEN** `gates doctor` runs where the archive step resolves neither as a skill nor as a command
- **THEN** it warns naming the archive step and the `openspec init` line to run

#### Scenario: A skill is not linked

- **WHEN** `gates doctor` runs where `openspec-propose` is under `.agents/skills/` and under no `.claude/skills/` directory
- **THEN** it warns that the propose skill is installed but not linked for Claude Code, naming where it is

#### Scenario: HOME is unset

- **WHEN** `gates doctor` or `gates openspec steps` runs with no `HOME` in the environment
- **THEN** the personal-skill candidate (unless `CLAUDE_CONFIG_DIR` is set and non-empty) and the home `.agents/skills/` candidate are skipped, every other step resolves as usual, and the command completes with no error

#### Scenario: 1.x command files on a 2.x CLI

- **WHEN** `gates doctor` runs with OpenSpec 2.4.1 in a project holding `.claude/commands/opsx/`
- **THEN** the check says that `openspec init` or `openspec update` deletes those files and that gatedloop no longer needs them
