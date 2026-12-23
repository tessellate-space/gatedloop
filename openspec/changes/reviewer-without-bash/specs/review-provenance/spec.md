## ADDED Requirements

### Requirement: The reviewer has no shell

The shipped `convention-review` agent SHALL declare only the `Read`, `Grep` and `Glob` tools. A `PreToolUse` hook SHALL deny every `Bash` call made from inside the `convention-review` agent, whatever the command, and the denial SHALL say that the agent has no shell and that it reads the brief written by `gates review brief`. Calls from any other agent or the main session SHALL be unaffected by that hook.

#### Scenario: The agent declares no Bash
- **WHEN** the `agents/convention-review.md` frontmatter is read
- **THEN** its `tools` are exactly `Read, Grep, Glob`

#### Scenario: A read command is denied
- **WHEN** the `convention-review` agent runs `git diff --staged`, `gates rules` or `gates tests show add-thing`
- **THEN** the call is denied, and the reason says the agent has no shell and names `gates review brief`

#### Scenario: A lane-prefixed read is denied
- **WHEN** the `convention-review` agent runs `cd <a worktree of the repository> && git diff`
- **THEN** the call is denied

#### Scenario: A command the allowlist misread is denied
- **WHEN** the `convention-review` agent runs `git status -- x#y; touch pwned`, `git diff --ou${x}tput=/tmp/p` or `git diff {@{0},--output=out.txt}`
- **THEN** the call is denied, with no parse of the command

#### Scenario: Other agents are untouched
- **WHEN** the `tdd-implementer` agent runs `gates review record clean --task 1.2`
- **THEN** this hook does not deny it

### Requirement: The review brief holds everything the reviewer reads

`gates review brief` SHALL write one markdown file per review under the worktree's ignored `.gatedloop/out/` and print only its absolute path. The file SHALL name the change, the scope, the lane and the staged tree, and hold the applicable rules with each rule's full text. A per-task or diff brief adds the unstaged and staged diffs (and the authoring state once tests are handed off); an authored-set brief adds the authoring state, rewrite diffs and held-tests directory.

#### Scenario: A task review's brief
- **WHEN** on a change's branch with task 1.2's work staged, `gates review brief --task 1.2` runs
- **THEN** it prints one absolute path under `.gatedloop/out/review/<change>/`, and that file names the change, scope `task 1.2`, the worktree and the staged tree, and holds the applicable rules, each rule's text and the staged diff

#### Scenario: A plain diff review off a change branch
- **WHEN** on the merge target with a staged diff and no change resolving, `gates review brief` runs
- **THEN** it writes the brief under `.gatedloop/out/review/`, naming no change, with the rules and both diffs

#### Scenario: An authored-set brief
- **WHEN** a change's tests were handed off and `gates review brief <change> --scope authored` runs
- **THEN** the brief holds the authoring state, the rewrite diffs and the absolute path of the change's holding area, and no diff of the working tree

#### Scenario: A preflight brief
- **WHEN** a plan loop's preflight store holds authored tests and `gates review brief <change> --scope authored --preflight` runs
- **THEN** the brief holds the preflight store's authoring state, its rewrite diffs and the absolute path of the store's held tests

#### Scenario: No configured diff program runs
- **WHEN** the repository configures `diff.external` and `gates review brief` runs
- **THEN** the configured program is not run, and the brief holds git's own diff

#### Scenario: Writing the brief leaves the staged tree as it was
- **WHEN** `gates review brief --task 1.2` runs
- **THEN** `git write-tree` prints the same tree before and after

### Requirement: A review brief that cannot be complete is not written

`gates review brief` SHALL exit 1, write no brief and say why when: a per-task or authored-set brief names no change and none resolves from the branch; `--preflight` is given without `--scope authored`, or `--task` with it; an authored-set brief has no handed-off tests, or under `--preflight` no preflight store; an applicable rule-id cannot be resolved to its text; or the staged tree cannot be computed.

#### Scenario: A rule-id with no text is refused
- **WHEN** a hot surface lists a rule-id that has no section in the rules-doc and `gates review brief` runs
- **THEN** it exits 1 naming the rule-id, and writes no brief

#### Scenario: A preflight flag without the authored scope is refused
- **WHEN** `gates review brief add-thing --preflight` runs
- **THEN** it exits 1 and writes no brief

#### Scenario: An authored-set brief before any handoff is refused
- **WHEN** a change has no handed-off tests and `gates review brief <change> --scope authored` runs
- **THEN** it exits 1 and writes no brief

### Requirement: A verdict is not recorded over a stale brief

`gates review record` SHALL refuse, exit 1 and write no row and no marker when the brief `gates review brief` wrote for the same change and the same review (the same task, the authored set, or the plain diff) exists and names a tree other than the staged tree the verdict would be recorded on, and the refusal SHALL name both trees and `gates review brief`. When no such brief exists, recording SHALL behave as before.

#### Scenario: The index moved after the brief
- **WHEN** a brief for task 1.2 was written, another file was then staged, and `gates review record clean --task 1.2` runs
- **THEN** it exits 1, writes no row and no marker, and names the brief's tree, the staged tree and `gates review brief`

#### Scenario: A brief of the staged tree
- **WHEN** a brief for task 1.2 was written on the staged tree and `gates review record clean --task 1.2` runs
- **THEN** the row is written as before

