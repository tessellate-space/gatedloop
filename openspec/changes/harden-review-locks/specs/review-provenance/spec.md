## ADDED Requirements

### Requirement: A reviewer command carries no shell expansion

The reviewer hook SHALL deny a `convention-review` agent's command when any of its words contains `$`, except a word that is exactly `${CLAUDE_PLUGIN_ROOT}/bin/gates`, or holds a brace bash could expand: a `{` not immediately preceded by `@`, or an `@{` whose contents up to the next `}` hold a `{`, a `,` or `..`. The denial SHALL name both expansion limits. Other agents and the main session SHALL be unaffected.

#### Scenario: A parameter expansion inside a flag is denied
- **WHEN** the `convention-review` agent runs `git diff --ou${x}tput=/tmp/p`, `git diff --ou$x`, `git diff "--ext${x}-diff"` or `git diff $'--output=/tmp/p'`
- **THEN** the call is denied, and the reason says no `$` expansion is allowed except `${CLAUDE_PLUGIN_ROOT}/bin/gates`

#### Scenario: A `$` in any other word is denied
- **WHEN** the `convention-review` agent runs `git log -1 $HOME` or `${CLAUDE_PLUGIN_ROOT}/bin/gates rules ${x}`
- **THEN** the call is denied

#### Scenario: A brace list is denied
- **WHEN** the `convention-review` agent runs `git diff --{output=/tmp/p,stat}`, `git diff {--output=/tmp/p,HEAD}`, `git diff --ext-{diff,x}` or `git log {1..3}`
- **THEN** the call is denied, and the reason says no `{a,b}` brace list is allowed

#### Scenario: A nested brace list is denied
- **WHEN** the `convention-review` agent runs `git diff {@{0},--output=out.txt}`, `git diff {HEAD@{0},--ext-diff}`, `git log -1 {@{0},--output=/tmp/p}`, `git diff {--output=/tmp/p{x},HEAD}` or `git diff @{@{0},--output=/tmp/p}`, alone or after a lane prefix `cd <worktree> && `
- **THEN** the call is denied

#### Scenario: A brace list inside a git ref form is denied
- **WHEN** the `convention-review` agent runs `git show HEAD@{1,2}` or `git log @{0..2}`
- **THEN** the call is denied

#### Scenario: The plugin-root shim spelling is still allowed
- **WHEN** the `convention-review` agent runs `${CLAUDE_PLUGIN_ROOT}/bin/gates rules` or `${CLAUDE_PLUGIN_ROOT}/bin/gates tests show add-thing`
- **THEN** the call proceeds

#### Scenario: A brace that bash leaves alone is still allowed
- **WHEN** the `convention-review` agent runs `git log @{u}..HEAD`, `git show HEAD@{1}`, `git diff @{0}` or `git diff @{-1}`, alone or after a lane prefix `cd <worktree> && `
- **THEN** the call proceeds

#### Scenario: Other agents are untouched by the expansion rule
- **WHEN** the `tdd-implementer` agent runs `git diff --ou${x}tput=/tmp/p`
- **THEN** this hook does not deny it

### Requirement: A `#` in a reviewer command hides nothing

The reviewer hook SHALL read a `#` as an ordinary character of the word it is in, as bash does mid-word, so no text after a `#` is hidden from the judgement. A word that starts with `#` SHALL be judged as a word, which errs toward denial.

#### Scenario: A `#` mid-word hides nothing
- **WHEN** the `convention-review` agent runs `git status -- x#y; touch pwned`, `git log -1 x# --output=/tmp/p`, `git diff x#${y}` or `git status # ; touch pwned`
- **THEN** the call is denied

#### Scenario: A leading comment word smuggles nothing
- **WHEN** the `convention-review` agent runs `# x; touch pwned`, `#; touch pwned` or `# git diff`
- **THEN** the call is denied

#### Scenario: A `#` in an allowed read is still allowed
- **WHEN** the `convention-review` agent runs `git log --grep=#412 -1` or `git diff -- 'docs/a#b.md'`
- **THEN** the call proceeds

### Requirement: A lane path has no dot component and names a live worktree

The reviewer hook SHALL deny a lane prefix `cd <path> && ` whose `<path>` has a `.` or `..` component, and SHALL NOT count an entry of `git worktree list --porcelain` marked `prunable` or `bare` as a worktree the prefix may name. The denial SHALL say the `cd` path takes no `.` or `..` component.

#### Scenario: A `..` through a symlink is denied
- **WHEN** a symlink `<tmp>/link` points to the subdirectory `sub` of worktree `lane-b`, and the `convention-review` agent runs `cd <tmp>/link/.. && git diff`
- **THEN** the call is denied

#### Scenario: A dot component that names a worktree is still denied
- **WHEN** the `convention-review` agent runs `cd <lane-b>/. && git diff`, `cd <lane-b>/./ && git status` or `cd <lane-b>/sub/.. && git diff`
- **THEN** the call is denied, and the reason says the `cd` path takes no `.` or `..` component

#### Scenario: A prunable worktree is not a lane
- **WHEN** worktree `lane-gone` was added and its directory then deleted, so `git worktree list --porcelain` marks it `prunable`, and the `convention-review` agent runs `cd <lane-gone> && git diff`
- **THEN** the call is denied

#### Scenario: A bare repository is not a lane
- **WHEN** the hook's working directory is worktree `lane-x` of the bare repository `bare.git`, and the `convention-review` agent runs `cd <bare.git> && git log -1`
- **THEN** the call is denied

#### Scenario: A plain lane path is still allowed
- **WHEN** the `convention-review` agent runs `cd <lane-b> && git diff`, or `cd <lane-x> && git status` from worktree `lane-x` of `bare.git`
- **THEN** the call proceeds
