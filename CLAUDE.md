# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repository is

gatedloop is a **Claude Code plugin**, not an application. Its deliverable is prompt
assets (commands, skills, agents), hook scripts, and one Python shim. There is no
build step, no package manager and no dependency install. "Editing the product"
means editing markdown prompts, `hooks/*.sh`, or `bin/gates`. The one vendored
dependency is `vendor/pyyaml/`, the YAML parser the shim reads every file with,
kept byte-identical to its pinned upstream release.

The one exception is `tests/` — a stdlib-only `unittest` suite covering the shim
(`bin/gates`) and the hook scripts, which it drives with real git repositories and
worktrees. It began with the manifest parser, whose branching code
was where a silent defect hid. Branching Python is
unit-tested; prompts are not. Tests set `CLAUDECODE` explicitly rather than inheriting
it, so they behave the same locally and in CI.

Prompts are checked a different way, and not by `ci`: `evals/` holds seven model-graded
cases for the implementer, the test author and the convention review (halt rather than
guess, stop before the merge, never edit an authored test, cite the rule), run on demand
and at release by `python3.13 scripts/eval-prompts` (about $4 a full run; needs a model
credential). It grades outcomes in files, so a reworded prompt that keeps the behaviour
passes, and a case passes on 2 of 3 runs. It catches a regression in those promises and
says nothing about the rest of the prompts: convention review is still the gate for
their wording, and a green `ci` still says nothing about whether a prompt is right.

## Commands

Everything is exercised by running the shim or the OpenSpec CLI directly. `bin/gates` starts with a `sh` launcher that picks the Python interpreter (at or above the floor in `PYTHON_FLOOR`) before any Python runs.

```bash
python3.13 -m unittest discover -s tests   # the whole suite, serially (~14 min)
python3.13 scripts/test-parallel          # the same suite, one process per module (~3 min); what `ci` runs
python3.13 scripts/test-parallel --affected   # only modules the branch's changes reach; a surface's scoped `ci`
PATH=<scratch>/os241/node_modules/.bin:$PATH python3.13 scripts/test-parallel   # the suite against OpenSpec 2.x: an isolated `npm i --prefix <scratch>/os241 @fission-ai/openspec@2.4.1` first on PATH; never change the global install
python3.13 scripts/eval-prompts           # the model-graded prompt evals under evals/ (~$4; never run by ci)
./bin/gates validate               # validate a .gates.yaml (exits 1 with all errors listed)
./bin/gates run ci                 # run a declared gate, exit with its code
./bin/gates surfaces               # which surfaces are hot for the current diff
./bin/gates rules                  # which rule-ids apply to the current diff
./bin/gates init                   # drop templates/gates.yaml.template as .gates.yaml
python3.13 tests/test_contract.py --write   # rewrite tests/contract.json after an intended change to the public surface

openspec list --json              # active changes (the session brief + most commands read this)
openspec status --change <name> --json
openspec instructions <artifact> --change <name> --json
```

- **This repo now has its own `.gates.yaml`** and runs its own loop. It had none
  for a real reason — the deliverable is prompts, and prompts have no oracle — which
  changed once `tests/` gave the shim one. Read the manifest's header before trusting
  a green: `ci` covers the branching Python and the plugin manifest only. It says
  nothing about whether a prompt is right, and must not be grown into a proxy for
  prompt review. Convention review remains the only meaningful gate on the `prompts`
  surface.
- In an *installed* plugin, `bin/` is on the Bash tool's PATH, so adopters type
  `gates …`. Inside this repo, use `./bin/gates`.
- To test the plugin end-to-end: `/plugin marketplace add <local path or tessellate-space/gatedloop>`
  then `/plugin install gatedloop`. Hook changes require a new session to take effect.
