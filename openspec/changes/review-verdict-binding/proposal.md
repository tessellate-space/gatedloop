# Proposal

## Why

`review-provenance` made `via: subagent` mean "the host recorded the `convention-review` subagent stopping on this tree". It does not mean "this verdict is the one that subagent returned". In #309 the review subagent could not run `git diff`, returned no verdict, and the implementer read the diff itself and recorded `clean`. The row read `via: subagent`, so `loop.review: isolated` would have accepted a self-judged review as isolated, and the prompts' rule (record the verdict the review returned) was broken with nothing to show it.

This passes the rejection test as "makes a stated guarantee enforceable": the guarantee is that a recorded verdict is the reviewer's. It authors nothing and names no stack command.

## What Changes

- **The reviewer ends with a verdict line.** `agents/convention-review.md` ends every reply that completed its review with one last line, `verdict: clean` or `verdict: findings`. A review that could not complete says what failed and gives no verdict line.
- **The host records that verdict.** The `review-provenance` row, written by the existing `SubagentStop` hook, also carries the verdict read from the last line of the host's `last_assistant_message` (`clean`, `findings`, or none). The row uses the existing `verdict` ledger field.
- **`gates review record` binds to it.** It reads the latest provenance row for the tree it stamps. A verdict that matches is `via: subagent`. A provenance row with no verdict means the verdict being recorded is the caller's own, so the row is `via: inline` and the shim says why on stderr. A verdict that contradicts the subagent's (recording `clean` when it returned `findings`, or the reverse) is refused: exit 1, no row, no marker.
- **The implementer never judges in the review's place.** `skills/tdd-apply/SKILL.md` and `agents/tdd-implementer.md`: record exactly the verdict the reply's last line names. A reply with no verdict line is re-dispatched once on the same staged tree; a second reply with none is a halt (`environment`, the reply's last line quoted). The inline fallback stays for a host without nested subagents and is never a stand-in for a subagent that ran and gave no verdict.
- **The review evals grade the verdict line.** The two review cases under `evals/` each gain a grader for the line.
- Unchanged: review still never blocks a commit, `via` keeps its two values, and `loop.review: isolated` keeps its rule. It now reads an honest `via`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `review-provenance`: the provenance row carries the reviewer's verdict, `gates review record` stamps `via: subagent` only on a matching verdict and refuses a contradicting one, the reviewer ends with a verdict line, and the implementer re-dispatches, then halts, on a review that returned none.

## Impact

- `bin/gates`: `_review_provenance` (the verdict from `last_assistant_message`) and `cmd_review` (the join on verdict, the refusal).
- `agents/convention-review.md`, `agents/tdd-implementer.md`, `skills/tdd-apply/SKILL.md`.
- `evals/review-clean-diff/case.yaml`, `evals/review-cites-stack-agnostic-prompts/case.yaml`.
- Tests: `tests/_provenance_fixture.py` (its payload carries a verdict), `tests/test_review_via.py` (a `findings` record now needs a `findings` provenance), `tests/_review_at_commit_fixture.py` (its subagent's payload carries the verdict it records), and new test modules.
- README.md, SETUP.md, AUTOMATION.md, `docs/status.md`.
- Public contract: `tests/contract.json` does not change. No subcommand, option, exit code or ledger field is added; `verdict` is already a ledger field and is now also set on `review-provenance` rows. `gates review record` gains a refusal (exit 1) that it did not have, which is a behaviour change in a public command.
- Related, divided with #297: see design.md D6.
