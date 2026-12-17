## MODIFIED Requirements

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
