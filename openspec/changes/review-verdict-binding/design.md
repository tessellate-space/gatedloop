# Design

## Context

See proposal.md for the motivation. This change amends the archived `review-provenance` design (`openspec/changes/archive/2026-12-01-review-provenance/design.md`); its D1 to D3 are the parts it touches.

- `gates review provenance` (`_review_provenance` in `bin/gates`) reads the host's `SubagentStop` payload on stdin and appends a `review-provenance` row: `agent_id`, `transcript`, `tree`. It ignores the payload's `last_assistant_message`, which the host sends with every `SubagentStop` (review-provenance design, Context).
- `cmd_review` stamps `via: subagent` when any `review-provenance` row has the tree it is about to stamp, whatever the recorded verdict is. That is the hole in #309: provenance proves a reviewer stopped on the tree, and the caller supplies the verdict.
- `verdict` is already a ledger field (`LEDGER_ROW_FIELDS`, `tests/contract.json`'s `ledger_fields`), set on `plan-review` rows and `None` on `review-provenance` rows today.
- `agents/convention-review.md` ends with a free-form list of findings or a one-sentence "clean". Nothing in its reply is machine-readable.

## Goals / Non-Goals

**Goals:**

- A `review` row reads `via: subagent` only when the verdict it records is the verdict the subagent returned.
- A verdict that contradicts the subagent's is never recorded.
- A review that returned no verdict is never judged by the implementer, and when it is anyway, the row says `inline`.

**Non-Goals:**

- Tamper-proofing. A caller with a shell can still append a row by hand, or dispatch the reviewer with a prompt that dictates its last line; the transcript the row names records that prompt. `docs/candidates.md` ("A tamper-evident ledger") owns the rest, as in review-provenance.
- The plan loop. `/gatedloop:propose` records the preflight's authored-set review with `gates plan record`, and those rows never gate (plan-preflight). It keeps its wording.
- Requiring a review row at commit. That is #297's (D6).
- An implementer eval for the re-dispatch-then-halt rule (D7).

## Decisions

**D1. The reviewer's verdict is its reply's last line.** `agents/convention-review.md` ends every completed review with exactly one last line, `verdict: clean` or `verdict: findings`. `findings` when the reply holds at least one hard-rule violation (a must-fix); `clean` otherwise, consistency nits alone included, since the agent already marks nits optional. In authored-set mode, which has no hard/nit split, any finding cited against a test and any plan question for the caller makes it `findings`, a reply holding only plan questions included, so 4b step 2 never records `clean` over an open question; a reply with neither is `clean`. A review that could not complete its steps (a command failed or was denied, a rules-doc could not be read) says what failed and writes no verdict line: a partial review gives no verdict. The last line, because the host's `SubagentStop` payload carries the final message as `last_assistant_message`, a documented field, and the shim can read it without reading the transcript (whose format review-provenance D3 declined to depend on). Alternatives considered: the reviewer runs `gates review record` itself. Rejected: its `Bash` allowlist denies it, and a receipt the reviewer writes with a shell is the thing review-provenance moved away from. Parsing the transcript: rejected, as in review-provenance D3.

**D2. The shim reads the line strictly.** `gates review provenance` takes the last non-empty line of `last_assistant_message` (a line is empty when nothing is left after stripping whitespace), trims whitespace, removes one trailing `.`, then strips any run of `*`, `_` or `` ` `` at either end, then removes one trailing `.` again and trims whitespace (so `**verdict: clean**.` and `**Verdict: clean.**` both match), and matches the rest case-insensitively against `verdict: clean` or `verdict: findings` (zero or more whitespace after the colon and none before it, so `verdict:clean` matches and `verdict : clean` does not). A match sets the row's `verdict` to `clean` or `findings`; anything else, or no `last_assistant_message` at all, sets it to `None`. An earlier line that says `verdict: clean` does not count. A missing or unreadable message is not a refusal: the row still records that the subagent stopped on the tree, which is what review-provenance D1 promises, and the missing verdict is what D3 acts on. The row reuses the existing `verdict` field, so `LEDGER_ROW_FIELDS`, the row version and `tests/contract.json` do not change.

**D3. `gates review record` binds to the latest provenance row for its tree.** It takes the last `review-provenance` row in the change's ledger whose `tree` equals the tree it is about to stamp (a re-dispatched review on the same tree supersedes the first). Then:

- no such row: `via: inline`, as today;
- the row's `verdict` equals the verdict being recorded: `via: subagent`;
- the row's `verdict` is `None`: `via: inline`, and stderr says that the subagent which stopped on this tree `returned no verdict`, so the verdict recorded is the caller's own, and to `re-dispatch` the review (the two quoted substrings are what tests assert);
- the row's `verdict` is the other value: refused, exit 1, no row and no marker, with the refusal on stderr naming the tree, the subagent's verdict and its `agent_id`, and nothing on stdout.

The two failure cases differ on purpose. A contradiction is a false statement about the reviewer, so it is refused outright. A missing verdict is refused nothing: a refusal would leave no row at all, and since review never gates a commit, the review would vanish from the ledger. An `inline` row stays visible to the merge's inline count and to `loop.review: isolated`, which is the honest record of what happened. Alternative considered: refuse both. Rejected for that reason.

**D4. Migration.** A provenance row written by 0.14.0 has `verdict: None`, so a review recorded under this change against one reads `inline`. That happens only when a session upgrades between a reviewer's stop and the record of its verdict; the remedy is re-running the review, the same remedy review-provenance D6 gives for legacy rows. The other direction needs no migration: 0.14.0's `cmd_review` matches provenance rows on `gate` and `tree` only, so a 0.14.0 shim reading a ledger with verdict-bearing provenance rows behaves as before. Task 1.2 checks this against `git show v0.14.0:bin/gates` rather than assuming it.

**D5. The implementer re-dispatches once, then halts.** `skills/tdd-apply/SKILL.md` (5f and 4b step 2) and `agents/tdd-implementer.md`: record exactly the verdict the reply's last line names, never one the implementer reads from the findings. A reply with no verdict line is re-dispatched once, with nothing staged in between, so its stop joins the same tree. A second reply with no verdict line is a halt: `gates halt record environment --task <N.M> --detail 'convention review returned no verdict twice: "<the second reply's last line>"'` (the second reply's last line, in double quotes), with `environment` because the observed cause is a reviewer that could not run its commands, and a new row in the implementer's halt table. Inside that single-quoted `--detail`, each `'` in the quoted line is written as `'\''` (close the quote, an escaped quote, reopen), so the line reaches the ledger unchanged. The inline fallback stays for a host with no nested subagents and the prompts say it is never a stand-in for a subagent that ran and gave no verdict. A shim refusal (D3) is answered by recording the verdict the subagent returned. The authored-set review in 4b step 2 follows the same rule, with two specifics: its halt takes no `--task`, as that step's other halts are recorded before any task starts; and the no-verdict re-dispatch is not one of the step's two review rounds. It applies within a round, on that round's staged tree, so a round whose reply has no verdict is re-dispatched once before the round's verdict is known.

**D6. Division with #297.** #297 item 4 asks whether the commit hook should refuse a task commit with no clean review row for its tree, and a separate plan handles it. This change touches no hook script and no commit gate: it edits `_review_provenance` and `cmd_review` in `bin/gates`, the three prompts, two eval cases and the docs. The two compose. If #297 makes a commit require a clean review row for the staged tree, a contradiction refused here leaves no clean row, so the commit is refused too. An `inline` row written after a no-verdict review would satisfy a rule that asks only for a clean row; whether the commit should also ask for `via: subagent` is #297's decision (the same trade-off `loop.review: isolated` makes at merge, opt-in). If both plans edit `cmd_review`, the second to merge rebases on the first; neither depends on the other.

**D7. Evals: grade the reviewer's half now, defer the implementer's.** The two review cases (`review-clean-diff`, `review-cites-stack-agnostic-prompts`) each gain a `regex` grader on `last_message` for the matching verdict line. Their prompts ask the session to relay the agent's *verdict* verbatim, which a session may read as the findings sentence alone, so each prompt changes to relay the whole reply verbatim, its last line included. The clean case's existing `reports-no-finding` grader (no `path:line —` anywhere in `last_message`) stays exactly as it is: relaying the whole reply means a nit on the clean fixture now reaches that grader, and that is intended. The case's description already promises "no file:line finding", and the fixture is a clean diff with nothing to nit, so a nit there is a false finding and fails the case even though D1 would read the reply as `verdict: clean`. Each grader's pattern is exact and carries no `flags` key: it is anchored at the end of the message (`$` without the `m` flag) and spells each letter as a two-case class, so it is case-insensitive by itself. The pattern then means the same to the harness's JavaScript `RegExp` and to the Python test that checks it, with nothing left to whether the runner honours a flag. Graders added to existing cases cost no extra runs. The implementer's half (re-dispatch, then halt) needs a fixture in which the reviewer alone cannot run its commands while the implementer's `git` works. The harness loads no project settings and runs the plugin's hooks for every agent, so no fixture in `evals/_fixture/scaffold.sh` does that today. The case is recorded in `docs/candidates.md` with that reason, rather than built on a fixture that breaks the whole run and grades as `HARNESS`.

## Risks / Trade-offs

- [A host sends no `last_assistant_message`, or a different shape] → every provenance row has no verdict and every review reads `inline`: an over-report, never an under-report. Under the default `loop.review: recorded` that is a count at merge; under `isolated` the merge refuses, and SETUP.md says why. Tests feed the payload as review-provenance's fixture does.
- [The reviewer forgets the line] → the implementer re-dispatches, then halts. The two review evals grade the line, so a prompt edit that drops it fails them.
- [The reviewer writes the line inside a code block or with emphasis] → D2 strips emphasis and backticks at the ends of the line. A line wrapped in a fenced block is not the last line (the fence is), so it reads as none and the review is re-dispatched. The agent's prompt says the line is plain text and last.
- [Nits alone read `clean`] → this matches the agent's own "optional" label for nits. A project that wants nits fixed writes them as rules.

## Migration Plan

No data migration (D4). Rollback is reverting the change: the `verdict` on provenance rows is then ignored again.
