# review-provenance Specification

## Purpose
Makes a convention review's isolation checkable: the host, not the reviewer or its caller, records that a review ran as the isolated `convention-review` subagent, every review row says whether it did, and a project can refuse to merge on a review that ran inline.

## Requirements

### Requirement: Review provenance is recorded by the host, never by the caller

When the `convention-review` subagent stops, a plugin hook SHALL append a `review-provenance` row to the change's ledger with the subagent's id, its transcript path and the tree it stopped on. No prompt SHALL instruct an agent to record provenance itself.

#### Scenario: A subagent review leaves provenance
- **WHEN** the `convention-review` subagent stops on a change branch
- **THEN** the change's ledger gains a `review-provenance` row naming the agent id, the transcript path and the current tree

#### Scenario: Another subagent leaves none
- **WHEN** any other subagent (for example `test-author` or `merge-runner`) stops
- **THEN** no `review-provenance` row is written

#### Scenario: Off a change branch
- **WHEN** the `convention-review` subagent stops on the merge target or a `plan/*` branch
- **THEN** no row is written and the hook exits 0

#### Scenario: A failing shim never blocks the host
- **WHEN** the `convention-review` subagent stops and `gates review provenance` exits non-zero
- **THEN** the hook exits 0, no row is written, and the failure is reported on stderr

### Requirement: Provenance input must come from the host

`gates review provenance` SHALL refuse input that does not carry an `agent_type` naming the `convention-review` agent, an `agent_id`, and an `agent_transcript_path` that exists as a file, and SHALL exit non-zero naming what was missing.

#### Scenario: Hand-written provenance is refused
- **WHEN** `gates review provenance` is given input whose transcript path does not exist
- **THEN** it exits 1, writes no row, and names the missing transcript

#### Scenario: Input with no agent id is refused
- **WHEN** `gates review provenance` is given input with no `agent_id`
- **THEN** it exits 1, writes no row, and names the missing `agent_id`

#### Scenario: Provenance is not a gate run
- **WHEN** the ledger holds a `review-provenance` row
- **THEN** `gates stats` does not count it as a gate run

### Requirement: Every review row states how the review ran

`gates review record` SHALL stamp each row it writes with `via: subagent` when the change's ledger holds a `review-provenance` row for the same tree, and `via: inline` otherwise, and SHALL print which. Rows recorded before this change carry no `via` and SHALL read as `inline`.

#### Scenario: A review after a subagent run
- **WHEN** a `review-provenance` row exists for tree T and `gates review record clean --task 1.2` runs on tree T
- **THEN** the review row carries `via: subagent`, and the output says the review ran as the isolated subagent

#### Scenario: A review with no subagent run
- **WHEN** no `review-provenance` row exists for the current tree and `gates review record clean --task 1.2` runs
- **THEN** the review row carries `via: inline`, and the output says the review ran inline

#### Scenario: The authored-set review is stamped too
- **WHEN** `gates review record clean --scope authored` runs on a tree with provenance
- **THEN** the row carries `via: subagent`

#### Scenario: Staging after the review breaks the join
- **WHEN** a `review-provenance` row exists for tree T, more is staged so the index is tree U, and `gates review record clean --task 1.2` runs
- **THEN** the review row carries `via: inline`

### Requirement: The reviewer cannot run commands outside a read-only set

A `PreToolUse` hook SHALL deny any `Bash` call made from inside the `convention-review` agent unless the command is one of `git diff`, `git show`, `git log`, `git status`, `gates rules` or `gates tests show`, and SHALL name the allowed set when it denies, together with the denied flags (`--output`, `--ext-diff`, `--textconv`) and the three accepted shim spellings. The shim SHALL be named as the bare `gates`, `./bin/gates` or `${CLAUDE_PLUGIN_ROOT}/bin/gates`; a path to any other file that happens to be called `gates` is not the shim. A git command SHALL be denied when it carries a flag that makes git write a file (`--output`) or run a configured program (`--ext-diff`, `--textconv`), each also in the abbreviations git accepts. Calls from any other agent or the main session SHALL be unaffected.

#### Scenario: A read command is allowed
- **WHEN** the `convention-review` agent runs `git diff --staged`
- **THEN** the call proceeds

