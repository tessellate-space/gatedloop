# Design

## Context

See proposal.md for the motivation. This change amends the archived `review-verdict-binding` design (`openspec/changes/archive/2026-12-10-review-verdict-binding/design.md`), D1, D2, D3 and D5, and the archived `review-provenance` design's D3 (`openspec/changes/archive/2026-12-01-review-provenance/design.md`).

- `_review_provenance` in `bin/gates` reads the `SubagentStop` payload and writes `verdict: _reviewer_verdict(payload["last_assistant_message"])` on the `review-provenance` row. It checks that `agent_transcript_path` is an existing file and never opens it: review-provenance D3 declined to depend on the transcript's format, and review-verdict-binding D1 repeated that.
- On the host in #366 (Claude Code 2.1.346), a subagent's run ends with assistant text, then an assistant `tool_use` named `SubagentHandback` whose `input.message` is the report, then a user `tool_result`. The caller receives the `message`. The payload's `last_assistant_message` is the text before the call. The transcript is JSON Lines; an assistant line is `{"type": "assistant", "message": {"role": "assistant", "content": [<block>, …]}, …}`, where a block is `{"type": "text", "text": …}`, `{"type": "thinking", …}` or `{"type": "tool_use", "name": …, "input": {…}}`.
- The issue's follow-up comment records that asking the reviewer to also end its plain text with the verdict line did not help: `last_assistant_message` did not carry it either way. So a prompt-only fix does not work on this host, and the shim must read the hand-back.
- `cmd_review`'s note on a no-verdict provenance row ends "re-dispatch the review to get one". tdd-apply 5f and `agents/tdd-implementer.md` say a reply with no verdict line is re-dispatched once, then halted. An implementer that read the shim's note as "your reply had no verdict" halted the first reviewed task of every change.

## Goals / Non-Goals

**Goals:**

- On a host that hands back through a tool, a provenance row carries the verdict of the reply the caller received.
- On every other host, a provenance row reads exactly as it does in 0.15.0.
- An implementer whose reply had a verdict line never halts because the host's record lacked one.

**Non-Goals:**

- **The second symptom on #366** (a reviewer dispatched by a nested implementer writes its provenance row into the ledger of the dispatcher session's worktree, because the payload's `cwd` is the top-level session's). Its cause is not confirmed: whether the subagent transcript's own `cwd` field names the lane's worktree on that host is unverified, and no recorded transcript of that shape is at hand. It changes which ledger a row lands in, not which verdict it carries, and its fix (read the worktree from the transcript, or have the dispatch name it) is a separate decision with its own fixtures. It is left for its own issue. Until it is fixed, a nested dispatch on that host still reads `via: inline` after this change, and D3 keeps that from halting the loop.
- Tamper-proofing, as in review-verdict-binding's Non-Goals. A forged transcript was already out of scope; reading it adds no new forgery the old design did not allow.
- A new ledger field naming where the verdict came from. The row's `transcript` already names the file it was read from.
- Evals. The two review evals grade the session's relayed reply, which this change does not alter.

## Decisions

**D1. The reply is the last hand-back call's message, when nothing follows it.** `_review_provenance` reads the transcript at `agent_transcript_path` and walks every assistant line's `content` blocks in order. A `text` block with non-whitespace text sets "the reply is text"; a `tool_use` block whose `name` is in `REVIEW_HANDBACK_TOOLS = ("SubagentHandback",)` and whose `input.message` is a string sets "the reply is that message". Other blocks (`thinking`, other tools) change nothing. If the walk ends on a hand-back, its message is the reply; otherwise the reply is `last_assistant_message`, as today. The verdict is then `_reviewer_verdict(reply)`, unchanged. So a hand-back with no verdict line gives `None` even when the earlier text had one: the caller saw the hand-back, and a verdict it did not see is not the one to bind to. Text written after a hand-back is the reply, because on a host that lets a run continue after a hand-back the payload's text is the newer word.

Alternatives considered: (a) read the transcript only when `last_assistant_message` has no verdict line, as the issue's first ask words it. Rejected: when the earlier text and the hand-back disagree, the shim would bind to a verdict the caller never received, and `gates review record` would then refuse the caller's honest record of what it did receive as a contradiction. (b) Take the last `tool_result` of the hand-back (`toolUseResult`). Rejected: it holds the host's acknowledgement ("Report delivered to your caller."), not the report. (c) Accept any tool call carrying an `input.message`. Rejected: too loose; a reviewer's `Bash` or `Read` input is never its reply. The tool-name tuple is one line to extend when another host names its hand-back differently.

