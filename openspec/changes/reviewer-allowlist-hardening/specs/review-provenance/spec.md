## MODIFIED Requirements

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
