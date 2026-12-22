# Candidates

Ideas that passed the rejection test but are deliberately not scheduled. Recorded so
they are not re-derived from scratch, and so the reason for waiting is on the record
alongside the reason for wanting them.

An entry here is **not** a commitment. Promoting one means opening a change and
re-applying the rejection test with whatever has changed since.

---

## `gates audit` — score a project's loop coverage

**What.** Report, per SDLC phase, how far the project's own tooling reaches on the
0–4 rung scale (`none` / `advise` / `observe` / `act` / `close`), and for every phase
sitting at `act`, name the specific verdict that would close it.

**Why it is a good fit.** It is the *climb* job in `reposition-gatedloop` D3 made
measurable. gatedloop already holds everything the report needs: `.gates.yaml` says
which gates exist and which surfaces they cover, the ledger records whether they
actually run, and the rung scale is already the vocabulary the docs use. The output
is the diagnosis an existing hand-written coverage audit produced against the same
scale — *"held at rung 3 by missing oracles, not missing tools"* — which is exactly
the sentence an adopter needs in order to know what to build next.

**Against the rejection test.** Authors no artifact. Names no stack command. Does not
itself move a phase from `act` to `close` — but it tells a team which phase to move
and what the missing oracle is, which is the fourth question answered squarely.

**Why not now.** Three reasons, in order of weight:

1. **It measures things that do not exist yet.** Half the interesting signal is
   run history, and the durable ledger arrives with `harden-unattended-loop`.
   (`escalation-outcomes` now supplies that half: `gates stats --outcomes` reports
   what stopped each run — halts by cause, interventions by kind — from the ledger.
   It measures throughput, not coverage, so this entry is not promoted by it.)
2. **Scoring needs more than one workflow to be worth anything.** With a single
   loop shape an audit has one axis, the same objection that defers benchmarking in
   `workflow-packs`. Packs are a prerequisite, not a competitor.
3. **A scoring rubric is opinion until it is calibrated.** Publishing rung
   assignments a team disagrees with damages the frame the docs are about to adopt.
   Better to run it by hand against real projects a few more times first.

**Promote when.** The ledger is landing real run records, at least two workflows are
in use, and the rung assignments have been applied by hand to two or three projects
without argument about the scoring.

---

## `gates doctor` — diagnose an invisible install

**What.** A diagnostic command that checks whether gatedloop is actually reachable
in the current session — plugin installed under the active config profile,
commands/skills registered, session-brief hook wired — and says which of those is
missing when the answer is no.

**Why it is a good fit.** Claude Code supports multiple config profiles via
`CLAUDE_CONFIG_DIR`, and a plugin installed under one profile is completely
invisible under another: no commands, no skills, no session brief, no error.
Diagnosing that took a full round trip during the 2026-08-19 field run (see
`docs/review-2026-08-18.md` §"Field run — 2026-08-19"). It is F5's "probe, don't
assume" applied to gatedloop's own reachability, not just the OpenSpec contract.

**Against the rejection test.** Authors no artifact. Names no stack command (it
probes Claude Code's own install state, not a project's). Makes an implicit,
currently-unstated guarantee ("if it's installed, you'll know") checkable — the
third question, squarely.

**Why not now.** It is a diagnostic surface with no home yet. `reposition-gatedloop`
D3 already assigns "climb" jobs — onboarding, `gates-init`, workflow packs — a
place to live; a standalone doctor command would duplicate that home rather than
use it. It belongs bundled with the bootstrapper/doctor change once `streamline-onboarding`
(or its successor) opens one, not standing alone before that change exists.

**Promote when.** `streamline-onboarding` (or whatever change owns the
bootstrapper) is proposed — fold this in as one of its checks rather than opening
a separate change for it.

---

## Protect locally-edited generated OpenSpec assets from `openspec init`

**What.** Some way to stop an adopter from silently losing hand-edits to generated
OpenSpec files the next time `openspec init --tools claude` runs.

