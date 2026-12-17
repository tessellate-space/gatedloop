## MODIFIED Requirements

### Requirement: The reviewer cannot run commands outside a read-only set

A `PreToolUse` hook SHALL deny any `Bash` call made from inside the `convention-review` agent unless the command is one of `git diff`, `git show`, `git log`, `git status`, `gates rules` or `gates tests show`, optionally preceded by one lane prefix, and SHALL name the allowed set when it denies, together with the denied flags (`--output`, `--ext-diff`, `--textconv`), the three accepted shim spellings and the lane prefix form. The shim SHALL be named as the bare `gates`, `./bin/gates` or `${CLAUDE_PLUGIN_ROOT}/bin/gates`; a path to any other file that happens to be called `gates` is not the shim. A git command SHALL be denied when it carries a flag that makes git write a file (`--output`) or run a configured program (`--ext-diff`, `--textconv`), each also in the abbreviations git accepts. The lane prefix SHALL be `cd <path> && ` at the very start of the command, where `<path>` is a literal absolute path that resolves to a worktree of the same repository as the hook's working directory; the commands after it SHALL be held to the same rules as a command without it. A `cd` anywhere else in the command, a `cd` followed by any operator other than `&&`, a `cd` with an option, a relative, `~` or variable path, and a path that is not a worktree of that repository SHALL be denied, as SHALL any lane prefix when the hook's working directory is not inside a git repository. Calls from any other agent or the main session SHALL be unaffected.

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
- **WHEN** the `convention-review` agent runs `git -C . diff`, or `git -C <path> diff` naming another worktree of the same repository
- **THEN** the call is denied

#### Scenario: Other agents are untouched
- **WHEN** the `tdd-implementer` agent runs `gates review record clean --task 1.2`
- **THEN** this hook does not deny it

#### Scenario: A compound command with one denied part is denied
- **WHEN** the `convention-review` agent runs `git diff && git commit -m x`
- **THEN** the call is denied, and the reason lists the allowed commands

#### Scenario: A read in another worktree of the same repository is allowed
- **WHEN** the hook's working directory is the repository's main checkout, a second worktree of that repository is at `/w/lane-b`, and the `convention-review` agent runs `cd /w/lane-b && git diff --staged`, `cd /w/lane-b && gates rules` or `cd /w/lane-b && git diff && git diff --staged`
- **THEN** the call proceeds

#### Scenario: The hook's own worktree may be named
- **WHEN** the `convention-review` agent runs `cd <the absolute path of the hook's own worktree> && git status`
- **THEN** the call proceeds

#### Scenario: A directory that is not a worktree of the repository is denied
- **WHEN** the `convention-review` agent runs `cd <path> && git diff`, where `<path>` is a git repository unrelated to the hook's, a plain directory, a subdirectory of a worktree, or a path that does not exist
- **THEN** the call is denied, and the reason names the lane prefix form

#### Scenario: A path the hook cannot read literally is denied
- **WHEN** the `convention-review` agent runs `cd lanes/b && git diff`, `cd ~/lanes/b && git diff`, `cd "$LANE" && git diff` or `cd -P /w/lane-b && git diff`
- **THEN** the call is denied

#### Scenario: The prefix is only a prefix
- **WHEN** the `convention-review` agent runs `cd /w/lane-b; git diff`, `cd /w/lane-b || git diff`, `cd /w/lane-b`, `git diff && cd /w/lane-b && git diff` or `cd /w/lane-b && cd /w/lane-c && git diff`
- **THEN** the call is denied

#### Scenario: The prefix does not widen the allowlist
- **WHEN** the `convention-review` agent runs `cd /w/lane-b && git commit -m x`, `cd /w/lane-b && git diff --ext-diff`, `cd /w/lane-b && git diff > out` or `cd /w/lane-b && git -C /w/lane-c diff`
- **THEN** the call is denied

#### Scenario: A hook outside any repository allows no lane
- **WHEN** the hook's working directory is not inside a git repository and the `convention-review` agent runs `cd /w/lane-b && git diff`
- **THEN** the call is denied

## ADDED Requirements

### Requirement: Every convention review is dispatched with its lane

Every shipped prompt that dispatches the `convention-review` agent SHALL name, in the brief, the absolute path of the worktree whose diff or held tests are to be reviewed, as a line `lane: <path>`.

#### Scenario: A lane under an orchestrator is reviewed in its own worktree
- **WHEN** an orchestrator session standing in worktree A runs a `tdd-implementer` for the change in worktree B, and that implementer dispatches the `convention-review` agent for task 1.1
- **THEN** the brief carries `lane: <B's absolute path>`

#### Scenario: The authored-set review names its lane
- **WHEN** the `tdd-apply` loop, an orchestrator after a re-author, or a planner's preflight dispatches the `convention-review` agent in authored-set mode
- **THEN** the brief carries `lane: <the absolute path of the worktree holding the change's held tests>`

### Requirement: The reviewer reads only the lane its brief names

When its brief names a lane, the `convention-review` agent SHALL run every Bash command with the prefix `cd <lane> && `, resolve every relative path it reads against the lane, and read no other worktree. When its brief names none, it SHALL run its commands unprefixed. A review whose lane-prefixed command is denied SHALL end with no verdict line.

#### Scenario: The reviewer's reads run in the lane
- **WHEN** the `convention-review` agent's brief carries `lane: /w/lane-b`
- **THEN** it runs `cd /w/lane-b && git diff --staged` and `cd /w/lane-b && gates rules`, and reads the rules-doc at `/w/lane-b/<the path gates rules printed>`

#### Scenario: A reviewer without a lane runs as before
- **WHEN** the `convention-review` agent's brief names no lane
- **THEN** it runs `git diff`, `gates rules` and the other reads without a prefix

#### Scenario: A denied lane gives no verdict
- **WHEN** the `convention-review` agent's `cd <lane> && git diff --staged` is denied
- **THEN** its reply says the lane could not be read and has no verdict line