- **Releasing** — `python3.13 scripts/release status` shows what shipped since the
  latest `v*` tag; then the **docs pass**: `/release-docs` (a project command in
  `.claude/commands/`, never shipped) reconciles README, SETUP, AUTOMATION, the
  status page and this file with the archived changes and opens a docs PR, which
  is reviewed and merged; `scripts/release docs` checks README/SETUP mention every
  shipped command, agent, skill, `gates` subcommand, gate and manifest key (and
  nothing removed), and `cut` refuses while it reports a gap. `cut
  <patch|minor|major>` bumps all three version fields and drafts a `CHANGELOG.md`
  section; review and edit it, then `publish` commits, tags and creates the
  GitHub release; it refuses inside an agent session and prints the commands to run
  from a terminal outside one. `check` (run by `ci`) keeps the three
  fields in agreement. Releases are batched and the maintainer decides when;
  adopters get a change only on a version bump. A project-level SessionStart
  hook in `.claude/settings.json` (this repo only, never `hooks/hooks.json`)
  says when one is due. Full procedure: `RELEASING.md`.
- The SessionStart hook can be run standalone: `bash hooks/session-brief.sh` (it
  prints SessionStart `additionalContext` JSON; with no OpenSpec it offers onboarding
  rather than a menu, and it gates every entry on the command being installed).

## Architecture

### Two delegated axes, one owned loop

The whole design follows from refusing to own two kinds of variation:

- **Axis A — what varies by project** (test/build/probe commands, conventions):
  answered by the adopter's `.gates.yaml`.
- **Axis B — what varies by kind of work** (which artifacts, in what order):
  answered by an OpenSpec schema, selected per change in `.openspec.yaml`.

gatedloop owns only the loop between them: `tasks.md` → gated atomic commits →
verify → live self-check → verified on main. OpenSpec is a hard prerequisite, not
a variable.

### The gate contract (the core abstraction)

Shipped prompts never name a real command. They call **abstract gate names**
through the shim and read the exit code:

| Gate | Required | Called at | Blocking |
|---|---|---|---|
| `ci` | **yes** | before every commit | yes |
| `unit` | no | inner red→green loop | — |
| `integration` | no | after implementation tasks | — |
| `verify` | no | change completion | — |
| `live-check` | no (per surface) | change completion | yes |
| `eval` | no | change completion | advisory only |
| `confirm` | no | merge step 5 (merged tree) | yes |

An *undeclared optional* gate is skipped cleanly (exit 0, not a failure); a missing
**required** gate fails loud at `gates validate`. See `schema/gates.schema.json`
for the manifest's authoritative shape and `SETUP.md` for the adopter-facing contract.

### Surfaces and the "hot set"

`surfaces[]` maps globs → `rules` + `live-check`. The changed-file set selects the
hot surfaces, and that one selection drives **two** things: the convention-review
scope (union of hot `rules`) and which live-check probes run. This selection is done
in `bin/gates` — deterministically, in code — precisely so an agent reading YAML
can't silently skip a blocking gate. The *judgement* (convention review) stays an
LLM; the *selection* does not.

### How the components compose

```
openspec-explore      → thinking only, never implements        ┐ upstream's,
openspec-propose      → openspec new change + artifacts        │ not ours —
openspec-apply-change → walks a task list, ungated             │ we ship no
openspec-sync-specs   → push edited specs back                 ┘ copy of these
(OpenSpec's skills; `/opsx:*` on 1.x)
/gatedloop:tdd-apply → skills/tdd-apply/SKILL.md — the loop itself
      per task: red (gates run unit) → green → gate → atomic commit
      gate = gates run ci green AND convention-review agent clean
      completion: gates run verify → gates run live-check (blocking) → squash-merge
/gatedloop:propose   → openspec-propose authors; this adds the plan branch, the plan loop
                      (gates plan check always; under loop.plan-preflight: run, rounds of
                      plan review → preflight test author → dry-run handoff → authored-set review),
                      commit and PR
/gatedloop:merge     → gates merge <change>: prove the head, squash, ci, confirm, archive, one push
                      (pull-request mode: publish gatedloop/* statuses and hand the PR to the forge)
/gatedloop:upgrade   → walk the settings a new plugin version asks this project to decide
/gatedloop:planner   → propose in its own worktree, run the plan loop, send `gates handoff`'s payload;
                      never implements
/gatedloop:orchestrator → verify each handoff, dispatch lanes, merge and archive
/gatedloop:archive   → delegates to openspec-archive-change, then commits the move
```