#### Scenario: A write is denied
- **WHEN** the `convention-review` agent runs `git commit -m x` or `gates review record clean`
- **THEN** the call is denied, and the reason lists the allowed commands

#### Scenario: A file-writing flag is denied
- **WHEN** the `convention-review` agent runs `git diff --output=x`
- **THEN** the call is denied

#### Scenario: A program-executing flag is denied
- **WHEN** the `convention-review` agent runs `git diff --ext-diff`, `git log -p --textconv` or `git show --ext=x`
- **THEN** the call is denied, and the reason lists the allowed commands, the denied flags and the three accepted shim spellings

#### Scenario: The flags that switch execution off are allowed
- **WHEN** the `convention-review` agent runs `git diff --no-ext-diff --no-textconv` or `git diff --text`
- **THEN** the call proceeds

#### Scenario: The shim is accepted in the spellings the prompts use
- **WHEN** the `convention-review` agent runs `gates rules`, `./bin/gates rules` or `${CLAUDE_PLUGIN_ROOT}/bin/gates tests show add-thing`
- **THEN** the call proceeds

#### Scenario: A program that is merely named gates is denied
- **WHEN** the `convention-review` agent runs `/tmp/x/gates rules` or `../gates rules`
- **THEN** the call is denied, and the reason lists the allowed commands, the denied flags and the three accepted shim spellings

#### Scenario: A global option before the subcommand is denied
- **WHEN** the `convention-review` agent runs `git -C . diff`
- **THEN** the call is denied

#### Scenario: Other agents are untouched
- **WHEN** the `tdd-implementer` agent runs `gates review record clean --task 1.2`
- **THEN** this hook does not deny it

#### Scenario: A compound command with one denied part is denied
- **WHEN** the `convention-review` agent runs `git diff && git commit -m x`
- **THEN** the call is denied, and the reason lists the allowed commands

### Requirement: The reviewer does not load the project's memory files

The shipped `convention-review` agent SHALL declare that it starts without the project's `CLAUDE.md`, so it judges the diff against the rules `gates rules` names and not against project lore.

#### Scenario: The agent definition opts out
- **WHEN** the shipped `agents/convention-review.md` is read
- **THEN** its frontmatter sets `omitClaudeMd: true`

### Requirement: An adopter can refuse to merge on an inline review

The manifest SHALL accept `loop.review` with values `recorded` (default) and `isolated`. Under `isolated`, `gates merge` step 1 SHALL refuse a change whose latest clean review row, for any task or for the authored set, is `via: inline`, naming each. Under `recorded`, step 1 SHALL report the count of inline reviews and SHALL NOT refuse on them.

#### Scenario: Isolated policy refuses an inline review
- **WHEN** `loop.review: isolated` is declared and task 2.1's latest clean review row is `via: inline`
- **THEN** `gates merge` stops at step 1, exits 1, and names task 2.1

#### Scenario: A later isolated review supersedes an inline one
- **WHEN** `loop.review: isolated` is declared and task 2.1 has an inline clean review followed by a `via: subagent` clean review
- **THEN** step 1 does not refuse on task 2.1

#### Scenario: An inline authored-set review is refused
- **WHEN** `loop.review: isolated` is declared and the latest clean `--scope authored` review row is `via: inline`
- **THEN** `gates merge` stops at step 1, exits 1, and names the authored set

#### Scenario: A review row from before this change counts as inline
- **WHEN** `loop.review: isolated` is declared and task 2.1's latest clean review row has no `via`
- **THEN** `gates merge` stops at step 1, exits 1, and names task 2.1

#### Scenario: The default only reports
- **WHEN** `loop.review` is absent and two tasks' latest clean reviews are `via: inline`
- **THEN** step 1 proceeds and prints that 2 reviews ran inline

#### Scenario: No inline reviews, no line
- **WHEN** `loop.review` is absent and every latest clean review is `via: subagent`
- **THEN** step 1 proceeds and prints no inline-review line

#### Scenario: Upgrade offers the key
- **WHEN** a project's manifest has no `loop.review` and `/gatedloop:upgrade` runs
- **THEN** it offers the `review` item (since 0.14.0) with the choices: leave it unset, `recorded`, or `isolated`

#### Scenario: An unknown value fails validation
- **WHEN** `loop.review: strict` is declared
- **THEN** `gates validate` exits 1 naming the allowed values
