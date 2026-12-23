# review-provenance Specification

## Purpose
Makes a convention review's isolation checkable: the host, not the reviewer or its caller, records that a review ran as the isolated `convention-review` subagent, every review row says whether it did, and a project can refuse to merge on a review that ran inline.

## Requirements

### Requirement: Review provenance is recorded by the host, never by the caller

When the `convention-review` subagent stops, a plugin hook SHALL append a `review-provenance` row to the change's ledger with the subagent's id, its transcript path, the tree it stopped on, and the verdict its reply gives. The reply SHALL be the message of the last hand-back tool call (a `tool_use` named `SubagentHandback` whose input carries a string `message`) in the transcript at `agent_transcript_path`, when no assistant text follows that call there; otherwise the reply SHALL be the host's `last_assistant_message`. A transcript line that is not JSON SHALL be skipped, and a transcript that cannot be read SHALL leave the reply as `last_assistant_message`. The verdict SHALL be read from the last non-empty line of the reply: after trimming whitespace, removing one trailing `.`, stripping every `*`, `_` and `` ` `` character at either end, as one set, so a mixed run such as `_**` is stripped whole, and removing one trailing `.` again, a line reading `verdict: clean` or `verdict: findings` (case-insensitive, zero or more whitespace after the colon and none before it) gives `clean` or `findings`; any other last line, or no reply, gives no verdict, and the row is still written. No prompt SHALL instruct an agent to record provenance itself.

#### Scenario: A subagent review leaves provenance
- **WHEN** the `convention-review` subagent stops on a change branch
- **THEN** the change's ledger gains a `review-provenance` row naming the agent id, the transcript path and the current tree

#### Scenario: The verdict line is recorded
- **WHEN** the `convention-review` subagent stops on a change branch and its final message ends with the line `verdict: findings`
- **THEN** the `review-provenance` row carries `verdict: findings`

#### Scenario: Emphasis around the verdict line is ignored
- **WHEN** the subagent's final message ends with the line `**Verdict: clean.**`, `**verdict: clean**.` or `_**verdict: clean**_`
- **THEN** the `review-provenance` row carries `verdict: clean`

#### Scenario: A message with no verdict line records none
- **WHEN** the subagent's final message ends with `the review is partial: git diff failed`, or carries `verdict: clean` only on an earlier line
- **THEN** the `review-provenance` row is written with no verdict

#### Scenario: A payload with no final message records none
- **WHEN** the host's payload has no `last_assistant_message`, or one that is not a string, and the transcript holds no hand-back call
- **THEN** the `review-provenance` row is written with no verdict

#### Scenario: A reply handed back through a tool is read from the transcript
- **WHEN** the subagent's transcript ends with assistant text that has no verdict line, then a `SubagentHandback` call whose message ends with the line `verdict: clean`, then its tool result, and the payload's `last_assistant_message` is that earlier text
- **THEN** the `review-provenance` row carries `verdict: clean`

#### Scenario: The hand-back's message outranks the payload's text
- **WHEN** the payload's `last_assistant_message` ends with `verdict: clean` and the transcript's last hand-back call, with no assistant text after it, carries a message ending with `verdict: findings`
- **THEN** the `review-provenance` row carries `verdict: findings`

#### Scenario: A hand-back with no verdict line records none
- **WHEN** the transcript's last hand-back call, with no assistant text after it, carries a message with no verdict line, whatever the payload's `last_assistant_message` says
- **THEN** the `review-provenance` row is written with no verdict

#### Scenario: Text after the hand-back is the reply
- **WHEN** the transcript holds a hand-back call followed by assistant text, and the payload's `last_assistant_message` is that text, ending with `verdict: findings`
- **THEN** the `review-provenance` row carries `verdict: findings`

#### Scenario: A host that replies in text is read as before
- **WHEN** the transcript holds no hand-back call and the payload's `last_assistant_message` ends with `verdict: clean`
- **THEN** the `review-provenance` row carries `verdict: clean`

#### Scenario: An unreadable transcript falls back to the payload
- **WHEN** the transcript file's contents are not valid UTF-8 or none of its lines is JSON, and the payload's `last_assistant_message` ends with `verdict: findings`
- **THEN** the `review-provenance` row is written and carries `verdict: findings`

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

