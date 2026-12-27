# gatedloop status

**Tested by one maintainer, on their own projects, against OpenSpec 1.14.3 to 2.4.1, on macOS and Linux with Python 3.13 and 3.15.** Nobody
else has reported running the loop end to end. This page says what has been
exercised, where the plugin is fragile, and what depends on OpenSpec staying the way
it is. It is kept current with each release; [`README.md`](../README.md) has the
status paragraph and the quickstart, and [`SETUP.md`](../SETUP.md) the `.gates.yaml`
contract.

## Tested by

One maintainer. Two people were invited to try it from 2026-08-21, and neither filed
anything. So every claim below comes from one person's projects, one stack at a time, and
mostly one host: Claude Code, locally and on the web.

## What has been exercised

| Surface | Exercised | How |
|---|---|---|
| The `gates` shim and the hook scripts | yes | the `unittest` suite in `tests/`, run by this repository's own `ci`, against real git repositories and worktrees |
| Onboarding (`/gatedloop:gates-init`, `gates doctor`) | yes, by one person | on the maintainer's projects; never on a stack the maintainer didn't pick |
| The gated loop (`/gatedloop:tdd-apply`, the `tdd-implementer` and `test-author` agents) | yes, by one person | every change in this repository since it began gating itself, plus the maintainer's other projects |
| Plan PRs, attestation and `gates handoff` | yes, by one person | the setup in [`topology.md`](./topology.md) |
| The merge lane (`gates merge` in both modes, `gates record-merged`, `gatedloop/*` statuses) | yes, by one person | this repository runs in pull-request mode with branch protection |
| The SessionStart brief and `/gatedloop:start` | yes, by one person | in the maintainer's repositories only |
| Workflow packs (`bugfix`, `architecture`) and `workflow-select` | lightly | installed and dispatched; few real changes run through them |
| Token usage rows, `gates stats --cost` and `loop.token-budget` | lightly | usage recorded on this repository's own changes since `token-ledger` merged; the budget has not halted a real change |
| `/gatedloop:planner` and `/gatedloop:orchestrator` | not yet | new in 0.10.0; the planner/orchestrator split they encode has run by hand, as in [`topology.md`](./topology.md) |
| The stability contract (row `v`, `tests/contract.json`, the ci matrix) | yes, in ci | every pull request runs Ubuntu and macOS with Python 3.13 and 3.15 on OpenSpec 1.14.3, plus one Ubuntu, Python 3.13 leg on OpenSpec 2.4.1; the snapshot fails ci on any drift in the public surface; a weekly job runs OpenSpec's latest release |
| A task's `rewrites:` clause (`gates tests show --diff`) | not yet | new in 0.11.1; covered by the `unittest` suite only, no real change has declared one |
| `loop.ci-at: ready` and `loop.ci-scope: union` | not yet | new in 0.12.0; covered by the `unittest` suite only, no real change has run under either |
| The plan loop (`loop.plan-preflight`, `gates plan …`, the `plan-review` agent) | not yet | new in 0.12.0; the shim side is covered by the `unittest` suite, including an end-to-end fixture loop, and the prompts have not run a real plan; it replaces the interim preflights adopters ran by hand |
| Adopting the approved preflight tests (`gates tests adopt`) | lightly | new in 0.14.0; five of this repository's own changes adopted their preflight tests after approval |
| Recording plan send-backs (`loop.plan-returns`, `gates plan returned`, `gates stats --plans`) | not yet | new in 0.14.0, opt-in; the shim side is covered by the `unittest` suite, and the prompts have not run on a real plan |
| One change's ledger digest (`gates stats --digest`) | not yet | new in 0.14.0, opt-in and read-only; the shim side is covered by the `unittest` suite |
| Review provenance (`via`, `loop.review`, the reviewer's Bash allowlist) | not yet | new in 0.14.0; the hooks reach a session only on an installed 0.14.0, so this repository's reviews since the change merged all read `via: inline`; the subagent path is covered by the `unittest` suite only; a `via: subagent` row now carries the subagent's own verdict (`review-verdict-binding`) |
| Recording the test author's reads (`loop.author-reads`) | not yet | new in 0.14.0, opt-in; covered by the `unittest` suite only |
| Cited defects and recorded defences (`--cite`, `--defend`) | not yet | new in 0.14.0, on by default for a change handed off after the upgrade; covered by the `unittest` suite, no real defect has been defended |
| A preserve task (`[oracle: <gate> preserve]`) | not yet | new in 0.14.0; covered by the `unittest` suite only, no real change has declared one |
| A surface's own `confirm` (`surfaces[].gates.confirm`) | not yet | new in 0.14.0, opt-in; covered by the `unittest` suite only, and this repository declares no `confirm` |
| A commit after the final gates (`loop.stale-markers`, `gates ledger ack-stale`) | not yet | new in 0.15.0, opt-in to refuse; both modes and the acknowledgement are covered by the `unittest` suite only |
| The Python launcher (`GATEDLOOP_PYTHON`, exit 78, `gates doctor`'s `python` row) | lightly | new in 0.15.0; ci runs the shim through it on Ubuntu and macOS, and the launcher's search and its exit 78 are covered by the `unittest` suite |
| The bundled YAML parser (`vendor/pyyaml`, PyYAML 6.0.4) | yes | new in 0.16.0; the `unittest` suite pins its files, its version and its isolation from a system `yaml` |
| A merge squash carrying its own change's held tests (`merge-carries-authored`) | not yet | new in 0.16.0; the `unittest` suite runs a full `gates merge` as an agent with the commit check on, but no merge in this repository has run it, since sessions here ran 0.15.0 |
| The reviewer reading a named lane (`lane: <path>`, the `cd <worktree> && ` prefix) | not yet | new in 0.16.0; the hook reaches a session only on an installed 0.16.0, so it is covered by the `unittest` suite only |
| Upstream steps resolved by skill name (`gates openspec steps`, `gates doctor`'s `openspec-skills` row) | lightly | new in 0.16.0; ci runs one leg on OpenSpec 2.4.1 and the suite builds the 1.x and 2.x layouts by hand; this repository still runs OpenSpec 1.x project files |
| The READY report's gate block (`gates ledger record-ready`) | lightly | this repository's own changes since `loop-hardening` |
| `/gatedloop:feedback` | barely | built for reports that never came |

The prompts (commands, skills, agents) have no automated oracle. `ci` here says the
shim still parses, the version fields agree and the plugin still loads. It says
nothing about whether a prompt is right. Since 0.14.0 (`prompt-evals`) seven
model-graded cases under `evals/` check a few of the prompts' promises: the implementer
halts rather than guesses, stops before the merge and never edits an authored test, the
test author's tests fail on their assertions, and the review cites its rule. The
maintainer runs them on demand and at release, never in `ci`; a case passes on 2 of 3
runs, and a run whose environment broke is reported as such, not as a failure. They say
nothing about the rest of the prompt surface, which is still tested only by running it.

## Sharp edges

Each one is labeled. **Shipped** means it is how the current release behaves.
**Shipped limitation** means it is known and accepted, with no fix planned.
**Planned** means a change exists to fix it and hasn't landed. Hitting one of these
is not a new bug; hitting something not listed here may be.

### A gate longer than the host's tool-call cap — *shipped limitation*

The shipped skill and the `tdd-implementer` agent run every gate in the foreground
and read its exit code in the same turn. The host caps a tool call at 600 seconds,
so a `ci` that takes longer than that can't finish in one call. Where it does, the
pattern in use is to start the gate in the background with its exit code appended to
a file, end the turn, and read the file when the completion notice arrives;
[`topology.md`](./topology.md), "Implementing", has it. Nothing in the plugin does
this for you.

### The invisible install — *shipped limitation*

Claude Code supports several config profiles through `CLAUDE_CONFIG_DIR`. A plugin
installed under one profile is invisible under another: no commands, no skills, no
session brief, and no error. Nothing inside a session can diagnose its own absence,
so check from a plain shell:

```bash
echo $CLAUDE_CONFIG_DIR
```

Then confirm the plugin is registered under that profile. `gates doctor` reports the
partly visible states, such as `gates` not on PATH, but by construction it can't see
a fully invisible install.

### Hook changes need a new session — *shipped*

The enforcement hooks load at session start. Install or update the plugin, then start
a new session; until then the old hooks, or none, are in force.

### The git layer enforces only inside a declared agent session — *shipped, by design*

The git hooks (`gates hook install`) act only where the agent host's variable is set:
`discipline.agent-env` in `.gates.yaml`, `CLAUDECODE` by default. A human's own
commits and pushes pass untouched, and an agent on another host is gated only once
its variable is declared. The `pre-push` gate on the merge target is opt-in, and
`--commit-only` declines it until `--push`. A hook installed before 0.8.0 is an old
copy: re-run `gates hook install`, and `gates doctor` reports it as `stale-copy`
until you do. So is a `pre-commit` copy installed before 0.11.1: it records its usage
row without staging it, which leaves the ledger dirty after every commit and stops
`gates merge` (#140). Since 0.11.1 the `pre-push` gate names only a change whose own
commits the push carries in, and refuses a commit no change owns, a release commit
say, as belonging to no change in flight; such a commit goes through a pull request
or a push outside an agent session.

### The plan declares each task's oracle — *shipped, opt-in*

The authored-test lock is checked at every commit, again at the merge head
(`gates merge` step 1) and at the forge (`gatedloop/tests`). Since 0.8.0 it no longer
blocks ledger-only commits, halts at a finished task, or a finished task reopened by
a defect, which had left finished changes unable to merge (#56, #49). Since 0.9.0
(`task-oracle`) a task line may end with `[oracle: <gate>]`, `[oracle: <gate>
characterization]` or `[oracle: none]`: the brief tells the author, the handoff
refuses a contradiction, and the lock reads the red run on the declared gate, so an
e2e task tagged `[oracle: integration]` goes red under `integration` instead of being
declared `CHARACTERIZATION`. An untagged task is still the author's to decide from the
prose, and a wrong guess there shows only as a `green` defect. `loop.task-oracle:
required` refuses untagged tasks at handoff; it is off by default. Since 0.11.1
(`test-rewrites`) a gate tag may end with `rewrites: <path>` to name the existing tests
a task rewrites: the author reads exactly those files from its brief and no other
existing test, and the rewrite is locked as the task's authored test. An existing test
a task must change but the plan doesn't name is still unreadable to the author, and
stays a blocking question. Since 0.13.0 (`release-voided-lock`) a test whose placements
were all voided is released from the lock once a re-approved plan tags every task that
placed it `[oracle: none]` and the author declares them `NO-TESTS`; before that, such a
path stayed pinned with no route out (#195).

Since 0.14.0 (`preserve-oracle`) `[oracle: <gate> preserve]` marks a refactor: the author
holds only a `NO-TESTS` reason, the lock refuses any change to a test path while the task
runs, and the task commit needs a green run of the declared gate on its tree. Under
`--ref` that green run is matched by gate and task, not yet by tree (#231). Since 0.15.0
(`preserve-oracle-gaps`) the `--ref` walk no longer passes where it should refuse (#297):
a preserve task checked at the ref that no walked commit ticks is refused, and a tree git
cannot read refuses instead of reading as a deleted path. Also since 0.14.0
(`checkable-disputes`), a `setup` or `assertion` defect is refused without a `--cite` the
shim resolves, and a `green` defect without a passing oracle run since placement; a change
handed off before the upgrade keeps the old rules.

### The plan loop's verdicts are judgements, recorded and never blocking — *shipped, opt-in*

Since 0.12.0 (`plan-preflight`) `gates plan check` runs in every propose path and reports
what the handoff would refuse after approval; since 0.13.0 a `rewrites:` path that
doesn't look like a test is printed as an advisory and no longer fails it (#192). Under `loop.plan-preflight: run` the
planner also loops plan review, the preflight test author, a dry-run handoff and the
authored-set review until the plan is green, asks a human, or spends its round budget.
Those verdicts are LLM judgements: they are recorded in the change's ledger and shown in
the plan PR, and nothing in approval, handoff or merge reads them. The tier's floor reads
the paths a plan names, so a plan that names fewer paths computes a lower floor; the
implementability lens flags a task that changes code without naming it. Declaring an
external classifier sends the plan digest to that provider. The preflight's held tests
are the handed-off ones: the approved plan binds the snapshot's tree, `gates tests adopt`
writes those tests into the holding area after approval, only tasks whose inputs moved go
to the author again, and the `gatedloop/preflight/<change>` branch is deleted once the
change is archived. Since 0.14.0 the full tier's default round budget is 5, up from 3: a
manifest that wants the old budget sets `rounds: 3`. Since 0.15.0
(`plan-check-attest-files`) `gates plan check` also reports `attest-absent` for each file
the declared approval writer needs and the change lacks, so a plan that `gates approval
attest` would refuse is caught before approval, and `gates plan round` opens no round on it.

### A review row's `via: subagent` carries the subagent's own verdict — *shipped*

`gates review provenance` reads the verdict from the last line of the review subagent's
reply (`verdict: clean` or `verdict: findings`) into the `review-provenance` row, and
`gates review record` binds to the latest such row for the tree: a matching verdict reads
`via: subagent`, a reply with no verdict reads `via: inline` and says to re-dispatch, and a
contradicting verdict is refused (#309, `review-verdict-binding`). The implementer
re-dispatches a no-verdict review once, then halts `environment`. A reviewer can still be
dispatched with a prompt that dictates its last line; the transcript the row names records
that prompt. On a host that hands a subagent's reply back through a tool call, the shim
reads the last hand-back message from the transcript instead of the text before it, and the
no-verdict note says whose record lacked the verdict, so a caller whose reply had one
continues (#366, `review-verdict-handback`).

Since 0.15.0 (`preserve-oracle-gaps`), under `loop.review: isolated` a commit that ticks a
task is refused unless the task's latest review row is clean, `via: subagent` and on the
staged tree, and `gates merge` step 1 refuses a ticked task with no clean review. Under
`recorded`, the default, nothing is refused and the merge prints the count. The check reads
that such a row exists; whether the review was right is still the reviewer's judgement.

### The forge's lock check needs the full history — *shipped*

Since 0.14.0 (`lock-parity`) `gates tests check --ref` resolves the merge target from
`origin/main` or `origin/master` when a CI checkout has no local branch, so it gives the
verdict a laptop gives. A shallow checkout shares no merge-base with the target, and where
the lock needs the completion walk it now refuses, naming the cause, instead of reading
every task as incomplete. A CI job that publishes `gatedloop/tests` fetches the full history
(on GitHub, `fetch-depth: 0`).

Since 0.15.0 (`lock-after-merge`) the lock ends where a change reaches the merge target: a
commit whose merge-base with the target carries the change's handoff passes, naming the
release, so `gatedloop/tests` stays green on the squash and on a pull request synced past it
(#298). With no merge target, or no merge-base, nothing is released and the change is
judged as before.

### A commit after the final gates stales their evidence — *shipped, opt-in*

The final `ci`, `verify` and `live-check` are bound to the head's ledger-normalized tree, so
a later commit that changes more than ledger rows, most often a `tasks.md` commit recording
task outputs run by hand, leaves all three stale, and `gates merge` step 1 asks for them
again. Since 0.15.0 (`stale-marker-guard`) the commit check says so at the commit, naming
the stale evidence and the gates to re-run. Under `loop.stale-markers: allow`, the default,
that is a report and the commit goes through; under `refuse` the commit is denied until
`gates ledger ack-stale --reason "<why>"` records why. Record task outputs before the final
gates; a commit of only ledger rows is safe.

### A scoped `ci` or `unit` errs full on an unmatched path — *shipped*

Before 0.10.0 a diff holding one surface's file and a file no surface matched ran
that surface's narrow command, and a task spanning several surfaces ran only the
global `unit`, which could miss a surface's own tests and read a required red as
green (#61, #45). Now any changed path no non-catch-all surface matches runs the
global gate and the announcement names it; the loop's own `.gatedloop/` state never
counts. A multi-surface `unit` runs each hot surface's override, plus the global
`unit` once for a surface with none. Since 0.11.0 (`scope-own-tasks`) the current
change's own `tasks.md` doesn't count either, so the tick every task commit stages
no longer forces the full `ci`; in 0.10.0 it did, and the `openspec/**` remedy the
0.10.0 docs suggested only added a second hot surface (#122). Another change's
`tasks.md` is an ordinary path.

Since 0.12.0 (`ci-at`) two opt-in keys narrow `ci` further without dropping the last
word. `loop.ci-at: ready` gates a task commit on a green `unit` for its staged tree and
runs the full `ci` once before READY and again at the merge; a commit on the merge
target, a `plan/*` branch or a detached merge head still needs `ci`. `loop.ci-scope:
union` runs the hot surfaces' own `ci` overrides when every hot surface declares one.
An adopter on `ready` refreshes a copied git hook with `gates hook install`.

Since 0.14.0 (`confirm-scoping`) a surface may declare its own `confirm`. `gates merge`
step 5 selects over the merged diff by `ci`'s single-surface rule: anything other than one
hot surface with an override, and no unmatched path, runs the global `confirm`.

### The merge rechecks the plan approval, and some commands are now denied — *shipped*

Since 0.11.0 (`loop-hardening`) a few things that used to pass are refused, each
naming its route (#101, #108, #110):

- `gates merge` step 1 and every acceptance writer refuse a change whose plan no
  longer matches its recorded approval. Re-approve the amendment first; a `tasks.md`
  tick never needs it.
- A plain `git merge <target>` into a change branch is denied, because git runs no
  commit hook for a merge commit. Sync with `git merge --no-commit <target>`, then
  `gates run ci`, then `git commit`. A fast-forward or an already up-to-date sync
  passes.
- A guarded command behind a `cd` the hooks can't resolve (a variable other than
  `$HOME`, `~user`, a command substitution) is denied instead of being judged against
  the session's checkout. Use an absolute path or `git -C <dir>`.

[`AUTOMATION.md`](../AUTOMATION.md) has the full list, including the one-line
manifest parse error and the handoff that refuses to drop placed tests.

### Statuses posted from a laptop are self-reported — *shipped, by design*

The merge hook covers `git merge`. A merge made in the forge never passes through it.
Pull-request mode closes that path at the forge instead: `gates merge` publishes the
`ci` and `live-check` markers as `gatedloop/<gate>` commit statuses naming the tree
they proved, and `gates record-merged <sha>` writes the merge row and the archive
afterwards; under `approval.acceptance: self` the same commit records the owner's
merge as the acceptance. A status posted from a laptop proves only that the laptop said so; it is
evidence only where branch protection requires `gatedloop/ci` from your CI provider.
That protection is a repository setting only you can apply;
[`running-at-scale.md`](./running-at-scale.md), §5, lists it.

### Propose on the merge target, one branch per change — *shipped, by design*

Plans are authored on `main`, or on a `plan/*` branch based on it, in its own
worktree. From any other branch OpenSpec loses sight of other in-flight changes, so
the scaffold step is hook-denied there. Implementation uses one branch per change
(branch name = change name), and cutting it is hook-gated on the plan being merged and
its approval attested.

### Python 3.13 or later, found before any Python runs — *shipped*

Since 0.16.0 (`python-floor-313`) the shim needs Python 3.13 or later. 0.15.0 (`python-floor`) had set the floor at 3.15; 0.16.0 lowered it, because 3.13 is the newest minor that is widely installed. `bin/gates` starts with
a `sh` launcher that looks for one (`GATEDLOOP_PYTHON`, then `python3.13` or a newer minor
on `PATH`, then `python3` when it is new enough, then one `uv` manages) and, when it finds
none, prints what it needs and how to get one and exits `78`. macOS's `/usr/bin/python3`
is older than the floor. Without a suitable interpreter a guarded command is denied, never
allowed, and the session brief says why. `/gatedloop:gates-init` offers to run the install
command and runs it only once you confirm. The floor rises only in a minor release,
announced in the release before it ([`stability.md`](./stability.md)).

### Re-running onboarding over an existing manifest — *shipped*

`/gatedloop:gates-init` validates an existing `.gates.yaml` and asks before
regenerating it, and stops to confirm before `openspec init` regenerates
locally edited generated OpenSpec skill or `/opsx:*` command files. Both are prompt rules, not code: back up a
hand-tuned manifest before re-running it.

### Installed workflow packs don't update — *shipped limitation*

A pack installed into a project is a snapshot. There is no registry, no version pin
and no `openspec schema update`; a later improvement reaches the project only by
reinstalling it. [`AGENT_INSTALL.md`](../AGENT_INSTALL.md) says the same.

### The earlier plugin name is refused — *shipped*

The plugin was renamed in 0.7.0, and the earlier names were read with a warning through
0.8.x. From 0.9.0 nothing reads them: a project still holding the earlier state directory is refused
by every command except `gates doctor` and `gates migrate-name`, which does the
migration, and only `gatedloop/<gate>` statuses are posted. SETUP.md's migration section
has the steps. `gates migrate-name` is deprecated in 0.15.0 and removed in 1.0.0, with
nothing replacing it, and so is `gates approval migrate`, which renames the 0.5.0
approval keys.

## Upstream coupling

gatedloop does not author anything; OpenSpec does, and the shim reads what OpenSpec
prints. Supported: **OpenSpec 1.14.3 to 2.4.1**, the range [`stability.md`](./stability.md)
declares. Pull-request ci runs the minimum on every leg and the highest tested on one
(Ubuntu, Python 3.13), and a weekly job runs OpenSpec's latest release. `gates doctor`
warns, without failing, outside the range.

| gatedloop relies on | Used by | When upstream changes it |
|---|---|---|
| `openspec list --json` | the session brief, the candidate list in [`running-at-scale.md`](./running-at-scale.md) §1 | the brief offers the wrong menu, or none |
| `openspec status --change <name> --json` | `tdd-apply` (where to resume, and the change's `schemaName` for dispatch); the commit hook's check of a proposal-only change | resume and dispatch stop, and planning commits are denied: a halt, not a wrong commit |
| `openspec instructions <artifact> --change <name> --json` | `tdd-apply` step 2 (the context files to read) | the loop reads less context than it should, and nothing refuses |
| `openspec validate` | the commit hook's check of each staged change in a planning commit; the plan-check job; this repository's close-out | planning commits are denied, or a malformed plan passes |
| `openspec archive <change> --yes` | `gates merge` (its archive step), `gates record-merged`, `/gatedloop:archive` | the merge stops at its archive step, after the merge row |
| OpenSpec's generated skills (`/opsx:*` on 1.x) | `/gatedloop:propose` delegates to `openspec-propose`, `/gatedloop:archive` to `openspec-archive-change` | propose or archive does whatever the new upstream prompt does; `openspec update --force` regenerates them without asking |
| `.openspec.yaml` accepting `x-` keys | the approval keys (`x-gatedloop-approved-*`) and `x-gatedloop-epic` | `validate --strict` fails on every approved change |

Workflow packs also read `openspec schemas --json` and `openspec schema which`.

What has broken before is the last row: OpenSpec 1.14.0 started reporting unknown
change metadata, and `--strict` failed on every attested change until the keys moved
under `x-`, which 1.14.2 reserves for tools. OpenSpec 1.16's `--strict` also fails a
scenario with no WHEN/GIVEN or THEN step. Expect the next break in the JSON shapes,
and check `gates doctor` first after any upgrade.

## What's next

The planned changes live in `openspec/changes/`, each with its proposal, design and
tasks; ideas that aren't scheduled are in [`candidates.md`](./candidates.md). Open
issues are the rest. [`stability.md`](./stability.md) says what the public contract
covers and how a part of it is retired; since 0.15.0 it also lists the `unstable`
subcommands, which work but carry no promise of shape (`gates marker check-remote`,
`gates usage show`, `gates approval policy`). 1.0 follows 0.15.0. Until then the plugin
stays 0.x, and a removal may ship in a minor release with its migration steps.

So a missing feature is likely *coming*, or out of scope by the rejection test. A
gate that commits on red, an agent that merges on its own, or a session brief that
offers a command that does not resolve is *broken*. Report it with
`/gatedloop:feedback` or a GitHub issue.
