# gatedloop

**Status.** Built for the author's own projects, and it works there. It is 0.x, so it changes without notice. It is tested against OpenSpec 1.14.3 to 2.4.1 on macOS and Linux; [`docs/stability.md`](./docs/stability.md) says what is covered and how a part of it is retired. No support is promised: one maintainer has run the loop so far, and [`docs/status.md`](./docs/status.md) says what has been exercised and where it is fragile. It is for people already running unattended coding agents who have been burned by "the agent said it ran the tests". Issues are welcome: run `/gatedloop:feedback`, or open a GitHub issue.

Issue numbers before 0.7.0 were remapped when the issues moved here from the private archive repository. PR references in the history and the changelog name that archive, not this repository.

## What it does

gatedloop covers one stretch of the software lifecycle: **from a plan a person has approved to a merge a person decides on.** Inside that stretch a coding agent implements, tests and integrates on its own. gatedloop's job is to make sure the agent cannot leave that loop without a human: it cannot start on an unapproved plan, cannot commit past a red gate, cannot edit the tests it is held to, cannot retry forever, cannot stop quietly, and cannot merge where your process says a person merges. Each of those is a hook that denies the action, not a sentence in a prompt. A gate is a command your project declares, and its verdict is the exit code, nothing else.

It does not write the plan, and it does not deploy. [OpenSpec](https://github.com/Fission-AI/OpenSpec) authors the plan; your pipeline ships the result. gatedloop is the enforcement and onboarding layer between the two.

### Where it sits in the lifecycle

| Stage | Who does it | gatedloop's part |
|---|---|---|
| Intent, requirements, design | You, with OpenSpec (`openspec-propose`) | None. It neither authors nor judges the plan. `/gatedloop:propose` only opens the pull request you review it in. |
| **Plan approval** | A person, in the plan PR | Records the approval and pins it to the plan's content. Implementation cannot start without it, or after the plan is edited. |
| **Implementation and testing** | The agent | The loop: tests written and locked first, then red, green, `ci`, convention review, one atomic commit per task. |
| **Integration** | gatedloop, then a person | Proves the branch head, publishes the evidence, opens the PR or squashes. Stops wherever your declared process needs a person. |
| **Merge decision** | A person | The agent cannot supply it. |
| Deploy, operate, monitor | Your pipeline | None. |

### What the agent cannot do

Every row is a `PreToolUse` or `Stop` hook, or a check inside `gates`, that denies the action outright. SETUP.md's "Enforcement" section has the mechanism behind each one.

| The agent cannot... | ...without | Enforced by |
|---|---|---|
| start implementing a change | a plan a person approved, unchanged since the approval | the branch-creation hook (`gates discipline check-implement`) |
| commit | a green `ci` on exactly the tree being committed | the commit hook, and the optional git `pre-commit` hook |
| edit a test it is implementing against, or commit a task its tests were never seen to fail | sending it back as a defect | the authored-test lock: a red run on the task's oracle gate (`unit` by default, or the gate the plan's `[oracle: …]` tag names) after placement, checked at every commit and again at the merge |
| keep retrying a red task | a person | the retry budget: past `loop.attempts`, `gates run` refuses the task's next run |
| stop early, or narrate a halt instead of recording it | a `halt` row with a cause from a closed set | the `Stop` hook, which re-enters the loop at the next unchecked task |
| merge | a green `live-check` on the incoming tree, and no commit that skipped its gate | the merge hook, and `gates merge` step 1 |
| merge at all, where your process names a person | your review | `integration.requireApproval`; in pull-request mode the forge's branch protection, which the agent cannot satisfy |
| archive | the change present on the merge target | the archive hook |

A task is done exactly when its code, its checkbox and its ledger row are committed together, so a halted run resumes from the first unchecked task, and the ledger is the record of every gate verdict along the way.

### How tests flow

The tests come first and stay out of the implementer's hands from start to finish:

1. **Written up front, by someone else.** After the plan is approved, the `test-author` agent writes every task's failing tests for the whole change before any of it is implemented. It works from the specs, the design and the public interfaces, never from the code. Where the plan tags a task `[oracle: …]`, the author is told which gate the task's tests run under, or that the task has none. A `rewrites: <path>` clause names the existing tests a task may rewrite, and the author reads those files and no other existing test. A `preserve` task (a refactor) gets no tests, and the lock then refuses any change to an existing test while it runs.
2. **Held until their task starts.** `gates tests handoff` stores the tests under `.gatedloop/authored/<change>/<task>/`, where no test runner finds them, so a task never sees the tests of the tasks after it.
3. **Placed one task at a time, and seen to fail.** When a task starts, `gates tests place <task>` moves only that task's tests into the tree, and the task's oracle gate must go red before any code is written. A sync of the target needs no placement first. A sync that amends a task not yet placed sends that task back to the author, and placement refuses held tests that contradict the task's current tag.
4. **Locked from then on.** The implementer can make the tests pass or report one as a defect, which sends it back to the author. A defect cites its evidence, a path or spec scenario the shim resolves, and the author's defence is recorded beside it. The implementer can never edit a test. The lock is checked at every commit, again at the merge head, and at the forge, and it gives the same verdict at all three: a CI checkout with only `origin/main` resolves the same target, and a shallow checkout refuses with the cause rather than guessing. The lock ends where the change reaches the merge target: a commit that already carries the merged change passes, naming the release, so `gatedloop/tests` stays green after the squash. A byte-identical re-handoff of a reopened task keeps its placement, so there is nothing to place again. When a held file is on disk but not staged, the lock says so and names `git add .gatedloop`, and a per-task re-handoff restores the reason of a behaviour-free task whose held file a discarded task lost.