`gates review record` SHALL read the latest `review-provenance` row in the change's ledger for the tree it is about to stamp. It SHALL stamp the row `via: subagent` only when that provenance row's verdict equals the verdict being recorded. It SHALL stamp `via: inline` when there is no such provenance row, or when that row carries no verdict. In the second case it SHALL say on stderr that the subagent `returned no verdict` the host recorded; that when `the reply you received` ends with a verdict line, the row stands and the caller should `continue`; and that a reply with no verdict line is a reason to `re-dispatch` the review. It SHALL refuse, exiting 1 and writing no row and no marker, a verdict that differs from the provenance row's verdict, naming on stderr the tree, the subagent's verdict and its agent id. It SHALL print which `via` it stamped. Rows recorded before `via` existed carry none and SHALL read as `inline`.

#### Scenario: A review after a subagent run
- **WHEN** a `review-provenance` row with `verdict: clean` exists for tree T and `gates review record clean --task 1.2` runs on tree T
- **THEN** the review row carries `via: subagent`, and the output says the review ran as the isolated subagent

#### Scenario: A findings verdict that matches
- **WHEN** a `review-provenance` row with `verdict: findings` exists for tree T and `gates review record findings --task 1.2` runs on tree T
- **THEN** the review row carries `via: subagent`

#### Scenario: A review with no subagent run
- **WHEN** no `review-provenance` row exists for the current tree and `gates review record clean --task 1.2` runs
- **THEN** the review row carries `via: inline`, and the output says the review ran inline

#### Scenario: A subagent that returned no verdict
- **WHEN** the only `review-provenance` row for tree T carries no verdict and `gates review record clean --task 1.2` runs on tree T
- **THEN** it exits 0, the review row carries `via: inline`, and stderr contains `returned no verdict`, `the reply you received`, `continue` and `re-dispatch`

#### Scenario: A verdict that contradicts the subagent's is refused
- **WHEN** the latest `review-provenance` row for tree T carries `verdict: findings` and `gates review record clean --task 1.2` runs on tree T
- **THEN** it exits 1, writes no review row and no review marker, prints nothing on stdout, and names on stderr tree T, the verdict `findings` and the agent id

#### Scenario: A re-dispatched review supersedes the first
- **WHEN** tree T has a `review-provenance` row with no verdict followed by one with `verdict: clean`, and `gates review record clean --task 1.2` runs on tree T
- **THEN** the review row carries `via: subagent`

#### Scenario: The authored-set review is stamped too
- **WHEN** `gates review record clean --scope authored` runs on a tree whose latest provenance row carries `verdict: clean`
- **THEN** the row carries `via: subagent`

#### Scenario: Staging after the review breaks the join
- **WHEN** a `review-provenance` row exists for tree T, more is staged so the index is tree U, and `gates review record clean --task 1.2` runs
- **THEN** the review row carries `via: inline`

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

### Requirement: Under the isolated policy a commit that ticks a task needs that task's isolated review

When `loop.review` is `isolated` and a commit on a branch naming an active change ticks a task, `gates discipline check-commit`, and so both commit hooks, SHALL refuse it unless each task it ticks has, as its latest per-task review row, a clean `via: subagent` review on the staged tree with the ledger left out. The refusal SHALL name each failing task and why. The condition SHALL apply whatever grade allowed the commit, a planning-grade one included. A commit that ticks no task, a commit off a change branch, and every commit under `recorded` SHALL be judged as before.

#### Scenario: A task committed with no review

- **WHEN** `loop.review: isolated` is declared, the staged `tasks.md` ticks task 2.1, `ci` is green on the staged tree, and no review row names 2.1
- **THEN** the commit is denied, naming 2.1 and that no review was recorded

#### Scenario: The latest review had findings

- **WHEN** `loop.review: isolated` is declared and task 2.1's latest review row on the staged tree is `findings`, after an earlier clean one
- **THEN** the commit is denied, naming 2.1

#### Scenario: An inline review

- **WHEN** `loop.review: isolated` is declared and task 2.1's latest review row is clean and `via: inline`
- **THEN** the commit is denied, naming 2.1 and that the review ran inline

#### Scenario: A review of another tree

- **WHEN** `loop.review: isolated` is declared and task 2.1's latest clean `via: subagent` review was recorded before a source edit was staged
- **THEN** the commit is denied, naming 2.1 and that the review was on another tree

#### Scenario: An isolated review of the staged tree

- **WHEN** `loop.review: isolated` is declared, task 2.1's latest review row is clean and `via: subagent` on the staged tree, and the ledger row was staged after it
- **THEN** the commit is allowed

#### Scenario: A planning-grade ticking commit

- **WHEN** `loop.review: isolated` is declared and a commit whose staged diff is only under `openspec/` ticks task 2.1, with no review row for 2.1
- **THEN** the commit is denied, naming 2.1

#### Scenario: The implementer cannot run the reviewer