#### Scenario: Another task's brief does not block
- **WHEN** only a brief for task 1.1 exists, on an older tree, and `gates review record clean --task 1.2` runs
- **THEN** the row is written as before

### Requirement: The reviewer reads only its brief and its lane

The `convention-review` agent SHALL read the brief its dispatch names first, SHALL judge only the diff or the held tests the brief holds against only the rules the brief lists, and SHALL read any other file only inside the lane the brief names (a changed file for context, a held test under the held-tests directory the brief names, a spec scenario of the change), resolving a relative path against the lane.

#### Scenario: The reviewer reads the brief and a changed file in the lane
- **WHEN** the `convention-review` agent's dispatch carries `brief: /w/lane-b/.gatedloop/out/review/x/task-1.1.md`, whose lane is `/w/lane-b`, and it needs context for a line of `src/a.py`
- **THEN** it reads the brief and `/w/lane-b/src/a.py`, and no file outside `/w/lane-b`

## MODIFIED Requirements

### Requirement: Every convention review is dispatched with its lane

Every shipped prompt that dispatches the `convention-review` agent SHALL first write the review's brief with `gates review brief`, in the worktree whose diff or held tests are to be reviewed and after staging what is reviewed, and SHALL name that brief in the dispatch as a line `brief: <the absolute path it printed>`. The brief names the lane.

#### Scenario: A lane under an orchestrator is reviewed in its own worktree
- **WHEN** an orchestrator session standing in worktree A runs a `tdd-implementer` for the change in worktree B, and that implementer dispatches the `convention-review` agent for task 1.1
- **THEN** the dispatch carries `brief: <a path under B's .gatedloop/out/review/>`, written by `gates review brief --task 1.1` run in B

#### Scenario: The authored-set review names its lane
- **WHEN** the `tdd-apply` loop, an orchestrator after a re-author, or a planner's preflight dispatches the `convention-review` agent in authored-set mode
- **THEN** the dispatch carries `brief: <path>` for a brief written with `--scope authored` (and `--preflight` in a planner's preflight) in the worktree holding the change's held tests

### Requirement: The reviewer ends a completed review with a verdict line

The shipped `convention-review` agent SHALL end every reply in which it completed its review with one last plain-text line, `verdict: clean` or `verdict: findings`: `findings` when the reply holds at least one hard-rule violation, or in authored-set mode any finding against a test or any plan question for its caller, and `clean` otherwise. When it returns its reply through a hand-back tool call, the hand-back's message SHALL end with that line, and the last plain-text line it writes before the hand-back SHALL be the same line. When it could not complete its review, it SHALL say what failed and SHALL NOT write a verdict line.

#### Scenario: A clean review ends with the line
- **WHEN** the `convention-review` agent reviews a staged diff with no rule violation
- **THEN** its reply's last line is `verdict: clean`

#### Scenario: A review with a violation ends with the line
- **WHEN** the `convention-review` agent reviews a staged diff that violates a rule it was given
- **THEN** its reply's last line is `verdict: findings`

#### Scenario: A reply handed back through a tool carries the line twice
- **WHEN** the `convention-review` agent completes a clean review on a host where it returns its reply through a hand-back tool call
- **THEN** the hand-back's message ends with `verdict: clean`, and so does the last plain text it wrote before the hand-back

#### Scenario: An authored-set review with only a plan question
- **WHEN** the `convention-review` agent in authored-set mode finds no test defect but reports a plan question for its caller
- **THEN** its reply's last line is `verdict: findings`

#### Scenario: A review that could not complete gives no verdict
- **WHEN** the `convention-review` agent's dispatch names no brief, or the brief it names cannot be read
- **THEN** its reply says what failed and has no verdict line

## REMOVED Requirements

### Requirement: The reviewer cannot run commands outside a read-only set

**Reason**: The reviewer has no shell; a command allowlist predicted what the host's shell would run and was bypassed in round after round (#398, #399, zsh-only syntax, and the `#` residual `harden-review-locks` D10 accepted). Replaced by "The reviewer has no shell".

**Migration**: Dispatch the reviewer with `brief: <path>` from `gates review brief`; the reviewer reads the brief instead of running `git` or `gates`.

### Requirement: The reviewer reads only the lane its brief names

**Reason**: With no shell there is no command to prefix with `cd <lane> && `. Replaced by "The reviewer reads only its brief and its lane".

**Migration**: None for dispatchers beyond writing the brief; the brief names the lane.

### Requirement: A reviewer command carries no shell expansion

**Reason**: Added by `harden-review-locks` to the command allowlist this change deletes. With no shell, and a hook that denies every Bash call from the reviewer, there is no command whose expansion could be judged; "The reviewer has no shell" denies `git diff --ou${x}tput=/tmp/p` and every other spelling without parsing it.

**Migration**: None; the commands it allowed are now all denied, and the reviewer reads the brief instead.

### Requirement: A lane path has no dot component and names a live worktree

**Reason**: Added by `harden-review-locks` to the `cd <lane> && ` prefix this change removes. The lane is now the `lane:` line of a brief its dispatcher wrote with `gates review brief` from inside that worktree, so no path is resolved from command text.

**Migration**: None for dispatchers beyond writing the brief; the brief names the lane.