- `agents/test-author.md` (Sonnet) writes every task's failing tests for the whole change
  before implementation starts; the tests are held, placed per task and locked, and a
  red run is enforced after placement (`gates tests …`), on the task's oracle gate: the
  `[oracle: …]` tag ending its `tasks.md` line, `unit` when untagged. The author reads no
  existing test except those a tag's `rewrites: <path>` clause names, which its brief prints
  from `HEAD` and the lock then holds as authored. A `[oracle: <gate> preserve]` task (a
  refactor) gets no tests, and the lock refuses any change to a test path while it runs.
  `agents/merge-runner.md` (Sonnet) runs `gates merge` for an orchestrator.
- `agents/tdd-implementer.md` (Sonnet) runs that same skill autonomously. It differs
  in four load-bearing ways: it cannot ask the user (HALTs instead of guessing), it
  is resumable because **done ⟺ committed** (a task's `[x]` flip is committed with
  its code), it always halts with a clean tree at a task boundary, and it **stops
  before the merge**.
- `agents/plan-review.md` (Opus, read-only) reads a plan cold before approval, through one
  lens per run (`rules/plan-lenses.md`, selected by `gates plan brief`), and reads only the
  code the brief names; every finding cites `<lens-id> #<n>`. Its `gatedloop.blast-radius`
  lens returns only the tier JSON (`schema/plan-tier.schema.json`). The tier's floor is
  computed in `bin/gates` (`gates plan tier`); a classifier, built-in or an adopter's bound
  command, may only raise it. The loop's rows (`plan-round`, `plan-review`) are a record
  and never gate approval, handoff or merge. Its held tests live in the ignored
  `.gatedloop/out/preflight/<change>/`, snapshotted to `gatedloop/preflight/<change>` by
  `gates plan save`, whose tree the approval covers (`x-gatedloop-preflight-tree`); after
  approval `gates tests adopt` writes them into the holding area instead of authoring them
  again, and the branch is deleted once the change is archived.
- `agents/convention-review.md` (Sonnet, read-only) is deliberately cheap: diff →
  `gates rules` → read only those rules → judge. Under ~10 tool calls; every
  finding cites its rule-id. It starts without `CLAUDE.md` (`omitClaudeMd`),
  `hooks/gate-reviewer-bash.sh` holds its Bash to a read-only allowlist (with a
  `cd <absolute worktree path> && ` prefix only into the lane its brief names as
  `lane: <path>`), and a `SubagentStop` hook records its provenance, so each `review`
  row says `via: subagent` or `via: inline`; the hook reads the verdict from the
  reviewer's hand-back message when the host returns its reply through one.
- `skills/verify/SKILL.md` is the pre-archive gate: spec `#### Scenario:` →
  acceptance coverage, then `gates run verify`. It reports; it never fixes.
- `hooks/session-brief.sh` + `hooks/_session_brief.py` inject a tailored menu at
  SessionStart; `commands/start.md` is the manual equivalent of the same brief.

### One branch per change

Branch name = change name. Every task commit lands there; squash-merge to `main` at
completion. Never branch per task. OpenSpec git discipline: **propose on `main`**
(from a branch, OpenSpec loses sight of other in-flight changes) and **merge before
archive**.

## Conventions for this repo's own code

This repo's rules live in `docs/conventions.md`, its `conventions.rules-doc` — each
`### <id>` is a stable rule-id that `gates rules` resolves and a review finding cites.
`openspec/config.yaml`'s `rules:` block is generated from it, and `gates validate`
fails on drift. The load-bearing ones:

- **stack-agnostic-prompts** — no project-specific tool name (pytest, npm test,
  keycloak, shadcn, …) may appear in a shipped prompt. All invocation goes through
  `gates run <gate>`. This is the single most important rule in the repo.
- **zero-dep-shim** — `bin/gates` is the Python standard library plus its pinned,
  bundled parser (`vendor/pyyaml`), loaded only through `_bundled_yaml()`. Never add a
  runtime install or an unbundled third-party dependency.
