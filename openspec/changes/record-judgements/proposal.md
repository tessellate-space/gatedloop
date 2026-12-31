# Proposal

## Why

The ledger records what a gate decided and almost nothing about what a model judged. Four evidence reviews of one adopting project's ledger (435 changes, about 27,000 rows, December 2026) could count gate runs exactly, and came back "cannot tell" on every question about the judged parts of the loop:

- 109 convention reviews returned findings, and none left the reviewer's text or the rule it cited. "Every finding cites its rule-id" is a stated guarantee with no record behind it.
- 2,230 plan-lens runs are recorded as "found something" or not. What a lens found is in a report the preflight store keeps out of git, so it is gone when the lane is.
- 36 plan loops spent their round budget with no row saying how they ended.
- 67 of 102 halts filed as `other` fitted an existing cause. In 22 of them the shim itself had just refused something, so it knew the cause and did not record it.
- 80 asks to a human are logged with zero duration, and 59 hold no sign of an answer.
- Token usage cannot be split between the implementer, the reviewer and the plan loop, so nobody can say what a review or a plan round costs.

Each of these blocks a decision that is waiting: whether the convention review earns its place and where it should run, whether plan rounds converge, and how much approval can be handed to the loop. The maintainer's rule is that a decision lacking a number starts by recording it, so this change comes before any of those.

This passes the rejection test as "makes a stated guarantee enforceable" (a finding's rule-id becomes a recorded fact) and, by the single question, as what lets a team move a phase from `act` to `close` on evidence. It authors no artifact and names no stack command.

## What Changes

- **A review row says what the review found.** When the `convention-review` subagent stops, the host records, beside the verdict it already reads, each finding's rule-id, the path it points at and its one-line statement, plus the count. `gates review record` carries them onto the review row. A `findings` verdict with no cited rule is recorded as uncited and counted as such, never dropped.
- **A plan-review row says what the lens found.** `gates plan record` carries the finding count and each cited `<lens-id> #<n>` onto the `plan-review` row, so they outlive the preflight store. The reports themselves stay where they are.
- **A plan loop's ending is a row.** Every loop ends with one row naming its outcome from a closed set (green, stalled, question, and the two cases the record shows today with no row: budget spent without a stall, and stopped with findings before the budget was used).
- **A refusal is a row.** When a blocking check in the shim exits non-zero (the authored-test lock, a merge step, the approval check, the acceptance check, a discipline check), it appends a row naming the check. A halt recorded straight after takes its cause from that row unless the caller gives another.
- **Two halt causes join the closed set.** `human-step`, for a step the plan or a permission reserves for a person, and `baseline-red`, for a merge target that was already red. Both were filed as `other` because nothing else fitted.
- **An ask records its wait.** The existing `ask` intervention row gains a closing row when the question is answered, carrying the elapsed time. The answer's text is not recorded.
- **A plan's opening and each amendment are rows.** One row each time a plan is submitted for approval (the commit its pull request opens or is updated with), with the plan digest, so the wait for approval and any change between review and approval can be read without git archaeology. An amendment after implementation began may name the row that prompted it.
- **Usage is split by role.** A usage row recorded for a shipped subagent (reviewer, test author, plan reviewer) carries which one it was. It is a row kind of its own, beside the session's `usage` rows, so no reader sums it into the session's spend or the token budget.
- **`gates stats` reports the judged parts.** A new view answers, from rows alone, the questions the evidence reviews asked by hand: review yield by rule-id and what followed each finding; lens yield by lens and by round; how loops ended and how many rounds each used; refusals by check; waits on a human by kind; tokens by role. It discloses the rows it could not use, as the other views do.
- Unchanged: no new row gates anything. Approval, handoff, merge, the attempt budget and the plan loop's round count read none of them.

Not in this change, each for its own later change: a record of bugs that escaped the gates, a mutation gate, any change to the plan loop's exit rule or to where the convention review runs, and the lane ledgers whose rows never reached the merge target.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `review-provenance`: the provenance row and the review row carry each finding's rule-id, path and statement and the finding count, read by the host from the reviewer's reply; a `findings` verdict that cites no rule is recorded as uncited.
- `plan-preflight`: `plan-review` rows carry the finding count and cited lens items; every loop ends with a row naming its outcome from a closed set; a row records the plan's pull request opening; an amendment may name the row that prompted it.
- `escalation-record`: the shim appends a row when a blocking check refuses; a halt takes its cause from the refusal before it; the cause set gains `human-step` and `baseline-red`; an `ask` gains a closing row with its wait.
- `merge-step`: a halted merge leaves the checkout as before except one appended `refusal` row in the change's ledger, written only when the checkout is on the change's branch.
- `token-accounting`: a usage row recorded for a shipped subagent carries its role, and never counts toward the change's spend.
- `gate-economics`: `gates stats` gains a view over these rows, with its `--json` shape and its data-quality disclosure.

## Impact

- `bin/gates`: the review, plan, halt, usage and stats sections; the ledger row fields; every blocking check that exits non-zero.
- `hooks/`: the `SubagentStop` handling that already records review provenance, the `AskUserQuestion` hook, and the usage hook.
- `agents/convention-review.md` and `agents/plan-review.md`: the shape of the lines a finding is reported in, so the host can read them. `commands/propose.md`, `commands/planner.md`, `skills/tdd-apply/SKILL.md` and `agents/tdd-implementer.md`: the two new halt causes and the loop-end row.
- `evals/`: the review cases grade the finding lines.
- Tests: new modules for each row and for the stats view; the provenance and review fixtures gain finding lines.
- Public contract: new ledger fields and row kinds, two new halt causes, a new `gates plan submit` subcommand and new flags, so `tests/contract.json` changes; `docs/stability.md` lists what the contract covers by category, and no category is new. No existing field, exit code or flag changes meaning. This version's readers ignore the new rows in every existing view. An older plugin reading a newer ledger counts the new row kinds as gate runs with no exit code: extra lines in its `gates stats`, never a false failure or a budget change.
- README.md, SETUP.md, AUTOMATION.md, `docs/status.md`.
- Privacy: a finding's one-line statement and a lens item id enter the ledger, which is committed. No prompt text, transcript or human answer does.