**Why it is a good fit.** Confirmed in the field: re-running `openspec init
--tools claude` against a real project overwrote three locally-edited generated
files (203 insertions, 91 deletions) with no prompt beyond a warning, recoverable
only because the tree was clean first (see `docs/review-2026-08-18.md` §"Field
run — 2026-08-19", FR4). Silent data loss on a routine re-run is exactly the kind
of stated-but-unenforced guarantee ("your edits are safe") the rejection test's
third question is for.

**Against the rejection test.** It falls on the **"ours"** side by that third
question — but the mechanism available today is guidance, not enforcement: the
overwrite is upstream OpenSpec's `init` doing exactly what it's documented to do,
so a code-level guard would mean gatedloop shimming another tool's command, which
is the second question's "not ours." The honest move today is the guidance form
of the guarantee — tell adopters to fork a schema instead of editing a generated
file (`openspec schema fork <source> <name>`) — which `streamline-onboarding`
should say plainly per FR4.

**Why not now.** The mechanism is upstream's, so the honest first move is
guidance (fork, don't edit), not code. A gatedloop-side safeguard only becomes
defensible if guidance proves insufficient in practice.

**Promote when.** Guidance alone (in `streamline-onboarding`) turns out not to be
enough — adopters keep losing edits despite being told to fork — at which point
revisit whether a pre-`init` guard is defensible as enforcement rather than a
stack-command binding.

---

## Per-task model tiering, with escalation

**What.** Let a task list name a cheaper model for the tasks that don't need
`tdd-implementer`'s full Sonnet judgment (a mechanical rename across N files, a
docs-only task with no oracle), with escalation back to the default tier when a
task turns out to need more than the cheap tier can give it — the second half of
#4, deferred out of `solo-approval-mode` by its own proposal.

**Why it is a good fit.** `solo-approval-mode` already makes "spawn the
implementer" the discoverable default action for an approved, unimplemented
change (design D4) — it gets a team to the point of running the loop
unattended faster. Per-task tiering is the next rung on the same ladder: once
spawning the implementer is routine, the next question is whether every task in
that change needs the same tier of model, and #4's escalation half is what
keeps a cheap-tier task from silently producing worse output when it turns out
to be harder than it looked.

**Against the rejection test.** Does it author an artifact? No — `tasks.md` is
already authored by the schema; this only reads it. Does it know a stack
command? No — model selection is a loop concern, not a project binding. Does it
make a stated guarantee enforceable? Partially — "cheap tasks get a cheap
model" is not a guarantee `tdd-implementer` states today, so there is nothing
yet to enforce; this candidate would be creating the guarantee, not closing a
gap in an existing one. Does it get a team running faster? Yes, plausibly —
cost and latency per change, not correctness.

**Why not now.** Two reasons:

1. **Escalation needs a working failure signal first.** "The cheap tier turns
   out to need more" has no cheap, reliable detector today — a wrong guess
   either produces a worse commit (caught by `ci`/convention-review, but late)
   or stalls (ambiguous halt, indistinguishable from a hard task on any tier).
   Building tiering before escalation would ship the easy half and leave the
   half that actually protects quality for later, backwards from how every
   other gate in this repo has been built (oracle first).
2. **No calibration data yet.** Which tasks are "mechanical enough" for a
   cheaper tier is an empirical question this repo hasn't measured against a
   real task list. Guessing a heuristic now risks encoding a wrong one that a
   later change has to unwind.

**Promote when.** `tdd-implementer` (or a sibling) has run unattended on enough
real changes that a task-shape heuristic (file count touched, presence of an
oracle, docs-only vs. code) can be proposed with evidence instead of a guess,
and an escalation signal — even a crude one, like a second failed gate attempt
— exists to fall back on.

---

## Task batching — fewer, larger commits per change

**What.** Let a task list group several adjacent tasks into one gate-and-commit
cycle, running `ci`/convention review once for the batch instead of once per task —
field issue #13's third cost-reduction suggestion, alongside the inline-review fix
and the scoped-gate fix `scale-gate-cost` already ships.

**Why it is a good fit, on paper.** It would cut wall time further: #13 measured
2–4 minutes of gate time per task, 2+ runs per task, 8–17 tasks per change — batching
N tasks into one gate-and-commit would divide that by roughly N.

**Against the rejection test.** Does it author an artifact? No — task granularity is
already authored by the OpenSpec schema (axis B), not gatedloop. Does it know a stack
command? No. Does it make a stated guarantee enforceable? No — if anything it
*weakens* one: `agents/tdd-implementer.md` §2's guarantee is **done ⟺ committed**, a
task's `[x]` flip lands in the same commit as its code, and batching several tasks'
flips into one commit blurs which specific task a given diff hunk belongs to,
degrading resumability's precision (a halt mid-batch can no longer point at "the
first `[ ]`" as cleanly as one task, one commit does today). Does it get a team
running faster? Plausibly, but the same win already shrank once the other two
`scale-gate-cost` changes landed: scoped `ci`/`unit` already cuts the per-task gate
run to what the task actually touched, and delegated review already keeps rules
prose and diff text out of the loop's own context. Batching's *remaining* marginal
benefit — fewer subagent spawns, fewer marker/ledger round-trips — is real but
smaller than it was when #13 was filed, against a real cost to the resumability
invariant this repo has built four other things (markers, the durable ledger, task
baselines, the `Stop` hook) specifically to make trustworthy.

**Why not now.** Two reasons, in order of weight:

1. **It blurs done ⟺ committed.** `scale-gate-cost` and everything before it treats
   "one task, one commit" as load-bearing — the `Stop` hook's continuation check, the
   reflog audit's taint join, and a halted run's own resumption all key off "the
   first unchecked task, at a clean tree boundary" being unambiguous. A batch changes
   what "boundary" means mid-flight, and that redefinition deserves its own design
   pass, not a rider on a cost-cutting change already shipping two other mechanisms.
2. **Task granularity is axis B's, not this repo's, to change unilaterally.** How
   many tasks a change has, and how finely they're split, is decided when the schema
   authors `tasks.md` (OpenSpec's job). A batching *mechanism* in the loop is fine to
   build, but it should be driven by something the schema states (e.g. a task grouped
   under one heading, or an explicit `batch:` marker) rather than a heuristic the loop
   invents on its own — and no schema states that today.

**Promote when.** A schema (upstream or one of the two gatedloop authors,
`bugfix`/`architecture`) states task grouping explicitly, AND the shrinking-benefit
argument above no longer holds — e.g. field data after `scale-gate-cost` ships shows
per-task gate/review cost is still the dominant driver even with scoping and
delegation in place, not batching's absence.

---

## Standing guardrail gate slots — `perf`, `a11y`, `security`, `design-system`

**What.** Four more optional, stack-blind gate names in the contract, each attachable
to surfaces and blocking when declared; onboarding asks about each category and
records a decline as `declined` rather than leaving it silently absent; the acceptance
brief lists their verdicts; `gates stats` counts the regressions they caught. Field
issue #30.

**Why it is a good fit.** The mechanism already exists — surfaces select rules and
live-checks from the changed files, deterministically, on every commit — and it is
category-agnostic. What is missing is only that these four categories are never
*offered*: they appear in no template, no onboarding question and no SETUP section, so
an adopter gets them only by thinking of them unprompted. Naming the slots turns "you
could bind a performance budget" into a question the plugin asks.

**Against the rejection test.** Authors no artifact. Names no stack command — the
slot is a name, the adopter binds it. Does it make a stated guarantee enforceable?
Partly: a declared slot is blocking, which is more than a convention rule an LLM reads.
Does it get a team running faster? Yes, in the way onboarding does — by asking the
question. It passes.

**Why not now.** Two reasons:

1. **No field pressure yet.** No trial repo has asked for a named slot; every adopter
   who wanted a budget folded it into `ci` or a surface's `live-check`, which already
   works. A slot's value is the *conversation* at onboarding, and that conversation is
   worth having once the loop's own metric (`gates stats --outcomes`,
   `escalation-outcomes`) can show what a missing guardrail cost.
2. **The onboarding half is the real work, and onboarding is mid-flight.** Adding four
   names to the contract is a schema edit. Asking about them well — detecting likely
   existing commands, recording a decline, not turning `gates-init` into a
   questionnaire — is design work on a surface `workflow-packs` is also reshaping.
   Land that first so the questions are asked once, in one flow.

**Promote when.** `workflow-packs` has landed and a trial repo has either asked for a
named guardrail or shipped a regression that a declared perf/a11y/security gate would
have caught — at which point the slot has a motivating incident, not just a category.

## Split this repository's over-long requirements

**What.** OpenSpec 1.14.1 limits a requirement to 500 characters under `--strict`.
16 of this repository's 19 specs fail that check, 55 requirements in all. Split each
into requirements short enough to pass.

**Why it is a good fit.** Strict validation is the cheapest check that a spec stays
readable, and a repository that ships a loop should pass its own strictest check.

**Why not now.** It is repo-internal: adopters never validate gatedloop's specs, and
the loop runs non-strict validation. It is also large spec-authoring work that should
be its own reviewed change, not a side effect of a compatibility patch
(`openspec-1-14-compat`, design D7).

**Promote when.** A release is otherwise quiet, or CI starts running `--strict`.

## Read archived changes through `openspec list --archived --json`

**What.** Use `openspec list --archived --json` for archive lookups
(`scripts/release status`, `epic-linkage`), instead of reading
`openspec/changes/archive/` directly.

**Why it is a good fit.** It follows OpenSpec's own resolution of where a change
lives (stores, planning homes) rather than assuming a path.

**Why not now.** The direct read works on every OpenSpec version, and the flag would
raise the minimum version gatedloop needs. Waiting keeps that minimum where it is.

**Promote when.** gatedloop raises its minimum OpenSpec version for another reason, or
an adopter's archive lives somewhere the direct read cannot see.

## Requirement names from `openspec show --json`, and `openspec version --check --json` in doctor

**What.** Two small uses of OpenSpec 1.14 output:
- the acceptance brief takes requirement names from `openspec show --json` rather
  than parsing spec headings;
- `gates doctor` reports "an OpenSpec update is available" from
  `openspec version --check --json`.

**Why it is a good fit.** Both read a fact from the tool that owns it instead of
re-deriving it.

**Why not now.** Both are useful, but neither is needed now: the heading parse works,
and doctor already warns when the installed version differs from the tested one.

**Promote when.** The brief's heading parse breaks on a real spec, or adopters ask
doctor to say when an update is out.

## A tamper-evident ledger

**What.** Chain each ledger row to the previous one with a hash, and let `gates marker
publish` carry the chain head, so a row edited or removed after the fact is detectable
at the merge and at the forge. Seen in the 2026-10-22 survey as signed, offline-verifiable
tool-call receipts in a governance plugin.

**Why it is a good fit.** The merge gate, the outcomes view and the attested approvals
all trust `.gatedloop/runs/*.jsonl`, a tracked plain-text file any agent can edit.
Publishing the chain head as a status would let the forge refuse a rewritten history
the same way it refuses an unpublished tree.

**Against the rejection test.** Authors nothing, names no stack command, makes a
stated guarantee (the ledger is the record) enforceable.

**Why not now.** The agent that can edit the ledger can also recompute the chain;
the guarantee only holds once the chain head leaves the machine, which is pull-request
mode only. Wait for a second host or a second adopter in pull-request mode to ask.

**Promote when.** An outcomes report is disputed, or a tainted change is found with
its taint row missing.

## `gates task revert <N.M>`

**What.** Revert one task's atomic commit (code, checkbox and ledger row together) and
record a `revert` row, so a rejected increment can be unwound at task granularity.
Seen in the survey as a per-task revert in a context-driven workflow tool.

**Why it is a good fit.** Done ⟺ committed makes a task's commit a clean unit to
revert; nothing else in the loop can undo a task without a human `git revert` that
leaves the checkbox and the ledger inconsistent.

**Against the rejection test.** Authors nothing, names no stack command, moves a human
turn (undoing a task) into the loop's own vocabulary.

**Why not now.** No halt cause or acceptance verdict asks for it yet; a rejected
acceptance today restarts the change. Promote when a `reject` with a named task
becomes a recorded pattern in `gates stats --outcomes`.

---

## Judging a plan before approval (was: pair with an upstream design reviewer)

**What this entry was.** It proposed pairing gatedloop with an upstream design reviewer
(Google's elephant-goldfish-model): a SETUP section pointing at that tool before
`/gatedloop:propose`, record-only plan-review evidence beside the approval, and the
loop's `weak-spec` and `oracle-conflict` halts fed back into design review. It held
that judging a design was "not ours", and waited for someone to run the two together.

**The revised boundary.** Judging a plan before it is approved is now ours, because it
moves the planning phase from `act` to `close` (the rejection test's single question).
Until then gatedloop closed implementation, and planning ended at "a human read it".
The evidence is #168, an adopter's report under 0.11.1: most of its plan PRs over two
days were amendments made after approval, because of handoff
refusals, failed test-quality reviews, plans wrong about the code, a task order that
deadlocked, and plans that drifted while they waited for handoff. Authoring a plan
stays OpenSpec's: the loop judges a plan and authors none of it.

**What shipped.** `plan-preflight` ships the loop (`gates plan check` always, and under
`loop.plan-preflight: run` rounds of plan review, a preflight test author, its dry run
and the authored-set review, at a tier the shim computes), the `plan-review` agent and
its lenses (`rules/plan-lenses.md`), and the record: `plan-round` and `plan-review`
rows on the plan's own content, committed with the plan and rendered into the PR body
by `gates plan status --markdown`. That covers the old pieces 1 and 2, in the plugin
rather than beside it. No shipped prompt names any external reviewer, and none needs
to: the lenses are ids plus rules, and a team that prefers another reviewer can run it
alongside without the plugin knowing.

**What remains a candidate: halts as plan-review input.**

*What.* Feed the `weak-spec` and `oracle-conflict` halts that `gates stats --outcomes`
counts per change back into plan review, for example as a lens input naming the kinds
of gap this project's past plans left.

*Against the rejection test.* Authors nothing and names no stack command; it makes the
loop's own evidence act on the next plan, which keeps planning at `close`.

*Why not now.* The loop has not run on enough plans to show which halts it already
prevents, and a lens input built from halts the loop already catches would add usage
and no signal.

*Promote when* `gates stats --outcomes` across a few releases shows `weak-spec` or
`oracle-conflict` halts on plans whose loop ended green: a gap the lenses miss, with a
pattern a lens input could name.

---

## A preflight red run

**What.** In the plan loop, after a clean dry run, place the preflight store's held
tests in a scratch worktree at the plan's base and run each task's oracle gate there,
so a red-first task whose tests already pass is caught by a gate's exit code before
approval, rather than by a reader's judgement.

**Why it is a good fit.** It is the complete form of the check `plan-preflight` D10 (c)
bounds: today a green-first task without `characterization` is caught only by the
zero-decision lens judging the tag and by the preflight author returning `weak-spec`.
Both are judgements; the run would be an oracle.

**Against the rejection test.** Authors nothing, and names no stack command: it calls
the task's declared oracle gate through `gates run`. It makes a stated guarantee (the
red run after placement) checkable earlier.

**Why not now.** D10 (c)'s cost argument: it costs a gate run per task per round, which
can dwarf the rest of the loop; it needs an oracle gate that can be scoped to one
task's tests, which not every adopter's `unit` is; and it can misjudge a test that only
an earlier task's implementation would turn red, so a "pass at the base" is not always
a wrong tag. The red run after placement still catches such a task later, after
approval.

**Promote when** field data shows `green` defects (tests that passed on placement) on
tasks whose plan loop ended green often enough to cost more than the runs would, and
the oracle gates of those projects can be scoped per task.

---

## Ship an allowlisted runtime, not the whole repository

**What.** Build the installed plugin from an allowlist (commands, skills, agents,
hooks, `bin/`, schema, templates, adoption catalogue), and keep `tests/`, `evals/`,
`openspec/`, `scripts/` and the docs site out of adopters' plugin caches. Add a `ci`
check that the published runtime matches a fresh build byte for byte. EGM does this
with `scripts/pack_plugin.py` and a checked-in `distributions/claude/`, plus a test
that refuses drift.

**Against the rejection test.** Makes `self-contained-plugin` and
`plugin-relative-paths` enforceable at the boundary that matters: what is copied on
install. Ours.

**Why not now.** Nothing breaks today: the extra files are inert. `prompt-evals` adds
`evals/` at the root, which makes the gap bigger, not urgent. The marketplace install
copies the repository as-is, so an allowlist means a second published ref or
directory. That is a release-process change, and should be weighed with
`plugin-release`.

**Promote when.** The plugin cache size or an adopter's review of what gets installed
makes it matter, or the next release-process change opens that area anyway.

---

## Refuse an undeclared overwrite of an existing test (`loop.test-rewrites: required`)

**What.** An opt-in manifest key under which `gates tests handoff` refuses a task that
hands off a full file at an existing test path without declaring it under `rewrites:`,
turning today's advisory line into a refusal.

**Why it is a good fit.** Since `test-rewrites` an author that overwrites an existing
test unseen is visible (one advisory line per path) but not stopped. A project that
wants every rewrite of an existing test approved in the plan has no way to say so.

**Against the rejection test.** Authors nothing, names no stack command, makes a stated
guarantee ("the author never reads an existing test it was not shown") enforceable.

**Why not now.** A new adopter-facing refusal must be opt-in, and the advisory line has
not yet been seen ignored in the field. An approved design that gives a file's full text
is a legitimate undeclared overwrite, so the refusal would need that route too. Promote
when a field report shows an undeclared overwrite reaching review unnoticed.

---

## A `removes:` clause for deleting a test whose subject is gone

**What.** A second clause of the oracle tag, `removes: <path>`, declaring an existing
test file a task deletes, held to the plan like `rewrites:`.

**Why it is a good fit.** It would put a test deletion under the approval sha, beside
the rewrites, rather than leaving it to the per-task review alone.

**Against the rejection test.** Authors nothing, names no stack command, makes a
deletion part of the approved plan.

**Why not now.** Deletion is not blocked today: the shim locks no pre-existing,
unhanded-off file, so a deletion reaches the per-task review and is judged against the
task. `rewrites:` answers a different problem, content the author cannot see, and a
deletion has none to author. Promote if adopters report that review alone lets
unjustified deletions through; the clause can be added without changing the grammar
(`test-rewrites` design D1).

**Field evidence (#168, unpromoted).** An adopter asked for `gates plan check` to
refuse a `rewrites:` path that a task deletes. The plan has no way to declare a
deletion, so the check cannot be mechanical, and `plan-preflight` D10 (a) made it
implementability check 3, judged by plan review. The report is evidence that a plan
naming its deletions would be checkable, and a request for it; it is not yet
the reported pattern of unjustified deletions this entry waits for.

---

## A code-enforced budget for the READY `ci` under `loop.ci-at: ready`

**What.** Count the red unscoped `ci` runs a change records once every task is checked,
and refuse a further `gates run ci` past a declared cap, as the per-task budget refuses
`unit` and `ci` for a task today.

**Why it is a good fit.** Under `ready` the full `ci` moves to READY. A red there gets
"at most 2 focused fixes, then HALT `stalled`", the same stopping rule `verify` and
`live-check` have, and that rule lives only in the prompt. The ledger already holds
every row it would count.

**Against the rejection test.** Authors nothing, names no stack command, and makes a
stated guarantee (the stopping rule) enforceable.

**Why not now.** `ci-at` D5 kept the READY `ci` change-level on purpose: it records no
task (`budget-ticked-task` D1), so it is nobody's attempt, and a change-level budget is
a new kind of counter with its own restart story. `verify` and `live-check` have run
under the prompt-level rule without a field report of a runaway loop. Promote when one
shows a READY `ci` retried past the rule.

## Record each task's line in the handoff row

**What.** Record each task's `tasks.md` line in the handoff row, and refuse placement when the line moved since the handoff.

**Why it is a good fit.** It catches a text-only amendment of a pending task that a sync brings in, which `sync-merge-lock` D5 leaves to the prompts (the loop compares `HEAD^1` and `HEAD` after a sync). That makes a stated guarantee, that the tests match the task, enforceable in code.

**Against the rejection test.** Authors nothing, names no stack command, and makes a stated guarantee enforceable.

**Why not now.** It adds a field to the handoff row, which `approved-tests` and `checkable-disputes` are also extending, and the case it adds is one the dispatcher already handles: an amendment follows a halt, and the halt's resolution is a re-author. Promote if text-only amendments are seen slipping through.

## Detect plan send-backs automatically

**What.** Record a send-back without anyone running `gates plan returned`: a forge webhook, or a poll of the plan PR's reviews, writes the `plan-returned` row.

**Why it is a good fit.** It makes the recorded set complete, so `gates stats --plans` stops depending on a planner remembering to record. That turns a stated guarantee (every send-back is counted) into one the shim enforces.

**Against the rejection test.** Authors nothing and names no stack command, and it makes a stated guarantee enforceable.

**Why not now.** A hook needs the forge's API and a trigger the plugin does not own, and classifying a review comment is a judgement the shim must not make. The class would still be chosen by someone, so the row would carry a guess. Promote when counts from recorded send-backs prove the data is worth completing.

## Count the send-backs of plan branches that never merge

**What.** Have `gates stats --plans` read the ledgers of `plan/*` branches that were closed without merging.

**Why it is a good fit.** A plan that was sent back and then abandoned is the strongest evidence of why plans fail, and today its rows live only on its plan branch, which `gates stats --plans` never sees.

**Against the rejection test.** Authors nothing, names no stack command, and gets a team learning from its plans faster.

**Why not now.** It means reading remote branches the checkout may not hold, with their own fetch and retention questions, and the stats say plainly what they cannot see. Promote when abandoned plans turn out to be a large share of the send-backs.

## A `tests.match` manifest key for what counts as a test path

**What.** A `.gates.yaml` glob (`tests.match`) naming the project's test paths, which
the preserve lock would count alongside the name heuristic, the change's handed-off
paths and `acceptance.match`.

**Why it is a good fit.** A `[oracle: <gate> preserve]` task is guarded only on the
paths the shim recognizes as tests. A test the heuristic misses (a CamelCase
`FooTest.java` outside any `test` directory, say) could change during a refactor without
a word, and a glob would close that gap for the project's own layout.

**Against the rejection test.** Names no stack command; a test glob is a binding of the
adopter's layout, which is legitimate, and it makes the preserve guarantee enforceable
for a layout the heuristic misses.

**Why not now.** The tag is already the opt-in, and the heuristic errs the safe way: a
false positive is refused loudly at the commit, and the `gates validate` warning shows
it at plan time (`preserve-oracle` D3, D6). No miss has been reported. Promote on the
first reported heuristic miss.

## Adopt one amended task's preflight entry in the lane

**What.** After a change's `tests-handoff` row exists, let `gates tests adopt` place the preflight entry an approved amendment carries for a single added or retagged task, instead of the lane re-dispatching the test author for it.

**Why it is a good fit.** `plan-amendment-staleness` D2 makes an amendment carry its tests or its reviewed NO-TESTS reason in the approved snapshot, but the lane cannot read them once it has handed off, so the amended task is authored a second time. Adopting it would make the reviewed entry the one the lane uses.

**Against the rejection test.** Authors nothing, names no stack command, and makes a stated guarantee (the approved tests are the tests the lane runs) enforceable for amendments too.

**Why not now.** `gates tests adopt` refuses after a handoff on purpose: a per-task adoption into a locked set needs its own voiding and lock rules, which `lock-parity` is changing now. The lane's sync rule already re-authors an amended task, so nothing is unguarded meanwhile. Promote once amendments with preflight entries are seen being re-authored in lanes.

## Refuse a `ci`/`unit` override on a catch-all surface

**What.** Extend `gates validate`'s catch-all refusal from `confirm` to `ci` and `unit`: a surface whose pattern matches every path (`match: "**"`) that declares a `ci` or `unit` override fails validation, naming the surface.

**Why it is a good fit.** Selection ignores catch-all surfaces, so such an override never runs, and the manifest says otherwise. `confirm-scoping` D1 refuses it for `confirm` for exactly that reason, under `fail-loud-gates`.

**Against the rejection test.** Authors nothing, names no stack command, and makes a stated guarantee (a declared gate is a gate that can run) enforceable.

**Why not now.** It can fail a manifest that validates today, and `ci`/`unit` scoping was outside `confirm-scoping`'s scope. Promote with an upgrade note and a `/gatedloop:upgrade` item, once an adopter is seen relying on a catch-all override that never ran.

## Run a union of `confirm` overrides

**What.** For a merge spanning several surfaces that each declare a `confirm` override, run each hot surface's `confirm` instead of the global one, as a multi-surface `unit` run does.

**Why it is a good fit.** A frontend-plus-docs merge would run two cheap smokes instead of the full one, and each surface's verdict would be on the record.

**Against the rejection test.** Authors nothing and names no stack command; it gets a team through the merge faster.

**Why not now.** `confirm` bodies bring an environment up, so running two under one lock is a different cost and isolation question from `unit`'s, and nothing in #94 asks for it (`confirm-scoping` D3). Promote when an adopter's multi-surface merges are seen paying for a full `confirm` that several scoped ones would cover.

## Refuse the test author's reads outside its brief

**What.** Turn `loop.author-reads` from a record into a refusal: deny a test-author read outside its brief at `PreToolUse`, add an interface section to the brief so the author need not open the file under change at all, or run the author in an isolated workspace that holds only its brief.

**Why it is a good fit.** "The test author never reads the code under change" is a stated guarantee that only a prompt holds today. `author-reads` rows show whether it holds; a refusal would enforce it.

**Against the rejection test.** Authors nothing and names no stack command, and it makes a stated guarantee enforceable.

**Why not now.** A path-level deny on `Read` would need an allowlist that admits interface reads, since the brief prints no interface text, and still catches body reads inside those same files, which no path can tell apart. Choosing between a path-level refusal, an interface section in the brief and an isolated workspace needs the `interface` and outside counts the `author-reads` rows now collect (author-read-provenance D8). Promote when adopters' rows show how often the author reads outside its brief, and through which class.

## An implementer eval for a review that returns no verdict

**What.** A model-graded case for the implementer's rule that a review with no verdict line is re-dispatched once and then halts `environment`, never judged in place.

**Why it is a good fit.** The rule makes a stated guarantee, that a recorded verdict is the reviewer's, hold in the one place the shim cannot see; a prompt edit that drops it would otherwise pass unnoticed.

**Against the rejection test.** Authors nothing and names no stack command, and it makes a stated guarantee enforceable.

**Why not now.** The case needs a fixture in which the reviewer alone cannot run its commands while the implementer's `git` works. The harness loads no project settings and runs the plugin's hooks for every agent, so no fixture in `evals/_fixture/scaffold.sh` does that today, and one built on a fixture that breaks the whole run would grade as `HARNESS`. Promote when the harness can deny one agent's commands (`review-verdict-binding` D7).

## Amend a plan through `openspec-update-change`

**What.** Delegate plan amendments to OpenSpec 2.x's `openspec-update-change` skill instead of editing the artifacts by hand.

**Why it is a good fit.** It keeps the proposal, design, specs and tasks coherent with one another after a revision, which a hand edit can miss.

**Against the rejection test.** Amending is authoring, which is upstream's job; delegating would remove prose rather than add a guarantee.

**Why not now.** Amendments by hand work on every supported version, and the skill is 2.x only (`openspec-2-compat` D6). Promote when the supported minimum reaches 2.x or an adopter's amendments are seen drifting.

## Lifecycle actions for the archive guarantees (2.3+)

**What.** An OpenSpec 2.3 lifecycle action that runs `gates approval check` and `gates discipline check-archive` before upstream's archive, and commits after.

**Why it is a good fit.** It would make verify-then-archive and merge-before-archive hold on the `/openspec` router's path as well, which skips the archive commit `/gatedloop:archive` adds.

**Against the rejection test.** Makes a stated guarantee enforceable.

**Why not now.** It is advisory where the archive hook enforces, only exists from 2.3, and writes the adopter's `config.yaml`, which is an onboarding question (`openspec-2-compat` D6). Promote when adopters archive through the router and the hook's `mv` match is seen missing it.

## Drop the 1.x layout

**What.** Raise `OPENSPEC_MIN` to 2.1.1 and remove the `/opsx:*` command fallback, the 1.x ci leg and the aside in the prompts.

**Why it is a good fit.** The prompts could say "the skill" with no qualification, and one code path would remain.

**Against the rejection test.** Gets a team running faster, with one layout to explain.

**Why not now.** Raising the minimum would make each 1.x adopter run `openspec update`, which deletes their tracked `.claude/commands/opsx/`, as a condition of upgrading (`openspec-2-compat` D1). Promote when the maintainer's checkout and lanes have moved to 2.x and one release has announced it, as the Python floor's notice rule in `docs/stability.md` does.

## Refuse a full handoff that leaves any open task uncovered

**What.** A full handoff refuses any unchecked task, gate-tagged or untagged, that holds neither tests nor a reason, as the commit check does at that task.

**Why it is a good fit.** It catches the rest of the `missing-oracle` halts #423 describes at authoring time.

**Against the rejection test.** Authors nothing, names no stack command, makes a stated guarantee enforceable.

**Why not now.** An untagged task's kind is the author's to choose, and an inline author hands off per task, so the rule needs its own design; `handoff-none-reason` covered the tags whose content the plan fixes.