- **plugin-relative-paths** — reference bundled files via `${CLAUDE_PLUGIN_ROOT}`,
  never an absolute path or a `../` escape (the plugin dir is copied to a cache on
  install).
- **no-forked-upstream-assets** — ship nothing that reproduces an upstream OpenSpec or
  community-schema asset; authoring references point at OpenSpec's `openspec-*` skills (`/opsx:*` on 1.x), and `/gatedloop:*` is
  reserved for what has no upstream equivalent. A command may *delegate* to an upstream
  one to add a guarantee (only `commands/archive.md` does) provided it holds no copy of
  the upstream prompt.
- **commands-flat-skills-nested** — commands are flat `.md` files in `commands/`;
  skills are `skills/<name>/SKILL.md`. The plugin name is already the namespace.
- **fail-loud-gates** — validation and marker/gate checks exit non-zero with an
  explicit message. Never silently skip.
- **self-contained-plugin** — nothing reads from outside the plugin root;
  `plugin.json` stays in `.claude-plugin/`, everything else at root.
- **vendored-verbatim** — every file under `vendor/` stays byte-identical to its pinned
  upstream release; change it only by the update procedure in its README.

### The rejection test (scope arbiter)

Before adding a feature, apply the four questions from
`openspec/changes/archive/2026-08-18-reposition-gatedloop/design.md` D2 (also
`docs/conventions.md` `### rejection-test`):

| Question | Verdict | Belongs instead in |
|---|---|---|
| Does it author an artifact? | not ours | an upstream OpenSpec schema |
| Does it know a stack command? | not ours | a gate in `.gates.yaml` |
| Does it make a stated guarantee enforceable? | **ours** | — |
| Does it get a team running faster? | **ours** | — |

"Not ours" means it belongs upstream or in the adopting project — never that it's a
bad idea.

The four are instances of one question, recorded in the same design: **does it move a
phase from `act` to `close`, or move a team up a rung faster?** Authoring an artifact
is a 0→3 move and OpenSpec's; naming a stack command is a binding and the adopter's.
Use the four questions at review speed and the single one when they disagree.

Ideas that pass the test but aren't scheduled live in `docs/candidates.md`, with the
reason for waiting recorded next to the reason for wanting them.

### Where gatedloop sits

OpenSpec adoption is a ladder, and the useful part is its measuring stick: each SDLC
phase scores 0–4 — `none`, `advise`, `observe`, `act`, `close` — across three levels.
**Rookie** is install and go. **Intermediate** is forking a schema and writing the
constitution in `config.yaml`. **Advanced** is subagents running unattended,
hook-enforced gates, and oracles — and the honest answer to "how do I get a gate?" is
that the gate only exists because a team builds one.

**gatedloop is that advanced rung, prefabricated.** Two owned jobs follow: **climb**
(onboarding, `gates-init`, workflow packs, pack inspection) and **close** (the loop,
the subagents, the enforcement). Three terms come with it and are used deliberately —
a **gate** is the required checkpoint, an **oracle** is the machine-readable verdict
it reads back (which is why the contract is an exit code and nothing else), and a
**hook** is what makes the gate non-optional.

## In-flight work

`openspec list --json` is the source; this list is a snapshot from 0.16.0. Read a
change's `design.md` before touching the area it covers.

- **`sync-attempt-charging`** — a gate run on a pure sync of the merge target into a
  change branch is not charged to the started task's attempt budget, and `gates sync
  accept-red` records a known red so that sync, and only it, can commit (#367, #370).
- **`harden-review-locks`** — the reviewer's Bash hook, its lane prefix and the
  off-branch held-test check judge a command or path as bash and git see it, so
  expansion, symlinks and quoted paths cannot walk around them (#398, #399, #400).

Ideas that pass the rejection test but aren't scheduled live in `docs/candidates.md`.

The five upstream community schemas live at
<https://github.com/intent-driven-dev/openspec-schemas>; `spec-driven` is bundled
with the CLI, which is why `openspec schemas` lists only one in a fresh project.

The reasoning behind the boundary is in the archived `reposition-specloop` design.