- **WHEN** `loop.review: isolated` is declared and the implementer's ticking commit is refused because no `convention-review` subagent can run on the host
- **THEN** the implementer halts with category `environment` and detail `review-at-commit <N.M>: no reviewer subagent`, and a refusal for findings or another tree is fixed in the loop and never halted on

#### Scenario: A commit that ticks no task

- **WHEN** `loop.review: isolated` is declared and a commit with a green `ci` marker stages no new tick
- **THEN** no review is required for it

#### Scenario: A commit off a change branch

- **WHEN** `loop.review: isolated` is declared and a commit with a green `ci` marker ticks a task on a detached HEAD
- **THEN** no review is required for it

#### Scenario: The default policy

- **WHEN** `loop.review` is absent and the staged `tasks.md` ticks task 2.1 with no review row for it
- **THEN** the commit is allowed as before

### Requirement: Under the isolated policy the merge refuses a ticked task with no clean review

`gates merge` step 1 SHALL treat as ticked on the branch each task checked in the head's `tasks.md` and not in the merge target's copy, or every task checked at the head when the target's copy cannot be read. Under `loop.review: isolated` it SHALL refuse each ticked task that has no clean per-task review row, naming it. Under `recorded` it SHALL refuse none of them, and SHALL print how many ticked tasks have no clean review, and only when there is at least one.

#### Scenario: A ticked task reaches the merge with no review

- **WHEN** `loop.review: isolated` is declared and task 2.1 is checked at the head, unchecked on the target, and has no clean review row
- **THEN** `gates merge` stops at step 1, exits 1, and names 2.1

#### Scenario: The target's plan cannot be read

- **WHEN** `loop.review: isolated` is declared, the merge target holds no copy of the change's `tasks.md`, and task 2.1 is checked at the head with no clean review row
- **THEN** step 1 counts 2.1 as ticked on the branch and refuses, naming 2.1

#### Scenario: A task not ticked on the branch

- **WHEN** `loop.review: isolated` is declared and a task with no clean review row is unchecked at the head
- **THEN** step 1 does not refuse on it

#### Scenario: The default reports the missing reviews

- **WHEN** `loop.review` is absent and two tasks ticked on the branch have no clean review row
- **THEN** step 1 proceeds and prints that 2 ticked tasks have no clean review

#### Scenario: Every ticked task reviewed

- **WHEN** `loop.review` is absent and every task ticked on the branch has a clean review row
- **THEN** step 1 prints no missing-review line

#### Scenario: A project that set the key is told once

- **WHEN** a project that declares `loop.review` upgrades to 0.15.0
- **THEN** `gates adoption` lists `review-at-commit` as decision-only, and its detail says what `isolated` now refuses at the commit and the merge and that `recorded` refuses neither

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
- **WHEN** a command the `convention-review` agent needs for its review fails or is denied
- **THEN** its reply says what failed and has no verdict line

### Requirement: The implementer records only the verdict the review returned

The implementer (the `tdd-apply` loop and the `tdd-implementer` agent) SHALL record exactly the verdict the last line of the reply it received names, for a per-task review and for the authored-set review. A reply with no verdict line SHALL be re-dispatched once, then halted. When the reply it received has a verdict line and `gates review record` notes that the host recorded none, the implementer SHALL keep the recorded row (`via: inline`) and continue, without a re-dispatch or a halt. The implementer SHALL NOT judge the diff itself in place of a subagent that ran and returned no verdict.

#### Scenario: A review with no verdict is re-dispatched, then halted
- **WHEN** the `convention-review` subagent returns a reply with no verdict line, twice, for task 1.1, with nothing staged between the two dispatches
- **THEN** the implementer records a halt with cause `environment` for task 1.1 whose detail quotes the second reply's last line in double quotes, and records no review verdict of its own for that tree

#### Scenario: A verdict the host did not record is kept
- **WHEN** the reply the implementer received for task 1.1 ends with `verdict: clean`, and `gates review record clean --task 1.1` stamps `via: inline` with the note that the subagent returned no verdict the host recorded
- **THEN** the implementer keeps that row, does not re-dispatch the review and does not halt, and goes on to the commit

#### Scenario: The inline fallback is not a stand-in
- **WHEN** nested subagents are available and the review subagent returned no verdict
- **THEN** the implementer does not run the review inline in its own context

#### Scenario: A refused record is answered with the subagent's verdict
- **WHEN** `gates review record` refuses the implementer's verdict because the subagent returned the other one
- **THEN** the implementer records the verdict the subagent returned

#### Scenario: The authored-set review halts without a task
- **WHEN** the authored-set review returns no verdict line twice within one round
- **THEN** the implementer records a halt with cause `environment` and no task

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
