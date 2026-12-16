# Proposal

## Why

`review-verdict-binding` (0.15.0) reads the review subagent's verdict from the `SubagentStop` payload's `last_assistant_message`. On a host where a subagent returns its report through a hand-back tool call (`SubagentHandback`), that field holds the text the subagent wrote *before* the hand-back, not the reply its caller received (#366). So every `review-provenance` row carries no verdict, every review row reads `via: inline`, and `gates review record` tells the implementer to re-dispatch. The implementer follows tdd-apply's rule (re-dispatch once, then halt), and the first reviewed task of every change halts `environment`, though the reply it received ended `verdict: clean` both times. `loop.review: isolated` cannot be used on such a host at all.

This passes the rejection test as "makes a stated guarantee enforceable": the guarantee is that a `via: subagent` row carries the verdict the reviewer returned, and on this host the shim cannot see it. It authors nothing and names no stack command.

## What Changes

- **The shim reads the reply where the host put it.** `gates review provenance` takes the reviewer's reply from the transcript at `agent_transcript_path` when the subagent's last act there is a hand-back tool call carrying a message, and from `last_assistant_message` otherwise, as today. The verdict line is read from that reply by the same rule as before. A transcript it cannot read, or one with no hand-back, changes nothing: the row is written as it is today.
- **"No verdict in my reply" and "no verdict in the host's record" are told apart.** `gates review record`'s stderr note on a provenance row with no verdict now says that the host's record of the stop carried no verdict line; that when the reply the caller received ends with one, the row stands as `via: inline` and the caller continues; and that only a reply with no verdict line is re-dispatched. `skills/tdd-apply/SKILL.md` and `agents/tdd-implementer.md` say the same: the re-dispatch-then-halt rule applies to the reply the implementer received, never to the shim's note.
- **The reviewer puts the verdict line in both places.** `agents/convention-review.md` says that when its reply goes back through a hand-back tool, the hand-back's message ends with the verdict line, and the last plain-text line it writes before the hand-back is the same line.
- Unchanged: the verdict-line grammar, the binding and refusal in `gates review record`, `loop.review`'s two values, and every ledger field.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `review-provenance`: the verdict comes from the reply the subagent returned (the hand-back's message on a host that hands back through a tool); `gates review record`'s no-verdict note distinguishes the host's record from the caller's reply; the reviewer writes its verdict line in the hand-back too; the implementer's re-dispatch rule is about the reply it received.

## Impact

- `bin/gates`: `_review_provenance` (where the reply is read from) and `cmd_review` (the no-verdict note's wording only).
- `agents/convention-review.md`, `agents/tdd-implementer.md`, `skills/tdd-apply/SKILL.md`.
- Tests: new modules driving `gates review provenance` and `hooks/record-review-provenance.sh` with recorded transcripts of both host shapes, and the note's wording; no existing test changes (the shared fixture's transcript has no hand-back, so every current test reads as before).
- README.md, SETUP.md, AUTOMATION.md, `docs/status.md`.
- Public contract: `tests/contract.json` does not change. No subcommand, option, exit code or ledger field is added.
- Out of scope: the second symptom reported on #366 (a provenance row written into the ledger of the dispatcher session's worktree when the reviewer is dispatched by a nested implementer). See design.md, Non-Goals.
