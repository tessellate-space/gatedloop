# command-surface Specification

## Purpose
Which commands, skills and templates gatedloop ships, and which it leaves to upstream OpenSpec. Authoring stays with the maintained `/opsx:*` commands, a gatedloop command may only delegate to add a guarantee upstream lacks, and onboarding checks that the upstream commands the prompts reference are actually installed.

## Requirements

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

### Requirement: Archiving a change leaves no uncommitted move
Archiving SHALL record the archive in git rather than leaving the moved change directory in the working tree.

#### Scenario: The archive is committed
- **WHEN** a completed change is archived through gatedloop
- **THEN** the moved directory is staged and committed, and the working tree is clean with respect to the move

#### Scenario: The commit fails
- **WHEN** the archive commit cannot be made
- **THEN** the failure is surfaced and the command stops, rather than reporting success over an uncommitted archive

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

### Requirement: Customisation is directed at the schema, not the generated commands
Documentation SHALL identify forking a schema as the supported way to change how artifacts are authored, and SHALL state that editing OpenSpec's generated command files is not supported.

#### Scenario: An adopter wants different artifacts or different prompts
- **WHEN** a reader asks how to change what authoring produces
- **THEN** the docs direct them to fork the schema, which is their own file and survives an upstream update

#### Scenario: An adopter has already edited a generated command
- **WHEN** local edits exist in OpenSpec's generated commands
- **THEN** the docs explain that an upstream update may overwrite them and how to express the same intent as a schema fork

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

### Requirement: The conventions rules-doc forbids future forks
The rules-doc SHALL carry a stable rule-id forbidding forked upstream assets, replacing the rule that mandated the `/gatedloop:` namespace for all references.

#### Scenario: The obsolete rule is retired
- **WHEN** the rules-doc is inspected after this change
- **THEN** it contains no rule describing `/opsx:` as a legacy prefix

#### Scenario: The replacement rule resolves
- **WHEN** `gates rules` resolves rule-ids for a diff touching `commands/`
- **THEN** `no-forked-upstream-assets` is among the resolvable ids, and a review finding can cite it

### Requirement: Planner and orchestrator roles ship as commands over shipped primitives

The plugin SHALL ship `/gatedloop:planner` and `/gatedloop:orchestrator` as prompt
commands that add no shim code. The planner command SHALL forbid dispatching an
implementer, a merge runner or a test author outside preflight mode, and SHALL forbid
implementing, merging and archiving. Running the plan loop SHALL be part of the
planner's job: on its own `plan/<change>` branch, in its own worktree, the planner
command SHALL direct running the loop at the tier `gates plan tier` computes, and
dispatching the plan-review agent, the test author in preflight mode and the
convention review in authored-set mode for it. It SHALL direct recording each verdict
with `gates plan record`, and never a real `gates tests handoff`, a review verdict or a
halt. Before running `gates handoff`, the planner command SHALL run `gates plan check
<change> --against <target>`, and on a finding SHALL read what moved against the plan.
It SHALL send a handoff only after `gates handoff` exits 0 and the plan still holds,
and otherwise report and send nothing. The orchestrator command SHALL require running
a handoff's `verify` command before queueing and SHALL rebuild its queue from git, not
messages, when unsure. Each SHALL tell the agent to re-run it after compaction.

#### Scenario: A refused handoff

- **WHEN** a planner runs `gates handoff <change>` and it exits 1
- **THEN** the planner command directs reporting the reason to the user and sending
  nothing

#### Scenario: A handoff that no longer verifies

- **WHEN** the orchestrator receives a payload whose `verify` command fails
- **THEN** the orchestrator command directs dropping it and reporting why

#### Scenario: The planner runs the plan loop

- **WHEN** the project declares `loop.plan-preflight: run` and the planner proposes a
  change
- **THEN** the planner command directs running the loop at the computed tier on its
  own plan branch, dispatching plan review, the preflight test author and the
  authored-set review, and recording each verdict with `gates plan record`

#### Scenario: Any other dispatch stays forbidden

- **WHEN** a planner considers dispatching an implementer, a merge runner, or a test
  author outside preflight mode
- **THEN** the planner command forbids it

#### Scenario: The loop stops on a question

- **WHEN** the plan loop stops on a recorded question
- **THEN** the planner command directs putting the question and its options at the top
  of the plan PR's body, opening it as a draft, and resuming the loop with
  `gates plan resume` only after the question is answered

#### Scenario: A plan that drifted while queued

- **WHEN** `gates plan check <change> --against <target>` reports a file the plan names
  that has changed since the plan's base, and the plan no longer holds against it
- **THEN** the planner command directs reporting the finding and sending no handoff
