## ADDED Requirements

### Requirement: The reviewer writes each finding on a finding line

The shipped `convention-review` agent SHALL write each hard-rule violation it reports, and in authored-set mode each finding against a test, as one plain-text line of the form `finding: <rule-id> <location> — <statement>`. `<rule-id>` is the rule's id as `gates rules` names it, followed by ` #<n>` for a numbered item of a built-in rule (as in `gatedloop.test-quality #13`). `<location>` is one token with no space: `<path>:<line>` or `<path>` for a diff finding, and `<path>` for an authored-set finding, whose statement begins with the task id. `<statement>` is one line saying what is wrong and the fix. A consistency nit and a plan question SHALL NOT be written as a finding line. A reply handed back through a hand-back tool SHALL carry its finding lines in the hand-back's message.

#### Scenario: A violation is written as a finding line
- **WHEN** the `convention-review` agent reviews a staged diff in which `commands/start.md` line 12 names a project-specific tool
- **THEN** its reply holds a line beginning `finding: stack-agnostic-prompts commands/start.md:12 — `, and its last line is `verdict: findings`

#### Scenario: A built-in item is cited with its number
- **WHEN** the `convention-review` agent finds a test file added beside the task's handed-off paths
- **THEN** the finding line's rule-id is `gatedloop.test-quality #13`

#### Scenario: A clean review has no finding line
- **WHEN** the `convention-review` agent reviews a staged diff with no rule violation and one consistency nit
- **THEN** its reply holds no line beginning `finding:`, and its last line is `verdict: clean`

### Requirement: The provenance row records what the review found

When the host records a `review-provenance` row, it SHALL read the finding lines from the same reply it reads the verdict from, and SHALL carry on the row `finding_count`, the number of lines in the reply that begin `finding:` after leading whitespace, list markers (`-`, `*`) and emphasis characters (`*`, `_`, `` ` ``) are trimmed, and `findings`, a list of at most 20 entries in reply order, each `{rule, path, statement}`. A line that matches the finding-line form SHALL give its rule-id, location and statement, the statement cut to 200 characters followed by `…` when it is longer. A line that begins `finding:` but does not match the form SHALL give an entry whose `rule` and `path` are null and whose `statement` is the text after `finding:`, cut the same way. A reply with no finding line SHALL give `finding_count: 0` and an empty `findings`, whatever its verdict. When there is no reply (no hand-back message and no string `last_assistant_message`), both SHALL be null. No other text of the reply SHALL be recorded.

#### Scenario: A finding is recorded with its rule and path
- **WHEN** the subagent's reply holds `finding: stack-agnostic-prompts commands/start.md:12 — names a stack tool; route it through gates run` and ends with `verdict: findings`
- **THEN** the `review-provenance` row carries `finding_count: 1` and `findings: [{rule: "stack-agnostic-prompts", path: "commands/start.md:12", statement: "names a stack tool; route it through gates run"}]`

#### Scenario: A numbered built-in item keeps its number
- **WHEN** the reply holds `finding: gatedloop.test-quality #13 tests/test_x.py — 2.1: a test beside the handed-off paths`
- **THEN** the entry's `rule` is `gatedloop.test-quality #13` and its `path` is `tests/test_x.py`

#### Scenario: A findings verdict that cites nothing
- **WHEN** the reply ends with `verdict: findings` and holds no line beginning `finding:`
- **THEN** the row carries `verdict: findings`, `finding_count: 0` and `findings: []`

#### Scenario: A finding line that does not match the form is kept
- **WHEN** the reply holds the line `finding: this file is wrong`
- **THEN** the row's `finding_count` counts it, and its entry is `{rule: null, path: null, statement: "this file is wrong"}`

#### Scenario: Many findings are counted in full and listed to twenty
- **WHEN** the reply holds 23 finding lines
- **THEN** the row carries `finding_count: 23` and the first 20 entries in `findings`

#### Scenario: A long statement is cut
- **WHEN** a finding line's statement is 300 characters long
- **THEN** its entry's `statement` is its first 200 characters followed by `…`

#### Scenario: Findings in a hand-back are read from the hand-back
- **WHEN** the transcript's last hand-back call, with no assistant text after it, carries a message holding two finding lines and ending with `verdict: findings`, and the payload's `last_assistant_message` holds none
- **THEN** the row carries `finding_count: 2`

### Requirement: A review row carries the findings of the subagent it joined

When `gates review record` stamps a row `via: subagent`, it SHALL copy `findings` and `finding_count` from the `review-provenance` row it joined, for a per-task review and for the authored-set review. A row stamped `via: inline` SHALL carry null for both. Rows recorded before these fields existed carry neither and SHALL read as null. No refusal, exit code, marker or `via` value of `gates review record` SHALL change.

#### Scenario: A subagent review's findings reach the review row
- **WHEN** the latest `review-provenance` row for tree T carries `verdict: findings` and one finding citing `fail-loud-gates`, and `gates review record findings --task 1.2` runs on tree T
- **THEN** the review row carries `via: subagent`, `finding_count: 1` and that finding

#### Scenario: An inline review records no findings
- **WHEN** no `review-provenance` row exists for the current tree and `gates review record findings --task 1.2` runs
- **THEN** the review row carries `via: inline`, `findings: null` and `finding_count: null`

#### Scenario: The authored-set review carries its findings
- **WHEN** `gates review record findings --scope authored` runs on a tree whose latest provenance row carries `verdict: findings` and two findings
- **THEN** the review row carries `finding_count: 2` and both findings