**Optionally, the tests are written during planning too.** Under `loop.plan-preflight: run` the author also writes the tests before approval, and they are reviewed alongside the plan, so a plan whose tasks can't be tested shows up before anyone approves it. After approval those preflight tests are adopted rather than written again: only the tasks whose inputs moved since go back to the author.

## Quickstart

You need Claude Code, the OpenSpec CLI (1.14.3 to 2.4.1, the range [`docs/stability.md`](./docs/stability.md) declares), Python 3.13+ ([SETUP.md](./SETUP.md#how-the-shim-finds-its-python) says how `gates` finds it, and `/gatedloop:gates-init` offers to install one), and `gh` for the pull-request steps. To point `gates` at a particular interpreter, set `GATEDLOOP_PYTHON`; when it finds none at or above the floor, `gates` exits `78` and names how to get one (SETUP.md has both). In Claude Code:

```bash
/plugin marketplace add tessellate-space/gatedloop
/plugin install gatedloop
```

Start a new session, because hooks load at session start. Then, in the project you want to use it on:

```bash
openspec init --tools claude    # OpenSpec's openspec/ directory and its authoring skills
/gatedloop:gates-init           # binds your real commands in .gates.yaml; ends only when ci is bound and gates validate passes
```

Then take one small change through the loop:

```bash
/gatedloop:propose add-a-small-thing    # OpenSpec's propose step writes the plan; this opens the plan PR
# review the plan PR and merge it; then, on main:
gates approval attest add-a-small-thing --pr <n>    # records the approval from the PR's approving review; commit what it writes
/gatedloop:tdd-apply add-a-small-thing  # red, green, ci and review, one commit per task; then verify, live-check and the merge
```

Working alone? GitHub won't let you approve your own pull request. Declare `approval: { plan: self }` in `.gates.yaml` and attest with `--merged <n>` instead (SETUP.md, "The declared approval policy"). `tdd-apply` stops before the merge wherever your declared process needs a person; `/gatedloop:merge` does it when you're ready.

[`docs/topology.md`](./docs/topology.md) shows how the maintainer runs several of these at once: planner sessions, implementers in Claude Code on the web, and one merge lane.

## How it fits together

gatedloop closes the loop from an approved [OpenSpec](https://github.com/Fission-AI/OpenSpec) change to verified-on-main — gated per-task TDD, convention review, a blocking live self-check, a squash-merge — and gets a project onto that loop in the first place. It does not decide what a change produces or in what order; that is OpenSpec's job, through a workflow schema, upstream.

Three owners, one loop:

| Owner | Owns |
|---|---|
| **Upstream (OpenSpec)** | Authoring — proposal, specs, design, tasks — and *which* artifacts a change produces at all (the schema). |
| **Your project** | The stack — gate commands, surfaces, conventions prose — bound once in `.gates.yaml`. |
| **gatedloop** | The loop between them: gated TDD per task, convention review, live self-check, squash-merge — plus getting a project onto it (onboarding). |

This README states the boundary. The reasoning behind it (the two-axis model, the two gate families, and the adoption-ladder scoring) is recorded in the archived design of `reposition-specloop`, under `openspec/changes/archive/`.

Two projects, one workflow, and the seam is deliberate — **OpenSpec authors the artifacts, gatedloop runs the gated loop over them**:

```mermaid
---
config:
  htmlLabels: false
  flowchart:
    htmlLabels: false
---
flowchart TD
    idea(["An idea or an issue"])

    subgraph OS["OpenSpec: authoring"]
        propose["openspec-propose<br/>proposal, specs,<br/>design, tasks"]
        preflight["Optional plan loop<br/>plan review, preflight<br/>tests, adopted after approval"]
    end

    subgraph YOU1["You: approve the plan"]
        planpr("Plan PR reviewed<br/>and merged to main")
        attest["gates approval attest"]
    end

    subgraph LOOP["gatedloop: the gated loop"]
        branch["One branch per change"]
        author["Test author writes every<br/>task's failing tests,<br/>held out of the tree"]
        red["Red: place this task's<br/>held tests, its oracle<br/>gate fails (unit by default)"]
        green["Green: implement<br/>the same gate passes"]
        gate["gates run ci<br/>plus convention review"]
        commit["Atomic commit<br/>code, task tick, ledger row"]
        more{"More tasks?"}
        verify["gates run verify"]
        live["gates run live-check<br/>blocking"]
    end

    subgraph YOU2["You: merge"]
        merge("Squash-merge to main")
    end

    archive["/gatedloop:archive<br/>specs promoted,<br/>move committed"]
    done(["Verified on main"])

    idea --> propose --> planpr
    propose -. opt-in .-> preflight -.-> planpr --> attest --> branch
    branch --> author --> red --> green --> gate --> commit --> more
    more -- yes --> red
    more -- no --> verify --> live --> merge --> archive --> done

    cfg[(".gates.yaml<br/>your real commands")]
    cfg -. every gates run .-> LOOP

    h1["Hook:<br/>no change branch<br/>without an attested plan"]
    h2["Hook:<br/>no commit without<br/>green ci on the exact<br/>tree being committed"]
    h3["Hook:<br/>no merge without<br/>green live-check on the<br/>incoming tree, no taint"]
    audit["Stop-hook audit:<br/>a commit that skipped<br/>its gate taints the change"]
    h1 -.-> branch
    h2 -.-> commit
    h3 -.-> merge
    audit -.-> h3

    classDef hook stroke-dasharray: 4 3
    class h1,h2,h3,audit hook
```

How to read it:

- **Three owners.** OpenSpec authors the plan. gatedloop runs the loop, interactively with `/gatedloop:tdd-apply` or unattended with the `tdd-implementer` agent. Your `.gates.yaml` supplies every real command, so gatedloop never names your stack.
- **Two human decisions.** You approve the plan before any code is written, and you merge the result. Everything between them runs without a human turn.
- **Solid arrows are the path; dashed arrows are enforcement.** Each gate is a hook that denies the action outright, not a sentence in a prompt. A commit needs a green `ci` on exactly the tree being committed (a commit of only ledger rows or only planning files is checked at its own lighter grade instead, by the same check whether it arrives through the tool hook or the optional git `pre-commit` hook). A merge needs a green `live-check` on exactly the tree coming in. So record every task output before the final gates: a commit after them that changes more than ledger rows stales the `verify` and `live-check` evidence, the commit check reports it, and under `loop.stale-markers: refuse` it is denied until `gates ledger ack-stale` records why.
- **Resumable at every task boundary.** A task is done only when its code, its checkbox and its ledger row are committed together, so a halted run restarts from the first unchecked task.
- **A stopping rule in code.** After a task's RED run, it gets `loop.attempts` failed runs of its oracle gate (`unit` by default) or `ci` (default 2), counted from the ledger. After each one the loop writes a four-line `gates attempt note`. Past the budget, `gates run` refuses that task's next run. The dispatcher may then restart the task once in a fresh context that reads only the notes (`loop.fresh-restarts`, default 1, via `gates attempt restart`) before a human gets it.
- **What each task cost.** The commit hook and the `Stop` hook read the session transcript and append a `usage` row per task: input, output, cache-read and cache-write tokens by model, counts only, never transcript text. `gates stats` prints tokens per task and per model beside time and says which tasks went unrecorded; `gates stats --cost` prices them from your own `economics.prices` (the plugin ships no price list). `gates stats --digest` tells one change's story from its ledger: red-to-green streaks, halts, defects and restarts per task, its reviews and its plan loop, as one sorted-keys JSON document under `--json`. An optional `loop.token-budget` caps a change's recorded tokens: past it, `gates run` refuses and the loop halts with cause `budget`.
- **When the full `ci` runs, and how wide.** `ci` is the biggest gate cost and is serialized machine-wide. Two opt-in knobs cut it without dropping the last word. `loop.ci-at: ready` gates each task commit on a green `unit` for its staged tree (plus the review) and runs the full `ci` once before READY, where `gates ledger record-ready` refuses without it, and again at the merge; it needs a global `unit` gate. `loop.ci-scope: union` lets a diff spanning several surfaces run their `ci` overrides instead of the global `ci`, when every hot surface declares one. Neither changes anything for a project that sets neither key.
- **How each convention review ran.** Every `review` row in the ledger says `via: subagent` (the host recorded the `convention-review` subagent stopping on the staged tree, and the verdict recorded is the one its reply's last line names) or `via: inline` (anything else: no subagent stopped on the tree, the host's record of the subagent carried no verdict, or a row from before the field; the verdict is read from the subagent's hand-back message on a host that hands back through a tool, so a caller whose reply had a verdict line continues). A verdict that contradicts the subagent's is refused. By default `gates merge` only reports how many ran inline. `loop.review: isolated` refuses the merge until each is re-run as the subagent, also refuses a commit that ticks a task until that task's clean `via: subagent` review is on the staged tree, and refuses a merge of a ticked task with no clean review (`recorded` reports the missing ones at merge); it is worth choosing on a host with nested subagents; leave it at `recorded` where there are none. The reviewer is also held to a read-only command set by a hook, which refuses any shell expansion in its commands (a `$` other than the `${CLAUDE_PLUGIN_ROOT}/bin/gates` spelling, or a `{a,b}` brace list) (it may read another worktree of the same repository named in its brief, so parallel lanes each get a review of their own diff), and starts without the project's `CLAUDE.md` (on Claude Code 2.1.271 or later; an older host ignores that setting, and the hook still applies).
- **What the test author read.** The opt-in `loop.author-reads: record` has a hook note every file the separate test author reads, closed into an `author-reads` row at each handoff and at the stop, each read classed `brief`, `interface`, `list`, `test` or `other`. `gates tests show` summarises the rows and names each read outside the brief, and `gates merge` prints an advisory count of those from the real run (the plan loop's preflight reads show only under `gates tests show --preflight`). Nothing is refused.
- **A plan checked before approval.** `gates plan check` always runs in the propose path and costs nothing; under `loop.plan-preflight: run` it also refuses an amendment whose added or retagged task has no current preflight entry. The model part of the plan loop (plan review, and on a full tier the preflight test author, its dry run and the authored-set review) is opt-in: `loop.plan-preflight: run` (default `skip`), a scalar or a mapping with `rounds` (the full tier's round budget, default 5 from 0.14.0), the floor's `full-at` thresholds, an optional `classifier` command and dimension overrides. It needs `loop.test-author: separate`. `gates plan tier` computes the plan's tier, light or full, from six signals in code (task lines, named paths, hot surfaces, changed existing requirements, a costly oracle you declare, a hot `blast-radius: high` surface); a classifier may only raise it, and a `Plan tier: light — <reason>` line in the plan is the only way down. `gates plan digest` prints the bounded plan digest a classifier is given, byte for byte. Plan review judges through lenses, ids plus numbered checks shipped in `rules/plan-lenses.md` (`gatedloop.implementability`, `gatedloop.zero-decision`, and the classifier lens `gatedloop.blast-radius`); `gates plan brief` lists the lenses the tier runs, and `gates plan brief --lens <id>` prints one lens's brief: its rules path, the plan's artifacts and each named path with whether it exists at `HEAD`. Without a classifier of your own, the built-in `gatedloop.blast-radius` lens answers, and `gates plan classify` validates and stores its verdict. `gates plan round`, `gates plan record` and `gates plan resume` run the loop: the shim counts the round budget from ledger rows, stalls a loop that spends it, and records each checker's verdict on the exact plan content. `gates plan status` renders that record and the loop's state (green, question, stalled, open, amended), as a PR-body block with `--markdown`. A surface marked `blast-radius: high` (your public contract, say) sends any plan that names a path on it to the full tier. `gates plan returned` records why a plan went back (who sent it back, one of nine classes, their exact words), and `gates stats --plans` counts those send-backs by sender and class; the opt-in `loop.plan-returns: record` has the planner record each send-back before amending.

gatedloop ships no copy of the OpenSpec commands. Those commands are installed and kept current by OpenSpec itself, so they improve without us mirroring them — and when something breaks, the namespace tells you which project to file it against.

## What you get

gatedloop owns exactly two surfaces — getting a project onto the loop, and running it — and gives both equal billing, not one as an apology for the other.

**Getting onboard:**

| Piece | What it does |
|---|---|
| `/gatedloop:gates-init` | Onboards the current project: detects your task runner, proposes gates + surfaces, generates the conventions source, and doesn't finish until `ci` is bound and `gates validate` passes. |
| `/gatedloop:start` + SessionStart hook | Greets each session with a tailored menu grounded in live OpenSpec/git state — including "you haven't onboarded yet" when that's true. |
| `/gatedloop:upgrade` | After a plugin update, asks one question for each new setting this project hasn't decided on yet, recommended answer first, and records each answer in `.gatedloop/adoption.json`. The session brief says when anything is waiting. |
| `workflow-select` skill | Browse and install OpenSpec workflow schemas — the bundled default, the community catalog, or gatedloop's own `bugfix`/`architecture` packs — reachable at any time, not only at onboarding. |

**Running the loop:**

| Piece | What it does |
|---|---|
| `/gatedloop:propose` | Authors a change through OpenSpec's `openspec-propose` skill, then adds the one step upstream leaves out: the branch, the commit and the pull request a human reviews the plan in. Implementation can't start until that plan is merged and approved. |
| Plan approval | `gates approval attest <change>` writes the approval keys from the plan PR's `APPROVED` review (`--pr <n>`), or, under `approval.plan: self`, from the merge of the plan PR (`--merged <n>`: the forge's merger and merge time) or machine-side (`--local`). In pull-request mode under `self`, `gates record-merged` attests a merged `plan/<change>` PR itself, and re-attests a merged amendment whose `approved_sha` no longer matches. `gates handoff <change> [--json]` prints the payload a planner session sends the orchestrator, only once the plan is approved on the merge target. |
| `/gatedloop:planner` and `/gatedloop:orchestrator` | Role commands for running planning and implementation in separate sessions. A planner authors and proposes in its own worktree, and sends `gates handoff`'s payload to the orchestrator only when it exits 0; it never dispatches, implements, merges or archives. The orchestrator is the only session that dispatches, merges and archives: it runs each handoff's `verify` before queueing, and rebuilds its queue from git, never from messages. Both are prompts over the shipped commands, with no code of their own, and each tells the agent to re-run it after a compaction. |
| `/gatedloop:tdd-apply` | The loop: branch-per-change, red→green→gate→atomic-commit per task, then verify + live self-check + squash-merge. |
| `/gatedloop:archive` | Delegates to OpenSpec's `openspec-archive-change` skill, then **commits the move** — upstream leaves it in the working tree, and a loop that ends "verified on main" cannot end dirty. |
| `/gatedloop:merge` | Integrates a finished change for a person: shows the acceptance brief, asks once, runs `gates merge <change>` and reports the step it ended on. `gates merge` does the whole `local-squash-merge` in code — prove the head, squash onto the target's tip, an unscoped `ci` on the merged tree, the merge row, the optional `confirm` gate, scoped per surface where declared, archive — and pushes once, only after every step passed. Under `integration.mode: pull-request` it proves the head the same way, pushes the branch, publishes its markers as `gatedloop/*` commit statuses (`gates marker publish`; `gates marker check-remote` verifies one; it is unstable, see `docs/stability.md`) and opens or updates the PR with the brief as its body, enabling squash auto-merge only where nothing the declared process names stands in the way. After the forge merges it, `gates record-merged <sha>` records the merge and archives the change in one local commit; under `approval.acceptance: self` the same commit records the owner's merge as the acceptance (`gates acceptance attest <change> --merged <pr>` is the same writer by hand). |
| `test-author` agent | Writes every task's failing tests for a change before any of it is implemented (Sonnet), from the specs, the design, public interfaces and your `tests` rules — never from the implementation. Dispatched once per change by whoever dispatches the implementer; where the plan tags a task `[oracle: <gate>]`, `[oracle: <gate> characterization]`, `[oracle: <gate> preserve]` or `[oracle: none]`, the brief tells it so and the handoff refuses a contradiction, and a full handoff refuses an open `none` or `preserve` task without its `NO-TESTS` reason, so the author never guesses a task's kind. A tag may also end `rewrites: <path>` to name the existing tests a task rewrites: the author reads exactly those files, from its brief, and no other existing test, and the authored-set review reads each rewrite's diff (`gates tests show --diff`). Its tests are locked, so the implementer can only make them pass on the task's oracle gate (`unit` by default) or send one back as a defect. The lock is checked at every commit by the commit hooks, which refuse held tests on any branch but their change's except in that change's own merge squash, verified again at the merge (`gates merge` step 1 runs `gates tests check --ref` on the head) and at the forge (`gates marker publish tests` posts a `gatedloop/tests` status branch protection can require). |
| `tdd-implementer` agent | Runs the whole loop autonomously (Sonnet), resumable, halts-and-reports on ambiguity, **stops before the merge**. |
| `merge-runner` agent | The merge for an orchestrator (Sonnet): runs `gates merge <change>` and routes on its exit code; in pull-request mode a PR handed off to the forge is success. On a local squash conflict it syncs the target into the change branch, resolves only a mechanical conflict (both sides added list entries, reordered imports), re-runs the head's gates and retries once; anything that needs a choice between two behaviours halts with cause `other`, naming the paths and both sides. |
| `convention-review` agent | Fast read-only gate: checks a diff against the rules the change's surfaces select, plus the built-in `gatedloop.test-quality` rule (`rules/loop-rules.md`), which holds every test a diff adds or changes to failing for a real regression at the lowest layer that can observe it. |
| `plan-review` agent | Reads a plan cold before approval, through one lens per run (Opus): `gatedloop.implementability` (the plan is right about the code) and `gatedloop.zero-decision` (no task leaves a decision to the implementer) report findings cited as `<lens-id> #<n>`, a human's decision marked `question` with its options; `gatedloop.blast-radius` returns only the tier verdict JSON. It starts from `gates plan brief <change> --lens <id>`, reads the plan and only the files the brief names, and never edits. Dispatched by the planner in the plan loop under `loop.plan-preflight: run`. |
| `schema-review` agent | `convention-review`'s shape applied to a workflow schema instead of a diff: fit, instruction coherence, and whether `gates schema inspect`'s flagged tool names are real coupling or a passing mention — run automatically the moment a new schema is installed. |
| Epics | A story of several changes: each child names its epic with `x-gatedloop-epic` in its own `.openspec.yaml`, and `gates validate` checks the link. Hooks keep the epic itself from ever being implemented and from being archived before every child is. `gates epics` lists each epic's children with a state derived from the ledger, `gates stats --epic <name>` rolls up their economics, and the session brief shows one line per active epic. |
| `verify` skill | Spec→acceptance coverage + runs your acceptance suite. |
| `gates` shim | Deterministically runs your gates/live-checks and computes which rules/probes apply to a diff, and keeps `openspec/config.yaml`'s artifact rules in sync with your conventions source. For a plan before approval, `gates plan check` reports what the handoff would refuse after it (tag problems, untagged tasks, rewrites of files absent at the base and on the change branch, added or retagged tasks an amendment left untested (`amendment-untested`, under `loop.plan-preflight: run`), approval files the declared `approval.plan` policy requires and the change lacks (`attest-absent`), and as an advisory that never fails it, a `rewrites:` path that doesn't look like a test; with `--against <ref>`, also each path the plan names that moved since the plan's base), and `gates tests brief --preflight`, `gates tests handoff --dry-run` and `gates tests show --preflight` let the test author work against a git-ignored preflight store, with the handoff's refusals and no ledger row; `gates plan save` snapshots that store onto its own branch, `gatedloop/preflight/<change>` (pushed with the plan branch, deleted when the change is archived), `gates tests adopt` writes its approved tests into the holding area after approval instead of authoring them again, and `gates plan restore` rebuilds it on another machine; `gates plan returned` records a send-back and `gates stats --plans` reports them. |

Alongside, from OpenSpec: `openspec-explore` (think), `openspec-propose` (proposal + specs + design + tasks), `openspec-apply-change` (walk a task list, ungated — `tdd-apply` is the gated one), `openspec-sync-specs` (push edited specs back), `openspec-archive-change`, plus stores and schemas (`/opsx:*` on OpenSpec 1.x).

The loop scales to N agents running concurrently in their own `git worktree`, one
serialized merge lane in the primary checkout — see
[`docs/worktree-lanes.md`](./docs/worktree-lanes.md) for the topology, what's
per-worktree vs repo-wide, and the two optional manifest knobs it adds (`discipline`, `concurrency`).
A serialized gate's wait for another lane's lock is bounded by `concurrency.max-wait-seconds`
(default 480, below the host's 600 s tool-call cap); past it the run exits 75 with
`gatedloop: lock busy` and the loop simply re-runs it. `gates lock status` shows who
holds each lock, for how long, and whether that holder looks hung; nothing in gatedloop
ever kills one. [`docs/running-at-scale.md`](./docs/running-at-scale.md) is a worked
example of building an orchestrator and a CI workflow from what ships — selection,
authoring, one lane per change, `ready`/`halt` rows, `gates merge` in either mode,
published statuses and `gates record-merged`, planner sessions handing plans to one
orchestrator with `gates handoff` — an example to adapt, not a supported component.

## Where gatedloop sits on the adoption ladder

An existing OpenSpec adoption model scores each SDLC phase 0–4 — `none` → `advise` → `observe` → `act` → **`close`**, where *close* means a tool changes real state, reads back the result, and self-corrects with no human turn — across three levels:

| Level | What the team adds | What moves |
|---|---|---|
| **Rookie** | `openspec init`, run the default loop | System design, Implementation → `act` |
| **Intermediate** | fork a schema, write the constitution, add skills | Testing → `act`, Code review → `observe` |
| **Advanced** | subagents running unattended, hook-enforced gates, oracles | Implementation, Testing, Code review, Release → **`close`** |

**gatedloop is the advanced rung, prefabricated.** That model's own answer to "how do I get a gate?" is that the gate only exists because a team builds one — gatedloop ships the pieces that answer requires:

| Advanced level needs | gatedloop ships |
|---|---|
| A subagent that runs the recipe unattended | `tdd-implementer` agent |
| A **gate** — a required checkpoint a change must pass | `.gates.yaml`, abstract gate names |
| An **oracle** — the machine-readable verdict a gate reads back, not a human's memory of having checked | the exit code, and only the exit code |
| A **hook** — what makes the gate non-optional | `PreToolUse`/`Stop` hooks — `hooks/hooks.json` |
| Code review → `close` | `convention-review`, surfaces, rule-ids |
| Release → `close` | `live-check`, blocking |

The two jobs gatedloop owns, restated on the ladder: **climb** — get a team from rookie to advanced without building the machinery themselves (onboarding, `gates-init`) — and **close** — supply the gate, oracle, and hook that turn `act` into `close` (the loop, the subagents, enforcement).

**The limit, stated where the claim is:** Requirements never moves on this scale — nothing here gives "is this the right requirement" a machine-readable verdict. System design reaches `act` and stops, for the same reason. gatedloop closes **four** phases — Implementation, Testing, Code review, Release — not six.

This ladder scores *SDLC phases*, not the organisation.


## Install

The quickstart above is the whole install. `openspec init` on its own gives you the CLI but no authoring commands, so `gates-init` checks with `gates openspec steps` that the authoring steps resolve, as skills or as 1.x commands, and offers to fix it.

### Migrating from an earlier gatedloop

| Was | Now |
|---|---|
| `/gatedloop:explore` | `openspec-explore` (`/opsx:explore` on 1.x) |
| `/gatedloop:propose` | `/gatedloop:propose` — same name; authoring is now `openspec-propose`'s, and this command adds the plan PR |
| `/gatedloop:archive` | `/gatedloop:archive` — same name, now a thin delegation to `openspec-archive-change` plus the commit |
| `/gatedloop:harness-init` | `/gatedloop:gates-init` |
| `.harness.yaml`, `harnessVersion` | `.gates.yaml`, `gatesVersion` |
| `harness` (the `bin/` shim) | `gates` |

Run `openspec init --tools claude` once if you don't already have OpenSpec's authoring skills. The upstream versions are *newer* than the copies they replace: they support `--store`, resolve paths from the CLI rather than assuming `openspec/changes/<name>/`, and add `openspec-sync-specs`, which had no gatedloop equivalent at all.

The `harness`/`.harness.yaml` names no longer work at all: `bin/harness` is gone, and a `.harness.yaml` (or `harnessVersion` key) fails validation like any other malformed manifest. Rename to `gates`/`.gates.yaml`/`gatesVersion` if you haven't already.

### Customising how artifacts are authored

Fork the schema — `openspec schema fork <source> <name>` — and point `openspec/config.yaml` at it. Editing the generated skills or `.claude/commands/opsx/*.md` is not supported: those files are generated, and `openspec update --force` (or any version bump) regenerates them in place with no backup and no prompt.

### Choosing a workflow pack

The bundled `spec-driven` default fits most feature work. Run `workflow-select` (or let `/gatedloop:gates-init` offer it) for the full menu — the [community catalog](https://github.com/intent-driven-dev/openspec-schemas) (`intent-driven` is the recommended non-default for richer feature work) plus the two gaps it doesn't cover, shipped in this plugin:

| Pack | Flow | Use when |
|---|---|---|
| `bugfix` | `report → spec-delta → tasks` | The starting point is a failing reproduction, not a proposal |
| `architecture` | `explore → design → adr`, no `apply` | The work ends at an accepted decision, not code |

Every route — `spec-driven`, a community schema, or a gatedloop pack — runs through the identical gates, convention review, and stop-before-merge boundary; only the artifact DAG and the entry condition vary. See SETUP.md's "Choosing a schema" for the full menu and `AGENT_INSTALL.md` for installing a pack without the interactive skill.

## The one file you own: `.gates.yaml`

gatedloop is stack-blind. It calls gates and live-checks by **abstract name** and reads the oracle — never inspecting the body. Your project maps those names to real commands, and declares its **surfaces** (which rules + which live-check apply to which files):

```yaml
gatesVersion: 1
taskSource: openspec
gates:
  ci: "just ci"              # the only required gate — one exit code
  unit: "just test-unit"
  verify: "just verify"
surfaces:
  - name: backend
    match: "backend/app/**"
    rules: [layering, routers-never-query-db]
    live-check: "just smoke"
  - name: frontend
    match: "frontend/**"
    rules: [shadcn-first, react-query]
    live-check: "just e2e"
conventions:
  rules-doc: docs/conventions.md
```

`conventions.rules-doc` is a standalone file with `### <rule-id>` sections — never `openspec/config.yaml`, whose own `rules:` key is a different, generated shape (see [SETUP.md](./SETUP.md)). A change's touched files decide which surfaces are "hot"; the hot set drives both the convention-review scope and the live-check selection. See [SETUP.md](./SETUP.md) for the full contract.

## Requirements

- **OpenSpec, with its Claude Code integration** (`openspec init --tools claude`) — a hard prerequisite, not a variable. This release supports OpenSpec **1.14.3** to **2.4.1**; `gates doctor` warns, without failing, outside that range. The loop consumes four specific things from it, and each has a distinct failure mode when absent:

  | The loop consumes | Without it |
  |---|---|
  | A trackable task list (`tasks.md`, `- [ ]` checkboxes) | Nothing to walk task-by-task — there is no unit of work to gate or commit. |
  | Machine-readable status (`openspec status --json`) | No resumability — a halted run can't find the first unchecked task and re-derive where it left off. |
  | Spec scenarios (`specs/**/spec.md`, WHEN/THEN) | No source for integration tests, and `verify` has no acceptance criteria to check coverage against. |
  | Change metadata (`.openspec.yaml`) | No schema selection (which artifacts exist, what `apply` requires) and no approval record to gate implementation on. |

- **A task runner of your choice** — `just`, `npm`, `make`, `cargo`, anything. You write the gate bodies.
- **Claude Code, for the tool-hook layer only.** The commands, skills and the tool-level hooks (implement after approval, the scaffold and propose discipline, archive after merge, the `Stop` audit) run in Claude Code. The shim, the ledger, the git layer (`gates hook install`: a `pre-commit` commit gate and a `pre-push` gate on the merge target; the push hook is opt-in, and `--commit-only` declines it until `--push`) and the forge statuses run on any host. On another host, the one binding is `discipline.agent-env` in `.gates.yaml`: add the variable your agent host sets, and both git hooks enforce there too. `AUTOMATION.md` has the guarantee-by-layer table.
- **Python 3.13+** for the `gates` shim; nothing else to install, since the plugin bundles its YAML parser (PyYAML 6.0.4, pure Python). It's on PATH automatically when the plugin is enabled, with a SessionStart fallback where that injection is missing; `gates doctor`'s `gates-on-path` row reports whether `gates` resolves (SETUP.md has the troubleshooting note).

## Contributing, and what's in scope

Before proposing a new gatedloop capability, apply the **rejection test** — [`docs/conventions.md`](./docs/conventions.md), `### rejection-test`. Four questions, in short: does it author an artifact (not ours — that's upstream's), does it know a stack command (not ours — that's a gate in `.gates.yaml`), does it make a guarantee enforceable (ours), does it get a team running faster (ours). Meet it before writing a proposal, not after — it has already rejected work that shipped (`commands/explore.md`/`propose.md`/`archive.md`, removed once applied to them).

## Upgrading

```bash
/plugin marketplace update    # git pull under the hood; re-pin the version
```

1. **Update the plugin.** You get a change only when the version is bumped.
2. **The session brief tells you when settings are waiting.** A release can add
   settings your project should choose rather than inherit, such as acceptance
   before merge, who writes the tests, or your test conventions. When any are
   undecided, the brief adds one line:
   "gatedloop 0.5.0 added 3 setting(s) this project hasn't decided on — run
   /gatedloop:upgrade". It never asks anything, including in headless runs.
   `gates adoption status` prints the same list.
3. **Run `/gatedloop:upgrade`.** It asks one question per setting, with the
   recommended answer first and "Decide later" last, and records each answer with
   `gates adoption record <id> <adopted|declined|later>` as soon as you give it.
   "No" is never asked again, and "Decide later" comes back with the next version.
   The exception is a recurring item such as `git-hook-refresh`, which offers to
   refresh a stale copy of the git `pre-commit` hook (`gates hook install` keeps the
   old body in `pre-commit.gatedloop-prev`): it comes back whenever the hook is stale
   again, and a "no" holds only for that version. You can stop at any point and
   resume later.
4. **Commit `.gatedloop/adoption.json`** (and `.gates.yaml` if a setting changed it).
   That file is how your team shares the decisions, and the walk commits nothing
   itself.

Details: SETUP.md, "Upgrading".

## Migrating from Specloop

This plugin was called Specloop until 0.7.0. `gates migrate-name` and `gates approval migrate` are deprecated and removed in 1.0.0, with nothing replacing them (`docs/stability.md`). Through 0.8.x the earlier names still worked, with a one-line warning. From 0.9.0 nothing reads them, and a project that still holds `.specloop/` is refused by every command except `gates doctor` and `gates migrate-name` until it migrates.

1. **In Claude Code.** Run `/plugin marketplace add tessellate-space/gatedloop`, then `/plugin install gatedloop@gatedloop`. Then remove the earlier plugin with `/plugin uninstall specloop@specloop` and `/plugin marketplace remove specloop`. The forwarder that `specloop@specloop` updated onto through 0.8.x is gone from 0.9.0.
2. **In each project.** Run `gates migrate-name` and commit what it changed. It moves `.specloop/` to `.gatedloop/` and renames the `x-specloop-*` keys in active changes. It also renames the markers in a composed git hook. Then it prints each edit it doesn't make, with the replacement.
3. **On the forge.** Where branch protection requires `specloop/ci`, require `gatedloop/ci` instead. From 0.9.0 `gates marker publish` posts only `gatedloop/<gate>`, so a rule still requiring the earlier context never passes again.

The earlier repository, `tessellate-space/specloop`, is a private archive and doesn't redirect. `gates doctor` warns while anything earlier remains, and `/gatedloop:upgrade` offers the migration.

## License

MIT