**D2. Read tolerantly; a failure is the old behaviour.** The transcript is read whole and decoded as strict UTF-8; an `OSError` or `UnicodeDecodeError` leaves the reply as `last_assistant_message`. A line that is empty or not a JSON object, an assistant line whose `message.content` is not a list, and a block that is not a dict are skipped. No transcript condition refuses the row or changes the exit: the refusals of review-provenance D3 are unchanged, and the only cost of a transcript the shim cannot read is the 0.15.0 over-report (`inline`), never an under-report. This revises review-provenance D3's "reading the transcript's contents is not attempted": the format is still not a documented contract, so the shim depends on as little of it as it can (the line's `type`, `message.content`, a block's `type`, `text`, `name` and `input.message`) and treats anything else as absent. The read is whole-file because a reviewer's transcript is small (under ~10 tool calls by design); no streaming is added.

**D3. The no-verdict note names whose record is missing, and what to do in each case.** `cmd_review`'s stderr line for a provenance row with no verdict becomes:

> gatedloop: the review subagent which stopped on tree `<tree>` returned no verdict the host recorded (its stop record has no verdict line), so this row is via: inline. If the reply you received ends with a verdict line, that is the verdict to record, and you recorded it: continue. If the reply you received has none, re-dispatch the review once; a second reply with none is a halt.

The quoted substrings tests assert are `returned no verdict` (kept from 0.15.0, so `tests/test_review_verdict_binding.py` and `tests/test_merge_review_isolated.py` pass unchanged), `re-dispatch` (kept), `the reply you received` and `continue` (new). Exit code, stdout, the row and the marker are unchanged. Alternative considered: a flag on `gates review record` (`--reply-had-verdict`) so the shim can answer differently. Rejected: it adds a public option whose only effect is a stderr sentence, and the caller's word is not evidence either way; the row says `inline` in both cases, which is the honest record.

**D4. The prompts split the two cases.** `skills/tdd-apply/SKILL.md` (5f's record bullet and 4b step 2) and `agents/tdd-implementer.md` (the review bullet) say: the re-dispatch-then-halt rule is about the reply you received. When it ends with a verdict line, record that verdict; if `gates review record` then notes that the subagent returned no verdict the host recorded, the row stands as `via: inline` and you continue, with no re-dispatch and no halt. Under `loop.review: isolated` that inline row cannot satisfy the commit hooks, so the ticking commit is refused; that refusal is the existing `review-at-commit` halt row of the implementer's halt table, widened to name this cause, with detail `review-at-commit <N.M>: host recorded no verdict`. With D1 in place this is the residue for a host whose hand-back shape the shim does not read, not the common case.

**D5. The reviewer writes the line in the hand-back and before it.** `agents/convention-review.md`'s Output section says: when the reply goes back through a hand-back tool call, the hand-back's message is the reply, and it ends with the verdict line; the last plain-text line written before the hand-back is that same line. The second half costs nothing and serves a host whose `last_assistant_message` is the pre-hand-back text (the shape D1's fallback reads). The prompt names no host tool: it says "a hand-back tool", so it stays correct on a host that names it otherwise. The issue's follow-up shows this alone does not fix #366; it is the agent's half of the same promise, which the shim reads first from the hand-back.

**D6. Fixtures are recorded shapes, not real transcripts.** A new `tests/_handback_fixture.py` holds two transcripts as JSON Lines text, written to a file by the test: the hand-back host's shape (assistant text with no verdict line, an assistant `SubagentHandback` `tool_use` whose message ends with a verdict line, a user `tool_result` whose `toolUseResult.message` is the host's acknowledgement) and the text host's shape (assistant text ending with the verdict line, no hand-back). Each carries the keys D2 reads plus enough of the host's surrounding keys (`parentUuid`, `isSidechain`, `agentId`, `uuid`, `timestamp`, a `thinking` block) that a reader keyed on anything else would show it; no line is copied from a real session. Tests drive both `gates review provenance` and `hooks/record-review-provenance.sh` with them; no model runs.

## Risks / Trade-offs

- [The host renames its hand-back tool or moves the message] → D2 reads nothing and the row is `inline`, the 0.15.0 over-report; D3/D4 keep that from halting the loop. Extending `REVIEW_HANDBACK_TOOLS` is a one-line fix with a fixture.
- [A reviewer hands back twice] → the last call wins (D1), the one the caller saw last.
- [An implementer records a verdict its reply did not carry, and the shim cannot tell] → the row reads `via: inline`, as any caller-supplied verdict did in 0.15.0 with no provenance; `loop.review: isolated` still refuses it at commit and merge.
- [A large transcript] → whole-file read; reviewer transcripts are small, and a read error falls back (D2).

## Migration Plan

No data migration. Rows written by 0.15.0 keep their `verdict: null`; a review recorded against one reads `inline` with the new note, and an implementer whose reply had a verdict continues (D4). Rollback is reverting the change.
