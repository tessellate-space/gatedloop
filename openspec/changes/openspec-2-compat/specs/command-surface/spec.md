## MODIFIED Requirements

### Requirement: gatedloop ships no command that duplicates a maintained upstream asset
The plugin SHALL NOT ship a command, skill, or template that reproduces the content of an asset installed and maintained by OpenSpec or by a community schema. Artifact authoring SHALL be deferred to OpenSpec's own authoring steps: its `openspec-*` skills, or the `/opsx:*` commands an OpenSpec 1.x project may still hold. A command MAY delegate to an upstream step in order to add a guarantee upstream does not make, provided it holds no copy of the upstream prompt.

#### Scenario: The forked authoring commands are gone
- **WHEN** the plugin's `commands/` directory is listed
- **THEN** it contains no `explore.md` or `propose.md`

#### Scenario: A contributor proposes re-adding an authoring command
- **WHEN** a command is proposed whose function is already provided by an upstream OpenSpec skill or `/opsx:*` command
- **THEN** the `no-forked-upstream-assets` rule rejects it, and the reviewer can cite that rule-id

#### Scenario: A delegating command is proposed
- **WHEN** a command delegates to an upstream step and adds an enforceable guarantee, holding no copy of the upstream prompt
- **THEN** the rule permits it, and the retained delegation is the whole of its content

#### Scenario: A delegating command accumulates upstream logic
- **WHEN** a delegating command grows a step that reproduces upstream behaviour rather than adding a guarantee
- **THEN** it is treated as a fork and the rule rejects it

#### Scenario: Commands with no upstream equivalent are retained
- **WHEN** the retained command set is checked
- **THEN** it contains the onboarding command, the session-brief command, and the `tdd-apply` skill, none of which has an upstream equivalent

#### Scenario: A delegating command runs on OpenSpec 2.x
- **WHEN** `/gatedloop:propose` or `/gatedloop:archive` runs in a project whose OpenSpec installed only skills
- **THEN** it delegates to the `openspec-propose` or `openspec-archive-change` skill, and never to a `/opsx:*` command that does not exist

#### Scenario: A delegating command runs on a 1.x project without the skill
- **WHEN** `/gatedloop:propose` runs in a project that holds `.claude/commands/opsx/propose.md` and no `openspec-propose` skill
- **THEN** it delegates to `/opsx:propose`

### Requirement: The upstream command surface is a checked prerequisite
Onboarding SHALL verify that OpenSpec's Claude Code integration is installed, rather than assuming it. Presence SHALL be established per authoring step gatedloop's prompts reference (explore, propose, apply, sync, archive), each resolving as an `openspec-*` skill Claude Code can load (in the project's `.claude/skills/` or the personal skills directory) or as a 1.x `/opsx:*` command file, not by the existence of a containing directory. A skill installed in an `.agents/skills/` directory but not linked into a `.claude/skills/` directory SHALL be reported as not linked rather than as present. OpenSpec's own presence SHALL be established from the root it resolves rather than from a command's exit status. The check SHALL write nothing.

#### Scenario: The integration is missing
- **WHEN** onboarding runs in a project where no authoring step resolves as a skill or a command
- **THEN** it reports the missing prerequisite and offers to run the `openspec init` line for the installed CLI

#### Scenario: The integration is partially installed
- **WHEN** onboarding runs in a project where some but not all of the five authoring steps resolve
- **THEN** it names the specific missing steps and offers to run the `openspec init` line, rather than reporting a pass

#### Scenario: The skills are installed but not linked
- **WHEN** onboarding runs where `openspec-propose` exists under `.agents/skills/` and under no `.claude/skills/` directory
- **THEN** it reports the propose step as not linked, names where the skill is, and gives the remedy

#### Scenario: OpenSpec is absent
- **WHEN** onboarding runs in a directory with no `openspec/` anywhere above it
- **THEN** it detects the absence from the resolved root being implicit, and does not treat the command's zero exit status as proof of initialization

#### Scenario: The integration is present
- **WHEN** onboarding runs in a project where every referenced upstream step resolves
- **THEN** the preflight passes without prompting

#### Scenario: The integration is present as 2.x project skills
- **WHEN** onboarding runs in a project whose `.claude/skills/` links all five `openspec-*` skills
- **THEN** the preflight passes without prompting

#### Scenario: The integration is present as 2.x personal skills
- **WHEN** onboarding runs where the five `openspec-*` skills are in the personal skills directory and none in the project
- **THEN** the preflight passes without prompting

#### Scenario: The integration is present as 1.x commands
- **WHEN** onboarding runs in a project holding all five `.claude/commands/opsx/` command files and no skills
- **THEN** the preflight passes without prompting

#### Scenario: The user declines installation
- **WHEN** the user declines the offer to install the upstream integration
- **THEN** onboarding reports that the authoring half of the workflow will be unavailable, and does not write a partial configuration

#### Scenario: The generated commands have been modified locally
- **WHEN** onboarding finds the upstream commands or skills present but edited
- **THEN** it warns once that those edits may not survive an upstream update, and names the supported alternative

### Requirement: Cross-references point at the maintaining project
Every reference to artifact authoring in shipped prompts and documentation SHALL name the upstream OpenSpec step, by its `openspec-*` skill and, where a 1.x reader needs it, its `/opsx:*` command, and every reference to the loop SHALL name the gatedloop command.

#### Scenario: A shipped prompt refers to proposing a change
- **WHEN** any command, skill, agent, or hook output refers to creating a change proposal
- **THEN** it names OpenSpec's `openspec-propose` skill (with `/opsx:propose` as the 1.x spelling) rather than a `/gatedloop:` equivalent

#### Scenario: The session brief offers next actions
- **WHEN** the SessionStart brief presents a menu grounded in live OpenSpec state
- **THEN** authoring actions are offered as upstream steps, each spelled as it resolves in this project, and loop actions as gatedloop commands

#### Scenario: The brief runs on OpenSpec 2.x
- **WHEN** the SessionStart brief runs in an onboarded project whose authoring steps resolve as `openspec-*` skills only
- **THEN** it offers `/openspec-explore`, `/openspec-propose`, `/openspec-sync-specs` and `/gatedloop:archive`, and names no `/opsx:` command

#### Scenario: The brief runs where a referenced command is not installed
- **WHEN** the SessionStart brief runs in a project where one of the upstream steps its menu names resolves neither as a skill nor as a command
- **THEN** that entry is omitted rather than offered, so the menu never sends the user at a step that does not resolve

#### Scenario: The brief runs with no OpenSpec state
- **WHEN** the SessionStart brief runs in a project where OpenSpec is not initialized
- **THEN** it offers onboarding as the single next step instead of a menu of loop commands that have nothing to consume

#### Scenario: The README shows where the handoff happens
- **WHEN** a reader looks at the README's workflow diagram
- **THEN** it distinguishes the artifacts upstream produces from the loop gatedloop runs, rather than presenting one uniform `/gatedloop:` pipeline
