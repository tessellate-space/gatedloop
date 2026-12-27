# gatedloop setup — the integration contract

gatedloop ships the **process** (the loop, agents, skills, session brief, the `gates` shim). Your project provides the **bindings**. This document is the contract between them, and it covers both things gatedloop owns: **getting a project onto the loop** (`/gatedloop:gates-init` and this document) and **running it** (everything after). Onboarding is not a smaller version of the real product — setup friction is the main reason a project never reaches a working spec-driven loop at all, so it gets the same weight here as enforcement does.

gatedloop does not author artifacts — OpenSpec does, through its own `openspec-*` skills (`/opsx:` commands on OpenSpec 1.x), and keeps them current. gatedloop runs the gated loop over what they produce. That split is why the first prerequisite below is two things rather than one.

## Prerequisites

1. **OpenSpec, initialized *with its Claude Code integration*:**

   ```bash
   openspec init --tools claude     # creates openspec/ and OpenSpec's authoring skills (1.x: also .claude/commands/opsx/*)
   ```

   Supported: OpenSpec `1.14.3` to `2.4.1`, on macOS or Linux (Windows is not supported; the hooks are bash). [`docs/stability.md`](./docs/stability.md) declares the range, and `gates doctor` warns outside it. OpenSpec's npm install needs Node.js 22.12+ from 1.16; the standalone binary doesn't. `gates openspec steps` reports whether OpenSpec's five authoring steps resolve for Claude Code (exit 0 when they all do).

   Non-negotiable — the workflow is built around it. `openspec list --json` working proves the first half; `gates openspec steps` exiting 0 proves the second. Without the `--tools claude` half you get the CLI but no way to author a change, and the loop has nothing to consume. `/gatedloop:gates-init` checks both and offers to fix the second.
   The loop needs four things from it:

   | The loop uses | Without it |
   |---|---|
   | A task list (`tasks.md`, `- [ ]` checkboxes) | there is no unit of work to check or commit |
   | Machine-readable status (`openspec status --json`) | a stopped run can't find where it left off |
   | Spec scenarios (`specs/**/spec.md`) | tests and `verify` have nothing to check against |
   | Change metadata (`.openspec.yaml`) | there is nowhere to record the approval |

2. **A task runner** — any of `just` / `npm` / `make` / `cargo` / … You write the recipe bodies; gatedloop only calls their names.
3. **Python 3.13+** for the `gates` shim; [How the shim finds its Python](#how-the-shim-finds-its-python) says where it looks. Python only: the plugin bundles its YAML parser (PyYAML 6.0.4, pure Python, nothing to install), and [How the shim reads YAML](#how-the-shim-reads-yaml) lists what that changes for a manifest written for a looser reader.

#### OpenSpec 2.x

OpenSpec 2.x installs skills (`openspec-explore`, `openspec-propose`, and so on) in place of the `/opsx:*` commands. `openspec init --tools claude` installs them globally unless you pass `--scope project`, which `/gatedloop:gates-init` does so that the project's skills are committed with it and every lane resolves the same ones; a global install is also accepted. `openspec update` on a 1.x project deletes `.claude/commands/opsx/`, which gatedloop no longer needs. `gates doctor`'s `openspec-skills` row checks that the five authoring steps resolve, and `gates openspec steps` prints how.

#### How the shim finds its Python

`bin/gates` starts with a small `sh` launcher that picks the interpreter, in this order, and uses the first match:

1. `GATEDLOOP_PYTHON`, when set and non-empty: a path to an executable, never looked up on `PATH`. A value that is not an executable file is an error, not skipped.
2. `python3.13`, then `python3.14` to `python3.20`, on `PATH`.
3. `python3`, when it is at or above the floor.
4. `uv python find --system '>=3.13'`, when `uv` is on `PATH`.

`gates doctor` names the one it found. The quickest install is `uv python install 3.13`; python.org and Homebrew work too. macOS's `/usr/bin/python3` is older than the floor, so a Mac with no other Python needs one of these. If none is found, the shim exits `78` with a message that says where it looked and how to install one; `/gatedloop:gates-init` offers the install.

The `gates` command itself needs no setup: the plugin's `bin/` directory is added to the Bash tool's PATH automatically while gatedloop is enabled, so `gates …` just works once the plugin is installed. Where that injection is missing, gatedloop's SessionStart hook adds a fallback PATH entry (see "Troubleshooting: the plugin is active but `gates` is not found" below).

#### How the shim reads YAML

The shim reads every YAML file (`.gates.yaml`, `openspec/config.yaml`, `.openspec.yaml`, a schema's `schema.yaml`) with one parser: the PyYAML 6.0.4 copy under `vendor/pyyaml/`, loaded by path under a private name, so a `yaml` on your machine is neither used nor disturbed. Earlier releases read a manifest with a minimal built-in parser when PyYAML was absent. These are the differences for a file that parser read:

| Written | The minimal parser read | Now |
|---|---|---|
| multi-line `[...]` flow list | a string plus a stray key | the list |
| `surfaces:` with `- ` items at column 0 | `surfaces: None` (all dropped) | every surface |
| `context: \|` block, then `rules:` | `context: '\|'`, everything after it dropped | both read |
| `cmd: make test#1` | `make test` | `make test#1` |
| `created: 2026-12-16`, an unquoted timestamp | strings | `date` / `datetime` |
| plain multi-line values, `\t`/`''` escapes, anchors, `---` | wrong or dropped | as YAML |
| **Stops parsing** (one line naming the position) | | |
| a tab in indentation, or after `key:` | read leniently | parse error: indent with spaces |
| `match: **/*.py`, `match: [*.md, docs/**]` (a glob starting with `*`) | the glob | parse error: YAML reads `*` as an alias |
| `match: !vendor/**` | the glob | parse error: YAML reads `!` as a tag |
| `ci: npm test && echo "status: ok"`, `ci: make test:` (`: ` or a trailing `:` inside a value) | the command | parse error: mapping values are not allowed here |
| `ci: [ -f Makefile ] && make test`, `ci: &&true` | the command | parse error: an anchor (`&`) inside a flow list or at the start |
| `ci: "make" test`, `ci: 'make' test` | the command | parse error: the quote ends the value |
| a value starting with `@`, `%` or a backtick | the value | parse error: reserved character |
| `ci: "grep '\d+'"` (an escape YAML does not define) | the text with `\d` | parse error: unknown escape character |
| a key repeated in one mapping | the last one kept | parse error: found duplicate key |
| **Silently changes value** | | |
| `on` / `off` / `yes` / `no` as values | strings | booleans |
| `on:` / `yes:` as a key | the key `'on'` | the key `True` |
| a key `1.1` | `'1.1'` | the float `1.1` |
| `1:30`, `12:30:00` (unquoted, colon-separated digits) | strings | `90`, `45000` (base 60) |
| `010`, `012`, `0x1F` | `10`, `12`, `'0x1F'` | `8`, `10`, `31` |

Consequences you can hit:

- a surface, rule or gate that was silently ignored now applies, so a review or a gate that never ran now runs and can fail;
- `gates validate` can newly fail on `openspec/config.yaml` drift, on a tab, on an unquoted glob or command from the "stops parsing" rows, or on a repeated key;
- a key, name, glob or rule the shim expects as text now holds a boolean, a number or a date, and `gates validate` fails naming where it is;
- a lane in flight when you upgrade, with a manifest that hits a "stops parsing" row, gets a manifest every command refuses, `gates validate` included. Nothing runs wrongly: the lane halts at its next gate with the one line naming the position, and the fix is to quote the value in `.gates.yaml`.

After upgrading gatedloop, run `gates validate` before resuming a lane.

#### Quoting values in YAML

Quote a value rather than rely on how YAML reads it bare:

- **Start with a special character.** Put a glob, a command or any value that starts with `*`, `!`, `&`, `@`, `%`, `` ` ``, `[`, `{`, `"` or `'`, or holds `: ` or ` #`, in single quotes. Wrong: `match: **/*.py`. Right: `match: '**/*.py'`.
- **Inside single quotes** write a `'` as `''` and nothing else is special. Wrong: `ci: echo "a: b"`. Right: `ci: 'echo "a: b"'`.
- **Double quotes only for an escape** such as `\n`. Wrong: `ci: "grep '\d+'"`. Right: `ci: 'grep ''\d+'''`.
- **Words YAML turns into booleans.** Quote `on`, `off`, `yes`, `no`. Wrong: `mode: off`. Right: `mode: 'off'`.
- **Colon-separated digits.** Wrong: `match: 1:30`. Right: `match: '1:30'`.
- **A key that looks like a number.** Wrong: `1.1: x`. Right: `'1.1': x`.
- **Indent with spaces**, never a tab.

### Troubleshooting: nothing from gatedloop appears at all

`/gatedloop:gates-init` opens with a `gates doctor` preflight that diagnoses the *partially*-wired states — OpenSpec CLI missing or drifted, a stale `gatesVersion`, `gates` not resolving on PATH (its `gates-on-path` row), hooks that need a fresh session. Its `shim-location` row says where the running shim lives: the installed plugin copy (with its version), a checkout, or another path. But there is one failure it structurally cannot reach: if **no** gatedloop command, skill, or session-brief output appears in a session at all, then no command bundled in the plugin — `gates doctor` included — is reachable to report its own absence.

The usual cause is a **config-profile mismatch**. Claude Code supports multiple configuration profiles via the `CLAUDE_CONFIG_DIR` environment variable, and a plugin installed under one profile is entirely invisible under another — no commands, no skills, no session brief, no error. Check it from a **plain shell**, independent of any gatedloop surface:

```bash
echo "$CLAUDE_CONFIG_DIR"          # which profile is active (empty = the default, ~/.claude)
```

Then confirm the plugin is registered under *that* profile (`/plugin` inside Claude Code, or inspect the profile's plugin config). If gatedloop was installed under a different profile than the one the session is using, install or enable it under the active one — no in-session diagnostic can do this for you, because reaching it is exactly what fails.

### Troubleshooting: the plugin is active but `gates` is not found

The other case: gatedloop's commands, skills and session brief all appear, and its hooks fire, but every `gates …` step fails with `gates: command not found` (`which gates` finds nothing). The binary is in the plugin's install directory; it just isn't on the Bash tool's PATH. This has been seen with a non-default `CLAUDE_CONFIG_DIR` (issue #40).

- **The fallback.** When Claude Code gives the SessionStart hook a `CLAUDE_ENV_FILE`, gatedloop's brief appends one line to it that puts the plugin's `bin/` at the *end* of PATH, so a `gates` already on PATH still wins. It takes effect in a **new session**; start one first.
- **By hand.** If a new session doesn't fix it, add the line yourself: `export PATH="$PATH:<plugin root>/bin"`. `CLAUDE_PLUGIN_ROOT` names the plugin root in hook scripts, but it is not set in the Bash tool's environment, so take the directory from `gates doctor` (below). A hard-coded versioned cache path breaks on the next plugin update, so redo it after updating.
- **Diagnosing.** Run the shim by its full path: `gates doctor`'s `gates-on-path` row warns when `gates` doesn't resolve and prints the exact `export` line for the copy you ran. It also says when the `gates` on PATH is a different copy from the one you ran.

## Brownfield: from an unconfigured project to a first green gate

Adding gatedloop to an existing project with none of this yet — no OpenSpec, no `.gates.yaml`. One command per step, in order:

1. `openspec init --tools claude` — creates `openspec/` and OpenSpec's authoring skills. Prerequisite; nothing below works without it.
2. `/gatedloop:gates-init` — detects your task runner from the repo layout, proposes gates + surfaces, offers to write a starter conventions doc, and asks you to confirm anything it can't infer. Writes `.gates.yaml`.
3. `gates validate` — confirms the manifest itself is well-formed (`gates-init` already runs this before finishing, but it's yours to re-run any time you hand-edit).
4. `gates run ci` — confirms whether the gate you just bound currently passes on this project's actual code. `gates-init` runs this once automatically and reports the result either way: **red here is not a setup failure** — a brownfield project commonly binds a gate it doesn't pass yet, and that gap is often exactly why you're adopting gatedloop. The point of this step is that you find out *now*, from onboarding, rather than from a confusing refusal the first time `/gatedloop:tdd-apply` tries to commit.
5. Commit and push `.gates.yaml` and `openspec/` to your main branch.
6. `/openspec-propose <change>` (`/opsx:propose` on 1.x) — author your first change (OpenSpec's job: proposal, specs, design, tasks). `/gatedloop:propose <change>` does the same and also opens a pull request for the plan.
7. Get the plan onto your main branch: merge its pull request, or, working alone, commit it there.
8. Approve it with `gates approval attest <change>`, then **commit and push** what that writes. Use `--pr <n>` for a plan someone else approved in its pull request. Working alone, declare `approval: { plan: self }` and use `--merged <n>` or `--local` ("The declared approval policy" below). Until the approval is on the main branch, step 9 is refused; under the default `review` policy only the remote's copy counts.
9. `/gatedloop:tdd-apply <change>` — run the gated loop over it. When every check passes it **merges and pushes on its own**, unless you declare `approval.acceptance` or pull-request mode.

If you made the repository with `git init` rather than `git clone`, run `git remote set-head origin --auto` once. Without it gatedloop doesn't know your remote's main branch, and `gates merge` updates your local one without pushing.

Steps 2–4 are what `/gatedloop:gates-init` does end to end; running it once takes you from step 1 to step 5's starting line.

## The two things you configure, in order

1. **Select a workflow schema** — decides *which artifacts* a change produces and in what order (proposal → specs → design → tasks, or a different shape entirely). Defaults to `spec-driven`, set in `openspec/config.yaml`'s `schema:` key; fork or install a different one when the default doesn't fit ("Changing how artifacts are authored" below). Do this first: it decides what a change's `tasks.md` even looks like, and the gate manifest has no say over that.
2. **Write `.gates.yaml`** — your gate commands and surfaces, detailed below. This is the only file gatedloop itself reads.

## The manifest: `.gates.yaml`

The single file you own. Three ways to create it, most-assisted first:

1. **Guided (recommended) — `/gatedloop:gates-init` inside Claude Code.** Detects your task runner, proposes gates + surfaces from your layout, and **asks you** (via question prompts) for anything it can't confidently infer — always pinning down the required `ci` gate before it finishes. Writes real commands, validates, and hands you a working manifest.
2. **Starter file — `gates init`.** Drops `templates/gates.yaml.template` at your repo root as `.gates.yaml` for you to fill in by hand. No agent needed.
3. **Manual.** Copy `templates/gates.yaml.template` yourself.

Whichever you use, finish with:

```bash
gates validate       # fails loud on a missing required gate or a dangling rule-id
```

### `gates` — abstract name → command
The workflow runs `gates run <gate>` and reads its **oracle**. Three terms, used deliberately from here on:

- **Gate** — a required checkpoint a change must pass (`ci`, `live-check`, …).
- **Oracle** — the machine-readable verdict a gate reads back. Concretely, an exit code — never a human's memory of having checked, and never a summary a model could talk itself out of. This is why `gates run <gate>` never inspects the command's body or its output, only whether it exited 0: an exit code is the one verdict shape that can't be argued with.
- **Hook** — what runs the gate automatically, so passing it isn't optional. (Today that's a documented step in a skill/agent's own instructions; hook-*enforced* gates — where the harness itself denies the next action on a red oracle — are `harden-unattended-loop`'s job.)

`gates run <gate>` never inspects the command's body, so any runner works.

| Gate | Required? | Called at | Meaning |
|---|---|---|---|
| `ci` | **yes** | per-task, before every commit | Aggregate build/test oracle — one exit code = "safe to commit". |
| `unit` | no | inner red→green loop | Fast unit tests. |
| `integration` | no | after tasks | Integration/API suite derived from specs. |
| `verify` | no | change completion | Spec → behavior/acceptance check. |
| `live-check` | no (per surface) | change completion (BLOCKING) | Runtime probe; runs every hot surface's `live-check`. |
| `eval` | no | change completion (ADVISORY) | Scored pipeline; `{dataset}`/`{score}` filled from `gates run eval <dataset> <score>`. Never blocks. |
| `confirm` | no | the merge step's step 5, on the merged tree (BLOCKING) | Your "bring the merged tree up and smoke it" recipe. A red or exit-75 `confirm` stops the merge before anything is pushed; undeclared, step 5 is skipped with a note. A surface may scope it over the merged diff ("Scoped `ci`/`unit`/`confirm`"), and its row records the scope that ran. |

Optional gates that are absent are **skipped cleanly** — not an error. A missing **required** gate (`ci`) fails loud at `gates validate`.

**A blocking gate's runner must:**
- fail on an undefined test, or one skipped for a missing implementation — a skipped scenario that exits 0 reads as a pass;
- not retry a failure to green — a retry that passes hides a flaky test on a blocking path;
- keep model-dependent checks under `eval`, never under `ci`, `verify` or `live-check`.

Only your runner's configuration can honour this. gatedloop documents it and does not enforce it: `gates validate` can't inspect a command string for runner flags without naming a stack.

**The exit codes `gates run` owns.** A gate exits with its command's own code — 0 is
green, anything else is red — except for two reserved codes. **75** is the one the shim itself uses when the
gate body **never ran**. It has two causes, told apart by the first line the
shim prints and by the ledger row's `precondition` field:

| First line begins | Cause | Ledger row | What the loop does |
|---|---|---|---|
| `gatedloop: precondition '<cmd>' failed` | a declared `requires` failed (below) | `precondition: "<cmd>"` | halts: the environment is absent, never the code |
| `gatedloop: lock busy` | a serialized gate's lock stayed held past `concurrency.max-wait-seconds` (below) | `precondition: "lock-busy"` | re-runs the identical command, at most three times, then halts with cause `environment` |

Both prefixes are stable. `gates lock status` shows who holds a serialized gate's lock.

The second reserved code, **78**, comes from the launcher before any Python runs, writes no ledger row, and means no interpreter at or above the floor was found, so nothing ran.

### Preconditions: a gate/live-check value can declare `requires`

A gate value and a surface's `live-check` value both accept a mapping form
alongside the plain command string:

```yaml
gates:
  integration: { run: "just it", requires: "just stack-check" }
```

`run` is the command that used to be the whole value; a scalar string is
still fully equivalent to `{run: <that string>}` and behaves byte-for-byte
as before — this is purely additive. `requires` is optional and is itself
just a command whose body the shim never inspects, same as `run`.

When `requires` is declared, `gates run <gate>` executes it **first**. If it
exits 0, the gate body runs exactly as it always has. If it exits non-zero,
the shim reports `gatedloop: precondition '<cmd>' failed (exit N) — gate
'<gate>' was not run`, **never runs the gate body**, writes no marker, and
exits with the **reserved code 75** — distinct from both a green run (0) and
an ordinary gate failure (whatever the gate body itself returns). A
precondition failure is not a verdict on your code; it means the environment
the gate needs isn't up. The loop (`tdd-apply`, `tdd-implementer`) treats
this exit 75 as "fix or boot the environment, never the code" — it does not retry
the gate unchanged and does not investigate the report as a test failure.

The same `requires` field is supported on a surface's `live-check`; when
`gates run live-check` selects a hot surface whose `requires` fails, no probe
body runs **for any hot surface** (a partial "some probes ran" state on a
down environment would be its own source of ambiguity), no marker is
written, and the run exits 75.

**Exit code 75 is reserved once you declare `requires`** (or serialize a gate:
a lock wait that reaches its bound exits 75 too, see `concurrency` below). If your own gate
or probe body also happens to exit 75 on its own failure, that's an accepted
collision (the two are still distinguishable: the stderr line and the ledger
row's `outcome` field name which one happened) — but avoid relying on 75 as
your gate body's own meaningful exit code.

**Write `requires` as a fast probe, not a suite.** It runs before every
invocation of the gate it guards, so a slow or hanging precondition delays
every run. A cheap connectivity/health check is the intent; re-running your
test suite as a "precondition" defeats the point.

**A warm-up belongs in `requires` too.** A `requires` command may *prepare* the
environment as well as probe it, provided it is idempotent and exits 0 once the
environment is ready: a first-request warm-up of a freshly started stack, for
example, so a cold lane's first end-to-end scenario doesn't fail on start-up. It
runs **before** the gate's verdict, so it is not a retry: nothing is re-run after a
failure, and a red gate body stays red. A cold-lane warm-up for `confirm` or a
`live-check` goes here, never in a loop that re-runs the gate until it passes.

### `concurrency` — serialized gates, and the bound on their wait

`concurrency.serialize` names gates (or `live-check`) that `gates run` serializes
machine-wide across every worktree of the repo, with a lock held only around the gate
command ([`docs/worktree-lanes.md`](docs/worktree-lanes.md)). A run that finds the
lock held prints one waiting line at once and then at most one every 30 s, each naming
the holder's pid, whether it is alive, how long it has held the lock, and how long
this run has waited.

```yaml
concurrency:
  serialize: [ci]
  max-wait-seconds: 480   # optional; a positive integer, default 480
  merge-wait-seconds: 900 # optional; gates merge's own waits, default max-wait-seconds
```

The wait is bounded by `concurrency.max-wait-seconds`. 480 keeps a wait below the
host's 600 s tool-call cap, which would otherwise background the gate. When the bound
is reached, the gate command never runs: the shim prints a line beginning with the
stable prefix **`gatedloop: lock busy`**, writes a ledger row with `outcome:
"precondition-failed"` and `precondition: "lock-busy"`, and exits **75**. That is the
same "try again" exit as a failed `requires`, and the prefix is what tells them apart:
the loop re-runs the identical command on `gatedloop: lock busy` (at most three times,
then halts with cause `environment`), and halts at once on any other exit 75.

`gates lock status` shows, for each serialized gate, whether its lock is free or held,
and if held, by which pid, for how long, and whether that pid is alive (`--json` for
the same data as one document). It probes the lock itself, so a lock whose metadata
names an exited pid but that nobody holds reads as free. A live holder past an hour is
flagged "possibly hung", with a `ps` command to inspect it. gatedloop never terminates
a holder: a crashed one frees the lock with its file descriptors, and a hung one is a
human's call.

One more lock exists that you never declare: **`merge`**. The merge step holds it for
its whole run, because two local merges into one target from one machine can't both
be right, so it is always serialized and bounded by the same
`concurrency.max-wait-seconds`. A busy one is the same `gatedloop: lock busy` exit 75.
`gates lock status` lists it once it has ever been taken.

**A waiting merge goes first.** When `gates merge` waits on a serialized gate's lock —
`ci` at its step 3, `confirm` at step 5 — it holds a **priority claim** beside the lock
file (`<gate>.lock.priority`, naming its pid). Every other waiter that sees a live claim
keeps waiting, even once the lock comes free, so the merge takes it next; the run in
progress is never interrupted, so the merge waits at most for that one run. A claim whose
pid is dead is ignored and removed by the next waiter that sees it. Merges are themselves
serialized by the `merge` lock, so at most one claim exists per gate. `gates lock status`
shows it on the gate's line (`ci: held by pid N (alive) for 3m12s; merge pid M waiting
with priority`, and a `priority_pid` field under `--json`).

The merge's own wait on those locks is bounded by **`concurrency.merge-wait-seconds`**, a
positive integer that defaults to `max-wait-seconds`. Since the merge waits for one
holder's run, raise it alone when your full `ci` outlasts the general bound. The `merge`
lock itself keeps `max-wait-seconds`.

### `surfaces` — glob → rules + live-check
A change's touched files decide which surfaces are **hot**. The hot set drives two things at once:
- **convention review scope** — the union of the hot surfaces' `rules`.
- **live self-check** — every hot surface's `live-check` command.

```yaml
surfaces:
  - name: backend
    match: "backend/app/**"        # a glob, or a list of globs
    rules: [layering, routers-never-query-db]
    live-check: "just smoke"
```

No distinct areas? One catch-all surface: `match: "**"`.

**A surface may declare its blast radius: `blast-radius: high | normal`** (default `normal`). It is your word for "this surface matters", and it says what it measures, not what it triggers: a plan that names a path on a `high` surface gets a full plan-tier floor (see the plan tier below). It is also how your public contract reaches the floor: mark the surface that covers it. `gates validate` refuses any other value, naming the surface, and `gates surfaces` shows `blast-radius=<value>` on a hot surface that declares one.
```yaml
  - name: contract
    match: ["api/schema/**", "docs/public-api.md"]
    blast-radius: high
```

**Identically-spelled `live-check` commands run once per invocation.** If two
hot surfaces bind the exact same command string, that is one recipe, not two —
string equality *is* recipe identity, since the manifest binds plain commands
rather than some richer identity (a hash of an expanded command, env, cwd).
The one execution is attributed to every surface that binds it in the log
(`live-check [frontend, e2e]`), and running it twice could never report *less*
than the truth — only more, which is exactly how a non-idempotent suite's
flake would get double-counted as two independent failures instead of one. If
two surfaces want the same suite spelled differently, that is two declared
recipes, and running both is the declared meaning — spell it once and share it
across surfaces if that isn't what you want.

**Glob matching is fail-hot, by design.** Matching is `fnmatch`, and `fnmatch`'s
`*` crosses path separators — so `match: "*.md"` also matches `docs/deep/x.md`,
not only a top-level `x.md`. This is the documented contract, not a bug to
route around: the one direction of error the shim permits is a surface running
**hotter** than its glob's literal, path-separator-exact reading — more rules
apply, more live-checks run — never colder. A narrower matcher would risk the
opposite (a real change silently missing its surface), which is the failure
this design refuses to introduce for the sake of glob precision. Write globs
assuming this reach (`"backend/app/**"` also matches nested paths you didn't
expect) and rely on file review, not the glob's specificity, for anything
that must not be treated as hot.

**Brace alternation (`{a,b}`) is expanded, not treated as a literal.**
`match: "{bin,tests}/**"` selects the union of `bin/**` and `tests/**` —
multiple groups and a group nested inside another both expand to the full
cross product of their alternatives. Before this, a brace pattern silently
matched nothing (`fnmatch` treats `{` as a literal character), a bug this
release fixes; if you already wrote a brace glob expecting it to select,
it now genuinely does — the same **err-hot** direction as the paragraph
above, so this can only *enlarge* a hot set (more rules, more live-checks),
never shrink one. The supported subset is one or more `{comma,separated}`
groups, with nesting; there is no numeric range (`{1..9}`) and no escaping.
An unbalanced `{`, an empty group (`{}`), or an empty alternative
(`{a,,b}`) is rejected — fails `gates validate` loud, naming the surface
and the offending pattern, rather than silently matching nothing.

### `rules` — id or inline prose
Each `rules:` entry is either:
- a **rule-id** resolved against `conventions.rules-doc` (recommended — single source of prose, stable handle to cite in findings), or
- **inline prose** (an escape hatch for projects with no addressable rules-doc).

A rule-id that doesn't resolve in the rules-doc fails loud at `gates validate`.

### `conventions.rules-doc`
Path to your canonical conventions document — a standalone file with `### <rule-id>` sections. Start from `templates/rules-doc.template.md`. **Never point this at `openspec/config.yaml`**: its own `rules:` key is a different, incompatible shape (a mapping of artifact id → array of strings, consumed by OpenSpec's artifact steps) — using it as a hand-written rules-doc is exactly what silently disabled convention review on gatedloop's own repo before `reposition-gatedloop` fixed it. If your project uses OpenSpec, give a rule an `Applies to: <artifact-id>` line and run `gates conventions sync` to *generate* `openspec/config.yaml`'s `rules:` from your rules-doc instead of writing it by hand.

Layering rules (what counts as domain and I/O, where interfaces and their fakes live) are the ones the loop consults before writing code: its red step reads your rules for the paths a task touches before it classifies code or chooses a seam, and halts rather than invent a seam no rule or design defines.

**One rule is built in.** `gatedloop.test-quality` ships inside the plugin (`rules/loop-rules.md`), and `gates rules` lists it for every diff, so convention review always holds the tests a change adds or changes to it. You don't declare it. Where one of your own rules contradicts one of its items, yours wins.

**Test conventions are `Applies to: tests` rules.** Tag a rule `Applies to: tests` for how your project writes tests — where they live and how they are named, the shared fixtures to build on, what may be faked. Like `code`, it is review-only (`gates conventions sync` never emits it), and `gates rules` lists it for every diff whatever surfaces are hot. The test author reads the same rules through `gates tests brief`. `/gatedloop:gates-init` step 6 drafts them from your existing material.

### `loop.test-author` — who writes a change's tests
```yaml
loop:
  test-author: separate   # default; or `inline`
```
A change's failing tests are written **once per change, before its first task**, by an agent that does not implement it (`split-test-author`). Under `separate` (the default, also when the block is absent) that is the `test-author` agent (Sonnet), dispatched by whoever dispatches the implementer: the interactive or headless `/gatedloop:tdd-apply` session does it itself; a session spawning `tdd-implementer` dispatches it first; an orchestrator dispatches it per change, before the lane. It is always a sibling of the implementer, never a child, and an implementer started under `separate` with no authored tests halts with `missing-oracle` rather than writing its own. Under `inline` the implementer runs the same authoring phase itself, bound by the same lock — only the author's independence is lost, and `gates stats --outcomes` reports it. Any other value fails `gates validate`.

The authoring phase:
1. The author reads `gates tests brief <change>` — the change's artifacts and task lines, each task's declared oracle (or that the author decides, for an untagged task), your `tests` rules, each task's surface rules, the built-in rule, the command `unit` is bound to (printed, never run), existing test *paths* near each task's code, and your shared fixtures. It reads public interfaces, never function bodies and never the contents of existing tests.
2. It writes every task's tests into the **holding area**, `.gatedloop/authored/<change>/<N.M>/<real path>.authored` (the full intended file after that task), or `<N.M>/NO-TESTS` with a reason for a task that changes no behaviour. A task whose tests **all** pin behaviour the tree already has (characterization tests before a refactor, a guard for output the task must not change) also gets `<N.M>/CHARACTERIZATION` with its reason, beside its tests; a task with both `CHARACTERIZATION` and `NO-TESTS` is refused at handoff. A task mixing new red tests with such guards needs no declaration. The `.authored` suffix means no test runner discovers them, so `ci` stays green while they are committed.
3. `gates tests handoff <change>` records every blob in the ledger; convention review checks the whole set once (`gates review record … --scope authored`); the holding area and the ledger are committed as `author tests: <change>`. Once a task is placed, its holding directory is empty, so a later full handoff would drop it: `gates tests handoff` without `--task` then refuses, naming the placed task, and the tasks being re-authored are handed off with `--task <N.M>`. A per-task handoff of a task whose holding directory is empty or absent, that is behaviour-free in the recorded handoff and has no placement in force, writes its recorded reason back to `NO-TESTS` and records no row, since nothing was re-authored; it refuses, writing nothing, when the plan's tag now contradicts the reason.

**A preflight authors into a store, not the holding area.** Before a plan is approved, a plan loop runs the test author against the plan to surface what the real run would object to. That run never touches the holding area:
- `gates tests brief <change> --preflight` creates the **preflight store**, `.gatedloop/out/preflight/<change>/` (`authored/` in the holding area's layout, `reports/`, `digests.json`), and prints `authored/` as the place to write. The store is ignored by git because `.gatedloop/out/` ignores itself (no `.gitignore` entry needed), and log rotation leaves it alone.
- **Reuse across rounds.** The brief's "Preflight reuse" section compares each task's digest (its task line with its tag, the lines indented under the task line, its declared rewrites' copies, and the brief's change-wide content: the design, the spec deltas, the change's supporting files, your `tests` rules and the runner) with `digests.json`. The lines indented under the task line are the non-blank lines after it indented deeper than it, up to the next task line, a heading or a line indented no deeper; each is compared stripped and with its checkbox unticked, so ticking or re-indenting one moves nothing. The change's supporting files are what git's index lists under `openspec/changes/<change>/` beyond `proposal.md`, `design.md`, `tasks.md`, the spec deltas and dot-named paths (a staged `features/*.feature`, say); untracked and ignored files are not supporting files, so stage a new one for it to count. A declared rewrite is read on the change's own branch (`refs/heads/<change>`, else `refs/remotes/origin/<change>`) when that branch holds the path, and at `HEAD` otherwise, so a preflight brief, digest and dry run see the copy the lane will rewrite, while a real handoff reads `HEAD`. A task is **stale** when its digest moved or is absent, or when it holds a path a stale task also holds; the author re-authors only the stale tasks and leaves the **kept** ones as they are. So an amendment confined to task lines, or to the lines indented under them, re-authors only those tasks, and an amendment to the design, a spec or a supporting file re-authors every task.
- `gates tests handoff <change> --dry-run` reads the store and runs every refusal a real handoff runs, under `--task` too, with the same messages and exit status. It skips only the tag comparison with the merge target, and prints a line saying so (on a plan branch the tags are the plan being amended; a real handoff still compares them). A declared rewrite it accepts when the change branch holds the path as well as when `HEAD` does; a real handoff reads `HEAD` alone. It computes the undeclared-overwrite advisories from file existence, writes no ledger row and no git object, needs no approval, and on success writes the current digests to `digests.json` and says what a real handoff would record.
- `gates tests show <change> --preflight` (text, `--json`, `--diff`) reports the store's held tests with no ledger read; each rewrite's counts and diff are taken against the path where the preflight reads it, the change branch or `HEAD`, which `--json` names as the rewrite's `base` and `--diff` names in its labels.

A real `gates tests handoff` keeps reading only `.gatedloop/authored/<change>/`.

**`gates plan check <change>` reports, before approval, what the handoff would refuse after it.** It costs nothing, runs no model and writes nothing, so the propose path runs it whatever `loop.plan-preflight` says. Its findings, each naming its task and path: this change's oracle-tag errors and warnings in `gates validate`'s words (`oracle-error`, `oracle-warning`); under `loop.task-oracle: required`, every untagged task (`untagged`); each `rewrites:` path absent at `HEAD` (`rewrite-absent`), saying so when an earlier task's line names the path, because then that earlier task creates the file and the rewrite cannot be authored against the base; a `rewrites:` path present on the change branch (`refs/heads/<change>`, else `refs/remotes/origin/<change>`) is not `rewrite-absent`, nor an `oracle-warning`; and, under `loop.plan-preflight: run`, for an amendment (the merge target, or `--against <ref>`, already holds the change's `tasks.md`), each task added or retagged since then for which the preflight store holds no current entry (`amendment-untested`), whose detail names the remedy: the test author in preflight mode for that task, ending with `gates tests handoff <change> --dry-run --task <id>`; and each file a writer legitimate under the declared `approval.plan` policy requires and the change lacks (`attest-absent`): under `self`, `.openspec.yaml` and `proposal.md`; under `review`, `.openspec.yaml` and at least one plan artifact. A plan whose schema writes no `proposal.md` needs one under `self`, because `--merged` refuses a plan PR whose merge commit lacks it. A `rewrites:` path that exists but does not look like a test path (a feature file, step definitions, a fixture) is an **advisory**, not a finding, because the handoff does not refuse it: it prints as `advisory: <task> <path>: <detail>` after the findings and does not count. It exits 1 on any finding, 0 with "clean" otherwise (advisories included), and 1 for an unknown change. `--json` prints `{change, preflight, tier, against, findings: [{kind, task, path, detail}], advisories: [{kind, task, path, detail}]}`, where each advisory's kind is `rewrite-not-test-path` and `advisories` is `[]` when there are none.

**`--against <ref>` checks the plan against where the change branch will be cut.** The planner runs `gates plan check <change> --against <target>` before `gates handoff`. The existence checks then run at `<ref>`, and every path the plan names (backticked paths on the task lines and in `design.md`, and every `rewrites:` clause, never the change's own directory) that was modified, deleted or renamed between the plan's base and `<ref>` is a `drift` finding. The base is the latest commit in `<ref>`'s history touching `openspec/changes/<change>/` when `<ref>` holds the change (the approved plan's merge), and `git merge-base HEAD <ref>` otherwise (a plan branch still waiting). A drift finding means "re-read this file against the plan", not "the plan is wrong": send the handoff when the plan still holds, and amend it otherwise. An unresolvable `<ref>` exits 1.

**How deep the loop goes: the plan tier.** Under `loop.plan-preflight: run` a plan gets one of two tiers, and the shim decides which, so an agent under budget pressure cannot quietly pick the cheap path:
- **light** — `gates plan check` plus one plan-review run through `gatedloop.implementability`; a single pass with a budget of one round.
- **full** — the whole loop: every lens, then the test author in preflight mode, the dry run and the authored-set review, with the round budget (`rounds`, default 5).

`gates plan tier <change> [--json]` prints every layer. **Layer 1, the floor**, is computed in code: `full` when any one signal is high, `light` otherwise.

| Signal | High when | Default |
|---|---|---|
| `tasks` | task lines in `tasks.md` reach `full-at.tasks` (a size backstop, not a risk signal) | 20 |
| `files` | repository paths the plan names (backticked, in the proposal, the design and the task lines, never the change's own directory) reach `full-at.files` | 12 |
| `surfaces` | surfaces hot for those paths reach `full-at.surfaces` | 2 |
| `existing-requirements` | a spec delta has a `## MODIFIED`, `## REMOVED` or `## RENAMED Requirements` section | — |
| `costly-oracle` | a task's oracle tag names a gate in `full-at.oracles`, or, while that list is non-empty, carries `rewrites:` | off (empty list) |
| `blast-radius` | a hot surface declares `blast-radius: high` | — |

Gate names are yours, so the shim cannot know which gate is an end-to-end one: list your costly gates (`full-at.oracles: [e2e]`). The thresholds are not calibrated on field data, which is why they are overridable and why every round records its signals. **Layer 2, a classifier**, may only raise the tier (the effective tier is the higher of the floor and its verdict); until a classifier runs, `gates plan tier` reports it as not yet run. **Layer 3, the plan's own line**, is applied last and is never silent: a line `Plan tier: full` in `proposal.md` or `design.md` raises the tier for every round, and `gates plan round --tier full` raises it for one; a line `Plan tier: light — <reason>` lowers it to light whatever raised it, and both files are covered by the approval digest, so the approver reads the reason. A `Plan tier: light` line with no reason lowers nothing and is a `gates plan check` finding (`tier-lower-unreasoned`). `gates plan check --json` carries the same tier object as `tier`: `{floor, signals: [{id, value, threshold, high}], classifier, override: {source, reason}, tier}`, with `source` one of `raised-plan`, `lowered-plan`, `raised-flag` or null.

**Known gap: the floor reads what the plan names.** `files`, `surfaces` and `costly-oracle` read the paths and tags the plan states, so a plan that names fewer paths computes a lower floor; `tasks` and `existing-requirements` do not depend on naming. The classifier reads the plan itself, and the implementability lens treats a task that changes code without naming its files as a finding. Name the files a task changes.

**The plan digest is all a classifier sees.** The shim builds it deterministically, never a prompt, and no classifier receives whole artifacts. Its sections, in priority order: (1) the signals and the floor; (2) the named paths, each with its hot surfaces and `blast-radius`; (3) each spec delta's `## ADDED|MODIFIED|REMOVED|RENAMED Requirements` sections with their requirement titles; (4) the task lines, without checkboxes or oracle tags; (5) the proposal's "What Changes" bullets, first lines only; (6) the design's decision headings (`### D<n>. …`). It is JSON, `{change, floor, signals, paths, spec_deltas, tasks, what_changes, decisions, trimmed}`, measured as the byte length of its compact UTF-8 serialization. `gates plan digest <change>` prints it readably; `--json` prints the compact JSON exactly as a classifier receives it as `digest` (the trailing newline aside), and `--limit <bytes>` builds it at that limit, so `gates plan digest <change> --json --limit <your classifier-input-limit>` shows what your classifier saw. Without `--limit` no limit applies. The same plan always gives the same bytes.

**The limit is yours: `classifier-input-limit`, in bytes (default 48000).** The shim has no tokenizer, so count conservatively: about 2.5 bytes per token, because plan digests are dense with paths and identifiers, which split into more tokens than prose. By that rule 48000 bytes is at most about 19k tokens of state, which leaves headroom under a 32k-token per-question window. For another classifier, take its per-question window in tokens × 2.5 × 0.6. Over the limit, the shim trims from the bottom of the priority list: the decision headings first, then the "What Changes" bullets, then the task lines, each from its last entry up, until the compact JSON fits; `trimmed` names each trimmed section and how many entries it lost (`[{"section": "decisions", "lost": 10}, {"section": "tasks", "lost": 3}]`), and `gates plan tier --json` reports the trim and the digest's hash in its classifier block, so the printed digest can be matched to what was classified.

**Blast radius is asked as typed dimensions, and the shim combines the answers.** The questions live in shipped data, `rules/plan-tier-dimensions.json`, never in a prompt, and both providers (your classifier and the built-in lens) answer the same ones:

| Dimension | Kind | Asks whether the plan… | Raises at |
|---|---|---|---|
| `security-path` | probability | changes an authentication, authorization or security path | 0.5 |
| `persisted-data` | probability | changes persisted data or its format | 0.5 |
| `public-interface` | probability | changes an interface other code or other systems call or read | 0.5 |
| `irreversible` | probability | performs or enables an operation that cannot be undone | 0.5 |
| `overall-tier` | choice (`light`, `full`) | needs the full tier, taken as a whole | `full` |

A verdict is `full` when its own `tier` is `full`, or when any evidence item for a known, enabled dimension meets its threshold (a probability or score at or above it, a choice equal to the raising option); `light` otherwise. `gates plan tier --json`'s classifier block reports the verdict's `tier`, the `combined` result, the dimension that raised it (`raised_by`, or `tier` when the verdict said `full` itself), the verdict's `confidence` and each evidence item with its own. An evidence item naming a dimension the file does not list is ignored and recorded in `unknown_dimensions`. A low confidence never lowers anything: confidences are evidence for the approver and for later calibration. `loop.plan-preflight.dimensions` overrides a dimension's threshold (`persisted-data: 0.3`; for a choice, the raising option) or turns it `off`, for both providers alike. Adding a dimension of your own waits for a later change.

**The built-in lens's verdict goes through `gates plan classify`.** When `gates plan tier` says `classifier: builtin` (no classifier declared, or yours failed), the planner runs the plan-review agent with `--lens gatedloop.blast-radius`, which answers the same dimensions in the same JSON, and passes it to `gates plan classify <change> --verdict <file>`. The shim validates it against `schema/plan-tier.schema.json`: an invalid one exits 1 naming every error and stores nothing, and the planner dispatches the lens again. A valid one is stored in the preflight store as `classifier.json` with the plan's two digests, combined by the same dimension rules, and used by `gates plan tier` only while those digests match: an amendment voids it. When no verdict can be had, `gates plan classify <change> --unavailable <cause>` records the cause, and the effective tier is then the floor.

**Too large to classify cheaply means full, with no call.** When the signals, the floor, the named paths and the spec delta headers alone are over the limit (nothing trimmable is left), the shim runs no classifier and asks for no built-in fallback, sets the effective tier to `full`, and prints and records `classifier: skipped, cause: digest over limit`. That is sound because a classifier only raises: the most any call could do is raise the tier to `full`, so skipping it and taking `full` gives the answer the call could at most have given, and a plan that large is a blast-radius signal in itself.

**A classifier of your own: `loop.plan-preflight.classifier: "<command>"`.** It is a command, not a gate: a gate's contract is its exit code, and a classifier's verdict is the JSON it prints. `gates plan tier` (and `gates plan round`) runs it in the repository root under `classifier-timeout` seconds (default 60), with the shim's own environment passed through unchanged. On stdin it gets `{"digest": <the digest at classifier-input-limit>, "dimensions": <the effective dimensions>}`, the digest exactly as `gates plan digest <change> --json --limit <limit>` prints it. On stdout it prints one verdict, validated against `schema/plan-tier.schema.json`:
```json
{"tier": "light", "confidence": 0.8,
 "evidence": [{"dimension": "persisted-data", "value": 0.1, "confidence": 0.9}],
 "reason": null}
```
`reason` may be null or absent (a typed-answer classifier has none to give). A valid verdict is recorded as provider `external`. Anything else falls back, visibly: `gates plan tier` prints `classifier: builtin` and the cause, one of `none-declared`, `exit <n>` (`exit 127` for a missing command), `timeout <s>s` (the command is killed), `invalid: not JSON` or `invalid: <first schema error>`, and the planner runs the built-in `gatedloop.blast-radius` lens instead. **A classifier only raises.** The effective tier is the higher of the floor and the verdict, then the plan's own `Plan tier:` line; so whatever a classifier does or fails to do (a wrong answer, a crash, a timeout) can cost usage and never safety. `gates plan check` never runs it.

**Declaring a classifier sends data off the machine.** The command receives the plan digest: file paths, requirement titles, task lines and decision headings. If it calls a third-party service, that text goes to that service, billed to your classifier's API key. **The shim never reads `.env` or any key**: it passes its environment through, never prints or records it, and records only the command's exit, duration and validated stdout. The command's stderr is captured to `.gatedloop/out/plan-classifier-<ts>.log`, which `.gatedloop/out/` ignores, and appears nowhere else; an adapter must never print its key or its request headers there.

An example adapter, for a typed-answer model behind an HTTP API (yours to write and keep in your project; the plugin ships none). It reads its key from a gitignored `.env`, asks each dimension as a typed question with the digest as the state, retries rate-limit and overload responses with backoff, and maps the answers back to the contract:
```python
#!/usr/bin/env python3
# scripts/plan-classifier.py -- bound as loop.plan-preflight.classifier: "python3 scripts/plan-classifier.py"
import json, os, sys, time, urllib.error, urllib.request
from pathlib import Path

def key() -> str:                      # from the environment, else a gitignored .env
    if os.environ.get("CLASSIFIER_API_KEY"):
        return os.environ["CLASSIFIER_API_KEY"]
    for line in Path(".env").read_text().splitlines():
        if line.startswith("CLASSIFIER_API_KEY="):
            return line.split("=", 1)[1].strip()
    sys.exit("no CLASSIFIER_API_KEY")  # names the variable, never a value

def ask(state: str, dim: dict) -> dict:
    question = ({"type": "probability", "text": dim["question"]} if dim["kind"] == "probability"
                else {"type": "choice", "text": dim["question"], "options": dim["options"]})
    body = json.dumps({"state": state, "question": question}).encode()
    for attempt in range(5):
        req = urllib.request.Request("https://classifier.example.com/v1/answer", data=body,
                                     headers={"Authorization": f"Bearer {key()}",
                                              "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.load(r)    # {"answer": ..., "confidence": ...}
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503, 529):
                raise SystemExit(f"classifier request failed: HTTP {e.code}")  # no headers, no key
            time.sleep(2 ** attempt)   # rate-limited or overloaded: back off and retry
    raise SystemExit("classifier still overloaded after 5 attempts")

payload = json.load(sys.stdin)
state = json.dumps(payload["digest"])
evidence = []
for dim in payload["dimensions"]:
    a = ask(state, dim)
    evidence.append({"dimension": dim["id"], "value": a["answer"], "confidence": a.get("confidence")})
overall = next((e["value"] for e in evidence if e["dimension"] == "overall-tier"), "light")
print(json.dumps({"tier": overall if overall in ("light", "full") else "light",
                  "confidence": None, "evidence": evidence, "reason": None}))
```
Keep `.env` in `.gitignore`. Each call is billed per input token to your classifier's API key with its provider, outside the Claude session: about 2.5 bytes per token of digest, times the number of dimensions, per `gates plan tier` or `gates plan round`.

**Lenses: what a plan review judges through.** A plan review reads the plan cold through one lens per run and cites each finding as `<lens-id> #<n>`. The built-in lenses ship in the plugin's `rules/plan-lenses.md`, one `### <lens-id>` section each, shaped like your rules-doc and prefixed `gatedloop.` so they cannot collide with your ids: `gatedloop.implementability` (the plan is right about the code: what it names exists or an earlier task creates it, its order is executable, nothing needs what an earlier task removed, every interface a test would target is stated or present), `gatedloop.zero-decision` (no task leaves a choice to the implementer, every behaviour change has a scenario, every oracle tag fits its task, every decision a task relies on is in `design.md`) and `gatedloop.blast-radius` (the built-in tier classifier above, which returns only the verdict object). `gates plan brief <change>` lists the lenses the tier runs (the open round's tier; before a round, the tier computed without running your classifier): light runs `gatedloop.implementability`, full adds `gatedloop.zero-decision`. The `plan-review` agent (`agents/plan-review.md`) runs them: read-only, on Opus, because a plan review runs a few times per plan, reads code no diff touches and must notice what the plan does not say; it reads the plan's artifacts and only the files its brief names, reports each finding as `<lens-id> #<n>` with the task or line, what is wrong and the amendment, marks a human's decision as `question` with its options, and under `gatedloop.blast-radius` returns only the verdict object. Each plan-review run draws more usage than a Sonnet run of the same length. `gates plan brief <change> --lens <id>` is the plan-review agent's first call: it prints the lens, the path to resolve it against, the plan's artifacts, and each path the plan names (backticked paths in the proposal, the design and the task lines, and every `rewrites:` clause) with whether it exists at `HEAD`; for `gatedloop.blast-radius` it adds one JSON object, `{digest, dimensions, signals, floor}`, carrying the digest with no limit and the effective dimensions. An unknown lens exits 1 naming the known ones, and a missing `plan-lenses.md` or a missing lens section exits 1 naming it, as a missing built-in rule does.

**The plan loop: rounds, exits and the budget.** Under `loop.plan-preflight: run` the planner runs rounds, and the shim keeps the count, from `plan-round` rows exactly as it counts attempts, so a prompt cannot miscount it:
- `gates plan round <change> [--tier full]` runs `gates plan check` first: on any finding, `amendment-untested` included, it opens no round, counts none, and exits 1 (static findings are free). Advisories are printed after any findings, whether or not the round opens, and never stop a round. On a light floor it refuses until a classifier verdict (yours, or the built-in lens's through `gates plan classify`), or an `--unavailable` cause, exists for the plan's current digests, unless the digest was too large to classify. Then it computes the tier (running your classifier), appends a `plan-round` row and a `plan-review` row for `plan-check`, and prints the round, the budget, the tier and the checkers it runs: light runs `plan-check` and `lens:gatedloop.implementability`; full adds `lens:gatedloop.zero-decision`, `test-author`, `dry-run` and `authored-review`. `--tier full` raises the round's tier (recorded as `raised-flag`).
- **The budget** is `loop.plan-preflight.rounds` (default 5) under full and 1 under light, per loop. When it is spent, `gates plan round` appends a `plan-round` row with outcome `stalled`, exits 1 and says so: a human decides next. A loop with a recorded `question` opens no further round either.
- `gates plan record <change> --checker <id> --verdict clean|findings|question [--report <file>]` records one checker's verdict for the open round as a `plan-review` row, and copies the report to the store's `reports/<loop>.<round>-<checker>.md`. It refuses when no round is open, when the plan's digests changed since the round opened (an amendment means a new round), and for a checker the round's tier does not run. `--checker dry-run` takes no `--verdict`: the shim runs `gates tests handoff <change> --dry-run` itself and records its exit; on a missing approval file (`attest-absent`) it records `findings` with exit 1 and a report naming the file, without running the handoff. `question` is for a finding only a human can answer, with the question and its options in the report.
- `gates plan resume <change> --reason <text>` starts a new loop with a fresh budget after a human answered a question, reviewed the PR or decided to continue past a stall; it refuses an empty reason, and every resume is listed in the status. It also takes the send-back flags below, for a person recording by hand before any amendment: if any is given, `--by`, `--class` and one of `--words` or `--words-file` are all required, and the `plan-returned` row is appended before the `resume` row.
- `gates plan returned <change> --by human|reviewer --class <class> (--words <text> | --words-file <path>) [--ref <text>] [--detail <text>]` records why a plan went back, whatever `loop.plan-preflight` is and whether or not a loop is open. The sender is `human` or `reviewer`; a checker's send-back is already a `plan-review` row, so `checker` is refused. The class is one of `scope` (what the change covers), `approach` (the design is wrong), `spec-gap` (a missing requirement or scenario), `decision` (an open question answered), `collision` (an ADR, number or file clash with another change), `drift` (conflicts with the target), `safety` (a risk to data, security or a project's work), `nit` (wording or presentation only) or `other`, which needs `--detail`. The words are stored exactly as given, never stripped or rewrapped; `--words-file` reads a UTF-8 file, so a quote, a `$`, a backtick or a newline survives, and the shipped prompts always use it. A refusal exits 1 and writes nothing.

A send-back is a row of its own, `plan-returned`: `{by, cause (the class), detail, words, ref, plan_sha, tasks_sha, loop}`, with `by`, `words` and `ref` appended to the ledger's field set. It never drives the loop: no round, state, budget, handoff or merge reads it, and `gates stats`, `--cost` and `--outcomes` ignore it. `gates plan status` lists every send-back after the loops (`sent back:` in text, `**Sent back**` in `--markdown`, `returns` in `--json`), each with its sender, class, short plan digest, ref and words. `gates stats --plans [--change <name> | --all] [--json]` reports why plans come back: per change, the send-backs by sender and class (every class shown, zeros included), the checkers that returned findings or a question, resumes and the first send-back; under `--all`, the sums and a monthly trend by class. It cannot be combined with `--outcomes`, `--cost` or `--epic`, and counts only what someone recorded, on the ledgers this checkout holds: a plan PR closed without merging keeps its rows on its plan branch.

`gates stats --digest [--change <name>] [--json]` tells one change's story from its ledger alone: per task, each red-to-green streak of a gate (`attempts`, and whether a green ended it), each halt (resolved when a later `task-start` follows it), each test defect and defence with its cites, and its restarts; every convention review with its verdict and `via`; and the plan loop's loops, rounds, stalls, resumes, send-backs (sender and class only, never their words or ref) and checker returns. It is read-only: it writes no ledger row and no file, and every `detail` is cut to its first 200 characters with `…` appended. It reports one change; a roll-up aggregates the JSON across changes itself. It cannot be combined with `--all`, `--epic`, `--outcomes`, `--plans` or `--cost` (it exits 1 naming the clash, before anything is read), and `--idle-gap` is accepted and ignored. Under `--json` it prints one sorted-keys document with six top-level keys: `change`, `schema` (`1`; bumped only when an existing field changes meaning), `data_quality` (`skipped_lines`, `gate_rows_without_task`, `precondition_refusals`), `plan` (`loops`, `rounds`, `stalls`, `resumes`, `returns` as `{by, class}`, `checker_returns`), `reviews` (each `{task, verdict, via, scope, attempt}`, in file order) and `tasks`, one entry per task id with five keys: `red_green` (each `{gate, attempts, resolved}`), `halts` (each `{cause, detail, resolved}`), `defects` (each `{kind, cites, detail}`), `defences` (each `{cites, detail}`) and `restarts`. A halt, defect, defence or restart row with no task is reported under `(none)`; a gate row with no task, and a gate the shim refused to run (exit 75), join no streak and are counted in `data_quality`.

The rows go to `.gatedloop/runs/<change>.jsonl` on any branch and are committed with the plan. They are record-only: `plan-round` carries `{loop, round, plan_sha, tasks_sha, signals, floor, classifier, override, tier, outcome}` and `plan-review` `{loop, round, plan_sha, tasks_sha, checker, verdict, report, snapshot}`, where `plan_sha` is the approval digest, `tasks_sha` hashes the task lines without their checkboxes, then the lines indented under each task line and the change's supporting files (a plan with neither hashes as it did before), and `snapshot` is the local `gatedloop/preflight/<change>` tip when the row was written. Nothing in approval, the handoff, the merge, `check-implement` or `gates stats` reads them.

**`gates plan status <change> [--json|--markdown]` is the record the approver reads.** It folds the rows into each loop and round with its digests (short), the tier's layers (floor, classifier, override, effective tier), each checker's verdict and report path, every resume with its reason, the snapshot branch and its tip, and the loop's state, computed and never declared: **green** when the latest round has `clean` from every checker its tier runs; **question** when a checker recorded one (no round opens until `gates plan resume`); **stalled** past the budget; **amended** for a light pass whose lens had findings (the planner amended, and the single pass is spent); **open** otherwise. It says so when the plan's current digests differ from its last green round's, because that round checked other content. `--markdown` prints the same as a block for the plan PR's body, so the PR body is rendered from the rows and the record survives an edited or lost PR body.

**The store travels on its own branch.** The store is ignored, so it would not survive a removed worktree or reach another machine. `gates plan save <change>` snapshots it into a new commit on the branch `gatedloop/preflight/<change>`, built with git plumbing only: it never touches your working tree, your index or `HEAD`, and runs no commit hook. The snapshot's tree holds only the store, at its root, and each save parents on the last, so the branch's history is the rounds; the message names the change, the loop and round, and the plan's two digests. `save` refuses an absent or empty store, and prints the new tip and the push command: push the branch together with the plan branch (`git push origin gatedloop/preflight/<change>`). It is an ordinary branch, so it travels with a plain push and fetch, and the `pre-push` hook passes it like every branch but the merge target. On another machine (or a fresh worktree), `gates plan restore <change>` rebuilds the store from the local branch, else `origin/gatedloop/preflight/<change>` (`--from <ref>` names another snapshot), and prints the tasks its digests still mark as kept. It refuses, naming each file, when the store holds a file that differs from or is absent in the snapshot; `--force` replaces the store with the snapshot. Two machines that save in turn without restoring diverge, and the second push is refused as a non-fast-forward: restore, then re-author the stale tasks. The branch outlives the plan's merge: `gates merge` (after its push) and `gates record-merged` (after its record commit) delete it, locally and on the remote that has it, and a failed deletion prints the command to run without changing the exit status.

**An approved plan binds the snapshot, and the loop adopts its tests.** `gates plan save` records the snapshot's tree as `x-gatedloop-preflight-tree` in the change's `.openspec.yaml`; commit it with the plan, and the approval covers it (`gates approval check` fails when the key moves). After approval, on the change's branch and before any handoff, `gates tests adopt <change>` writes the snapshot's held tests into the holding area instead of authoring them again. It refuses (exit 1, writing nothing) off the change's branch, when `gates approval check` fails, when the change already has a `tests-handoff` row, or when no snapshot with the bound tree is found (it searches the local and `origin` branch history and fetches once). With no key it prints `nothing to adopt.` and exits 0. Otherwise it prints three lines: `adopted:` (tasks whose snapshot tests were written), `stale:` (tasks whose inputs moved since the snapshot, which still go to the author) and `present:` (tasks whose holding directory already exists, left untouched). The handoff then records `preflight_tree` and `adopted` on its `tests-handoff` row. Adopted tests are placed, run red and locked like any other.

Per task, `gates tests place <N.M>` moves that task's tests onto their real paths (over the file as it was before the change, as main last delivered it at `git merge-base HEAD <target>`, or as an earlier placement left it — any other content is a test defect), `gates run unit --task <N.M>` must fail, and the commit hooks run `gates tests check`, which refuses a placed or held test that differs from the handoff and a placement with no failing `unit` run after it (exit 75, a precondition failure, does not count). For a `characterization` task the check is reversed: the first `unit` run after placement must be **green**, and a red one there is a defect, because a characterization test never seen to pass on the tree as it was pins nothing. Only the author declares it, the declaration is locked like the tests, and authored-set review judges it. A sync of the merge target's own result (`git merge --no-commit <target>` of a commit the target contains) does not count as implementing, so it commits at a task boundary with the current task unplaced; a project file edited by hand or beyond the merge still counts. Placement also refuses held tests that contradict the task's current `[oracle: …]` tag (a new `rewrites:` path with no held full file, a move to or from `none`, a move to or from `characterization`), before it moves anything, and names the route: re-dispatch the author, then `gates tests handoff <change> --task <N.M>`. A held file whose working copy matches the handoff but is not staged is reported as not staged, naming `git add .gatedloop` (the state directory); a missing one names the command that restores it (a per-task handoff for a behaviour-free reason, `git checkout HEAD -- <path>` where `HEAD` holds the file, otherwise its author). Off a change branch (a `plan/*` branch, the merge target, any branch naming no active change) `gates tests check` refuses any staged path under `.gatedloop/authored/`, naming each one: held tests are committed only on their change's branch. The one exception is `gates merge <change>`: its squash may carry that change's own `.gatedloop/authored/<change>/` files unchanged, and never another change's. The check gives one verdict on one commit wherever it runs (lock-parity): the merge target resolves from `origin/HEAD`, local `main` or `master`, then remote-tracking `origin/main` or `origin/master`, so a detached CI checkout reads the same target as the lane; where no target resolves or the commit shares no merge-base with it (a shallow checkout), the check refuses and names the cause and the remedy (fetch the full history, or `git remote set-head origin --auto`) instead of reading every task as incomplete. `--task` keeps the red-run condition for every task. A byte-identical per-task re-handoff of a reopened task keeps its placement and removes its holding files (stage the removal with `git add -A`). During a sync, a placed test the target also changed is refused with its route (commit the ledger rows, `git merge --abort`, a `setup` defect citing the test, the author's re-handoff, `gates tests place`, sync again), and a restarted task's leftovers staged with the merge are named with `git restore --staged <paths>`.

A test the implementer judges wrong, or placed tests that pass before anything is implemented, go back to the author with `gates tests defect <N.M> --kind setup|assertion|green --detail …`. A `setup` or `assertion` defect also cites its evidence with one or more `--cite` (a path, `path:line`, `path:a-b` or `spec:<capability>#<scenario>`), which the shim resolves before recording it; a `green` defect takes no citation, and instead needs a passing run of the task's oracle gate recorded since its latest placement. The author answers with `gates tests handoff <change> --task <N.M> --defend "<why>" --cite …` over unchanged tests, which records a `test-defence` row; `gates tests show` lists each defect with its citations and the defence that answered it. A change handed off before this keeps the old rules until it is next handed off. The kind is required, and each has its own cap per task:

| Kind | Means | Cap | Past the cap |
|---|---|---|---|
| `setup` | the test cannot run as written: a path, import, fixture or environment it assumes is wrong | 3 | halt `weak-spec`: the author's brief is missing something |
| `assertion` | the test runs, and asserts behaviour the spec doesn't require or contradicts | 2 | halt `oracle-conflict`: a human decides |
| `green` | the placed tests passed before any implementation, on a task not declared `characterization`: an observation, not a claim the tests are wrong. The author re-declares the task (`CHARACTERIZATION` with a reason, or `NO-TESTS`) or rewrites the tests to fail against the tree | 1 | halt `oracle-conflict`: a human decides |

So fixture mistakes no longer spend the behaviour cap, and a test that is right but green on its first run has a truthful record. A defect row recorded before kinds existed counts as `assertion`.

A defect at a task already committed **reopens** it: the author re-hands it off and it is placed again as usual, and the red run its first placement recorded stays the record, so no second red run is demanded against committed code. A **halt** at a completed task leaves its placement in force (a halt in flight still voids it). Completion is read from history: a task is completed at a ledger row when the commit that checks it in `tasks.md` comes before the first commit carrying the row, so ticking a task in the same commit as a halt does not count. A path whose every placement is void stays pinned to its content before the change, until the approved plan on the merge target moves every task that placed it to `[oracle: none]` and the latest handoff declares each of them `NO-TESTS` (with the same tag in the branch's tree, and no task's handoff holding the path): then the lock releases it, and the refusal otherwise names the first condition still missing. A ledger-only commit (a halt or defect row on its own) skips the lock in both commit hooks, since it cannot change a test. `gates tests show` lists each task's declared oracle (`oracle:` in its text, an `oracle` field in `--json`) and each defect with its kind and detail, and `gates stats --outcomes` counts them by kind, so a mislabelled defect is visible.

**A task's oracle, declared in the plan** (`task-oracle`). A task line in `tasks.md` may end with its oracle tag, so the plan a human approves fixes each task's kind before any test exists, instead of the author guessing it from prose:
```markdown
- [ ] 3.1 Parse the header [oracle: unit]                          # red first on `unit`
- [ ] 3.2 Verify the rows 3.1 wrote [oracle: unit characterization] # green first on `unit`
- [ ] 4.1 Split the parser into two passes [oracle: unit preserve] # a refactor: no tests, green on `unit`
- [ ] 5.1 Wire the end-to-end step [oracle: integration]           # red first on `integration`
- [ ] 6.1 Describe the flag in the README [oracle: none]            # no tests
```
The tag is the line's last bracketed span; anything mid-line is prose. `<gate>` is any gate your `.gates.yaml` declares except `ci` (green at every commit), `live-check` (it probes a surface, not a task), `eval` (an advisory score) and `confirm` (it runs only on the merged tree), none of which can judge one task. `characterization` means the task's tests must pass on their first run under that gate rather than fail; `preserve` (from 0.14.0) means the task is a refactor: it adds no tests, changes no existing test, and must run green on that gate; `none` means the task adds no tests. A task with no tag behaves exactly as before. `gates validate` checks every tag in the active changes and fails on an unknown gate, an excluded gate or a malformed tag, naming the change, the task and the tag. A task id is two or more dot-separated numbers, optionally ending in one lowercase letter (`1.2`, `1.2.3`, `1.2a` for a task a plan amendment inserts), and every reader of `tasks.md` reads a lettered id as it reads `1.2`; listings order tasks naturally (`1.2`, `1.2a`, `1.9`, `1.10`). A tag on a line whose id is outside that form (an unnumbered task) is reported as a warning, since the tag would otherwise be ignored silently. A gate you name as an oracle should accept the same `-- <args>` scoping `unit` does, or each red step runs it whole.

A tag changes only through the approved plan. The approval sha covers the tags ("The declared approval policy" below), so a retag on the merge target fails `check-implement` until it is re-attested; and on the change branch, `gates tests handoff`, the commit lock and `gates tests check --ref` refuse a task whose tag differs from its tag in the merge target's `tasks.md`, naming the task, both tags and the route: amend the plan on the target and re-attest. A task the target does not have (a change proposed on its own branch) is not compared.

The brief prints each tag to the author, and `gates tests handoff` refuses a holding area that contradicts one, naming the task, the tag and what the plan requires:
- tests, or a `CHARACTERIZATION` marker, for a task tagged `none`;
- `NO-TESTS` for a task tagged with a gate;
- a task tagged `characterization` without its `CHARACTERIZATION` marker;
- a `CHARACTERIZATION` marker on a task the plan says goes red first;
- tests, or a `CHARACTERIZATION` marker, for a task tagged `preserve`: it holds only its `NO-TESTS` reason (a guard the refactor needs belongs in an earlier `characterization` task).

A full handoff, and its `--dry-run`, also refuse a task tagged `none` or `preserve` that is not checked in `tasks.md` and holds no `NO-TESTS` reason, in the words the commit check uses for it (`task <N.M>: the handoff has neither tests nor a NO-TESTS reason for it`), naming where to write the reason, so the omission is caught at authoring rather than at that task's commit. A `--task` handoff is held only to its own task.

The handoff does not check that the tests exercise the declared gate (the shim cannot know which files a gate runs); the red run on that gate does, since a test the gate never runs cannot go red under it. An author who holds a tag is wrong stops and reports it as `weak-spec`: the plan is amended and re-approved, never worked around.

**A refactor that preserves every test** (`preserve-oracle`, from 0.14.0). `[oracle: <gate> preserve]` is a second-word modifier like `characterization`; it cannot carry `rewrites:` (a task that preserves every test rewrites none), and `characterization preserve` and `none preserve` are malformed. While a preserve task is in flight, the lock refuses a change to any **test path** since the task started: a path the name heuristic classes as a test, a path this change's ledger handed off or placed, or a path `acceptance.match` matches (gatedloop's own state and `openspec/` never count). It judges two conditions: no test path changed in the task's commits or in the staged tree (a sync of the merge target is not charged, a hand resolution or a side branch's merge is), and a passing `gates run <gate> --task <N.M>` recorded since the task started, on the staged tree with the task's changes and its tick. `gates tests check --ref <commit>` applies the same two at the commit that ticks the task, from commits alone, and refuses, naming the task and the ref, when it cannot walk the branch (a shallow clone, or no merge target). `gates validate` warns, without failing, when a preserve task's text names a path that counts as a test, since the lock will refuse any edit to it. A plan without the modifier checks exactly as before. Older shims read the tag as malformed: don't tag `preserve` until every session has restarted on 0.14.0. The `preserve-oracle` adoption item offers the clause for `rules.tasks`.

**A task that rewrites an existing test** (`test-rewrites`, from 0.11.1). The author never reads an existing test, which is right for new behaviour but leaves no route for a task whose job is to change a test that already exists: one whose subject legitimately changed (a moved key, a new toolbar), or one that pins an assertion the change removes. A tag that names a gate may end with a `rewrites:` clause naming those files, repository-relative and comma-separated:
```markdown
- [ ] 2.1 Move the shortcut from E to K [oracle: unit rewrites: tests/toolbar.test.ts]
- [ ] 2.2 Drop the wall-clock assertions [oracle: unit characterization rewrites: tests/a.test.ts, tests/b.test.ts]
```
For the named files only:
- **the brief prints each one's full content at `HEAD`** under its task (`## Declared rewrites`), or says it is absent at `HEAD`. The author reads that copy, and no other existing test, and hands off the file's full content after the task, carrying forward every case the task does not change;
- **the handoff must carry each one** as a full `<N.M>/<path>.authored` under that task. It refuses a declared path that does not exist at `HEAD` ("amend the plan") and a declared path with no full file, naming the task and the path, and records nothing;
- **once placed, a rewritten file is the task's authored test**: the same lock, the same red-first run (green first under `characterization`), the same defects. A defect returns the file to its content before the change. The implementer never edits it;
- **review sees what a rewrite dropped**: `gates tests show` lists each rewrite as `rewrites <path> (+added -removed vs base)` (a `rewrites` map of `{base, added, removed}` per task in `--json`), and `gates tests show <change> --diff` prints each rewrite's unified diff against its base, which the authored-set review reads.

The clause is part of the tag, so the approval sha and the tag-drift check cover it; a plan without it hashes exactly as before. `none` cannot carry it, because a task that rewrites a test has a test. `gates validate` fails, naming the change, the task and the path, on an empty clause, an absolute path, a `..` segment, a path under `.gatedloop/`, a path named twice, and the clause on `none`. It **warns**, without failing, on a declared path absent from the working tree (the handoff checks existence against `HEAD`, when it matters) and on one that does not look like a test path (the author will read it). A handoff that overwrites an existing path no task declares is recorded as before, with one advisory line naming the task and the path, since its author could not see that file; a later task carrying a path an earlier task declared draws none. An approved design that gives a test file's complete post-task text needs no clause: the author hands that text off verbatim. Older shims read a tag with the clause as malformed and fail `gates validate`. For `/opsx:propose` to write the clause, the `test-rewrites` adoption item offers the amended `rules.tasks` line.

```yaml
loop:
  task-oracle: optional   # default; or `required`
```
Under `required`, the handoff also refuses a change with any untagged task, naming each one and the tag syntax. The check runs at handoff, so a change already handed off before you set the key is unaffected. Any other value fails `gates validate`.

### `loop.attempts` and `loop.fresh-restarts` — the retry budget
```yaml
loop:
  attempts: 2         # default: failed attempts per task, per context
  fresh-restarts: 1   # default: restarts per task; 0 disables them
```
The loop's stopping rule is enforced from the ledger, not by the prompt (`retry-budget`). For a task, a **failed attempt** is a red run of its oracle gate or of `ci`, recorded after the task's RED run (its first red oracle-gate run since the later of `gates task start` and its latest `gates tests place`) and after its latest restart. The oracle gate is the one the plan's tag declares, or `unit` for an untagged task, so an `[oracle: integration]` task's budget starts at its first red `integration` run. Under `loop.ci-at: ready` a red run of the commit gate, `unit`, counts too, as a red `ci` does under `task`; for an untagged task the oracle gate and the commit gate coincide, and a run is counted once. Counting from the placement means the red runs of a test-defect cycle, against tests the author has since replaced, spend nothing. Exit 75 never counts, because nothing judged the code. A green run doesn't reset the count, and the caller's `--attempt` is only a label, so a wrong value buys nothing. A `gates run ci` or `unit` with no `--task` belongs to the task the loop is in (the latest `task-start` after the handoff), unless that task is checked in `HEAD`'s `tasks.md`; then the run belongs to no task, is not budgeted, and its ledger row records no task. A tick only in the working tree or the index doesn't count, since it hasn't passed the commit gate. A run with `--task` is always budgeted. A run with no task at all is never budgeted, so a project not running the loop is unaffected.

**What refuses, and why.** Once a task's count reaches `loop.attempts`, `gates run unit` and `gates run ci` for it exit 1 without running the gate and without writing a ledger row. The message names the count, the budget and the way forward. That's `gates attempt restart <N.M>` while a restart remains; otherwise it's a halt with cause `stalled`. The merge's unscoped `ci` is never a task's attempt. Neither is the READY `ci` under `loop.ci-at: ready`: it runs with every task checked in `HEAD`, so it records no task and the budget never refuses it. It is change-level, like `verify` and `live-check`: the loop gives a red READY `ci` at most 2 focused fixes, then halts `stalled`. That cap lives in the prompt, not the ledger.

```bash
gates attempt note 1.2 --hypothesis "..." --changed "..." --oracle "..." --next "..."   # after every failed attempt
gates attempt notes 1.2 [--json]   # the task's notes, oldest first, across restarts
gates attempt restart 1.2          # the dispatcher's fresh restart: resets the count
```
- **`gates attempt note`** appends an `attempt-note` row numbered with the task's current failed-attempt count. Its four fields are required, single-line and at most 200 characters each. An over-long, multi-line or empty field is refused, naming it, and nothing is written. A resuming or restarted agent reads `gates attempt notes`, not a transcript.
- **`gates attempt restart`** refuses on a dirty working tree (staged, unstaged or untracked) — every placement of the change that is still active, or voided only by a `halt`, counts as clean while each placed test holds exactly its placed content, whichever task placed it, and so does the removal of its holding files; so does an uncommitted append to the change's ledger made only of `usage`, `restart` and `halt` rows. A placed test edited after placement is refused, naming the path and its task, and a placement voided by a `test-defect` is dirt. The refusal names the dirty paths and says to commit the ledger (a ledger-grade commit) and set aside other uncommitted work — and once the task's `restart` rows number `loop.fresh-restarts`. Otherwise it records a `restart` row, and the count starts again from zero. The implementer never restarts itself. It halts `stalled`, and the halt row carries `restart_available`, computed by the shim. `/gatedloop:tdd-apply`, or your orchestrator, then dispatches one fresh implementer whose brief holds only the spec, the task and the notes. That agent's first act is the restart. A restart re-activates nothing: the restarted task runs `gates tests place` again, which records a new placement and wants a new red run.

Either key must be a non-negative integer, or `gates validate` fails naming it. `attempts: 0` is legal but warns: the first failed attempt after RED refuses. `gates stats --outcomes` reports `restarts` and `restart_recovered` (restarts after which the task reached a green `ci`, or under `loop.ci-at: ready` a green `unit`) per change. A restart is never an intervention, because no human acted.

**Cost:** one author dispatch and one authored-set review per change, plus one author dispatch per defect.

### `loop.ci-at` — when the full `ci` runs
```yaml
gates:
  unit: "<your unit command>"   # required under ready: a global unit, not only surface overrides
loop:
  ci-at: ready   # default: task
```
`loop.ci-at` chooses *when* the full, unscoped `ci` runs. It never changes *whether* it runs: the merge proves an unscoped `ci` on the head and runs a full `ci` on the merged tree under both values.

- **`task`** (the default, and what an absent key means): every task commit needs a green `ci` marker for its staged tree, as it always has.
- **`ready`**: on a branch that names an active change (`openspec/changes/<branch>/` exists), a task commit is also allowed on a green `unit` marker for the staged tree, plus the convention review. A green `ci` marker still allows it too. The full `ci` runs once, with nothing staged, before `gates ledger record-ready`, and again at the merge. Off a change branch (`main`, `plan/*`, a docs branch, the detached HEAD `gates merge` integrates on), only a `ci` marker allows a commit.

`ready` needs a global `gates.unit`. A surface-level `unit` override alone does not count: an unmatched path would select the absent global gate and leave no marker to commit on. `gates validate` fails on `ready` without one, naming the missing gate, and on any value other than `task` or `ready`, naming the key and both values.

**READY, the audit and the merge under `ready`.** `gates ledger record-ready` refuses, exits 1 and writes no row until a green unscoped `ci` row names the head's tree (compared ledger-blind, so the run's own uncommitted row does not matter); a scoped or union-scoped `ci` does not count, and the refusal names `gates run ci` with nothing staged as the remedy. The `Stop` hook's audit accepts a green `unit` row for a commit's tree, so a unit-gated task commit is gated, not tainted and not `vouched`; a `unit` row never vouches for an ancestor, and a commit with neither row taints as before until the READY `ci` vouches for it or clears it. `gates merge` is unchanged: step 1 needs an unscoped `ci` marker on the head, which the READY `ci` already provides, and step 3 runs a full `ci` on the merged tree. Under `task` (or with the key absent) `record-ready` appends its row and reports `"ci": "fail"` as before.

Change the key between changes, not mid-change. The audit reads the mode when it runs, so a change that flips from `ready` to `task` part-way taints its unit-gated commits until a green `ci` on the head clears them.

### `loop.review` — refuse inline convention reviews at merge
```yaml
loop:
  review: isolated   # default: recorded
```
Every convention review row in the ledger says how it ran in a `via` field. `via: subagent` means the host recorded the `convention-review` subagent stopping on exactly the staged tree the review was recorded for (the `SubagentStop` hook writes a `review-provenance` row carrying the verdict the subagent's reply ends with, `verdict: clean` or `verdict: findings`) and the verdict being recorded is that verdict. `via: inline` means anything else: the loop ran the review in its own context, nothing was recorded, the index changed after the subagent stopped, or the host's record of the subagent carried no verdict (stderr says so: a caller whose reply had a verdict line continues, and one whose reply had none re-dispatches). The verdict is read from the reply the subagent returned: the last hand-back tool call's message in its transcript on a host that hands back through a tool, `last_assistant_message` otherwise. A verdict that contradicts the subagent's is refused: `gates review record` exits 1, naming the tree, the subagent's verdict and its agent id, and writes no row. A row written before the field existed reads as inline. `gates review record` prints the value at the end of its line.

- **`recorded`** (the default, and what an absent key means): `gates merge` prints `gatedloop: merge — N review(s) ran inline (loop.review: recorded; set isolated to refuse them)` when any task's latest clean review, or the authored set's, ran inline, and merges.
- **`isolated`**: `gates merge` refuses at step 1 until each of those reviews has been re-run as the subagent (stage the index, dispatch `convention-review`, then `gates review record clean`). A later subagent review supersedes an inline one. From 0.15.0 it also refuses a commit that ticks a task (on a branch naming an active change) unless that task's latest review row, other than the authored set's, is clean, `via: subagent`, and on the staged tree: record the verdict before the commit and stage nothing after the review but the ledger row. The merge also refuses a task ticked on the branch that has no clean review row (it compares no tree).

Under `recorded`, neither refuses; the merge prints `gatedloop: merge — N ticked task(s) have no clean review (loop.review: recorded; set isolated to refuse them)` when a ticked task has none.

Choose `isolated` on a host with nested subagents, where an inline review is a degraded fallback you want to see go away. On a host without them every review is inline and `isolated` would refuse every merge, so leave it at `recorded`. `/gatedloop:upgrade` offers the key once.

### `loop.stale-markers` — refuse a commit that stales the final gates' evidence
```yaml
loop:
  stale-markers: refuse   # default: allow
```
A gate's evidence is bound to a tree. `gates run live-check` writes a marker for the head's tree and `gates run verify` leaves a green ledger row naming it; `gates merge` step 1 refuses a head that has neither. A commit made after those gates that changes more than ledger rows (a `tasks.md` edit recording notes, say) moves the tree and leaves the head without its evidence, so the merge refuses until the gates re-run.

From 0.15.0 `gates discipline check-commit`, which both commit hooks run, reports such a commit on a branch naming an active change, once the head carries a green `verify` or a `live-check` marker. It prints, each line prefixed `gatedloop: `: that the commit stales the evidence (an unscoped `ci` marker on the head is named too, but is never the trigger), the re-runs (`gates run ci` with nothing staged, `gates run verify`, `gates run live-check`), the ordering rule (record task outputs before the final gates; a commit that stages only ledger rows, `.gatedloop/runs/**`, is safe), and the key's verdict. Nothing is reported on the merge target, on a `plan/*` branch or on a detached HEAD, and a ledger-only commit never reaches the check.

- **`allow`** (the default, and what an absent key means): the report is printed on stdout and the commit is allowed.
- **`refuse`**: the report goes to stderr and the commit is denied, by both hooks, unless the change's ledger holds an acknowledgement for exactly this head and staged tree.

To acknowledge a commit that must land after the final gates (a fix after a red `verify` or `live-check`), stage it and run:

```
gates ledger ack-stale --reason "fix after a red live-check"
```

It appends a `stale-ack` row to the change's ledger (`sha` the head commit, `tree` the staged tree with the ledger stripped, `detail` the reason), stages the ledger file so the row lands in the commit it acknowledges, and prints the report's first two lines. It refuses, writing no row, for a blank reason, on a branch that names no active change, when the staged diff changes only ledger rows, and when the head has no green `verify` and no `live-check`. The row is keyed on the head and the tree, so it covers one commit: the commit moves the head, and staging anything more changes the tree. A repeat acknowledgement adds another row, and the check shows the latest reason. `gates stats` does not count a `stale-ack` row as a gate run. After the acknowledged commit, re-run every gate the report names before READY.

The autonomous implementer acknowledges only its own fix after a red `verify` or `live-check` that it ran; for any other refused commit it halts with cause `other`. `/gatedloop:upgrade` offers the key once.

### `loop.author-reads` — record which files the test author reads
```yaml
loop:
  author-reads: record   # default: skip
```
The test author writes a change's tests from its brief, and is told never to read a function body under change or an existing test. Under `record`, the plugin keeps a record of what it actually read, so a human can check that it held to its brief. Nothing is refused: the record changes nothing about what the test author may read.

- **What is recorded.** A `PreToolUse` hook (`hooks/record-author-reads.sh`, on `Read`, `Grep`, `Glob` and `Bash`) notes every such call the `test-author` subagent makes into a scratch log under `.gatedloop/out/author-reads/`. When the author runs `gates tests handoff` (with or without `--dry-run`), and again when the host reports it stopping (`SubagentStop`), `gates tests reads` closes the log into one `author-reads` row in the change's ledger: the agent id, whether it was a preflight run, and each distinct read with its tool, path, line range (for a `Read`) and count.
- **The five classes**, tested in this order, the first match winning:
  - `list`: a `Glob`, or a `Grep` that lists files or counts matches rather than printing content;
  - `brief`: anything the brief itself hands the author, namely the change's planning files, the rules-doc and the built-in rules, the fixtures and helpers the brief lists, declared `rewrites:` paths, the paths in the change's handoff rows, the holding area and the preflight store;
  - `interface`: a non-test path the brief names for a task, with the lines read;
  - `test`: an existing test path that no earlier class matched;
  - `other`: anything else.

  `test` and `other` are the reads outside the brief.
- **Where it shows.** `gates tests show <change>` prints, after its task list, `author reads: <n> dispatch(es) — <b> brief, <i> interface, <l> list, <o> outside`, then one line per outside read. `--preflight` does the same for the plan loop's preflight author, and `--json` carries the rows as `author_reads`. Under `record`, a change with a handoff but no row prints `author reads: not recorded`, so a missing record is never read as a clean one. `gates merge` prints `gatedloop: merge — the test author read N path(s) outside its brief (advisory; gates tests show <change>)` and merges anyway. N counts the real run's reads only; the preflight author's show only under `gates tests show --preflight`.
- **The cost when off.** Plugin hooks are static, so the hook runs for every `Read`, `Grep`, `Glob` and `Bash` call in every session. It decides in the shell before any Python starts: a call whose payload never mentions `test-author` costs one shell start and one `cat`, and a call that does in a repository whose manifest never mentions `author-reads` adds one `git` and one `grep`. Python starts only when the manifest mentions the key (under `skip` too, where the shim then does nothing) or the shell cannot tell.

`gates validate` fails on any other value, naming `loop.author-reads` and both values (`record`/`skip`, never `on`/`off`). `/gatedloop:upgrade` offers the key once.

### Token usage: `usage` rows, `economics` and `loop.token-budget`
```yaml
economics:                 # optional: only `gates stats --cost` reads it
  currency: USD
  prices:                  # per million tokens, per model name as the usage rows record it
    "<model-name>": { input: 3, output: 15, cache-read: 0.3, cache-write: 3.75 }
loop:
  token-budget: 5000000    # optional, no default: tokens a change may spend
```
The ledger records what the host session spent on each task (`token-ledger`). Two hooks write a `usage` row through `gates usage record`, and nothing else does:

- **At a gated commit.** Once `hooks/gate-commit.sh` has allowed a commit, it passes the hook input's `transcript_path` to `gates usage record --stage`. The row covers the task's window, and the ledger is staged so the row lands in the commit it costs.
- **At a git-layer commit.** The git `pre-commit` hook (`gates hook install`) has no hook input, so inside an agent session it records a `no-transcript` row with null counts. It passes `--stage` too, so a commit at either layer leaves the ledger clean. A commit made through the Bash tool fires both hooks and records both rows; the null-count one changes no total.
- **At every session stop.** `hooks/continue-loop.sh` records the task in flight before it decides whether to continue, so a task that halts or is abandoned is costed up to the stop. With no task in flight (the authoring phase), the row is `task: null`, the unattributed bucket.

A row holds `task`, `window` (`from`, `to`), `messages` (assistant messages counted, subagents' included), `source`, and `tokens`, which maps each model name to its `input`, `output`, `cache_read` and `cache_write` counts. It holds counts only, never a line of transcript text. A window starts at the later of the task's latest `gates task start` and the end of its latest counted usage row, so two flushes never count a message twice: the second writes zero. `source` says where the counts came from:

| `source` | Counts | When |
|---|---|---|
| `claude-code-transcript` | yes | the hook input named a transcript that parsed. Sibling subagent transcripts under the session's directory are counted with it. |
| `no-transcript` | null | no transcript path: a human's session, another host, or the git-layer `pre-commit` hook, which has no hook input |
| `unreadable-transcript` | null | the file exists but nothing in it parsed; `detail` says why |

A null-count row never moves the window, so the next readable flush still covers that span. A missing source is never a failure: `gates usage record` exits 0 and the commit or stop goes ahead. It writes nothing off a change branch or before the change has a ledger. Only a ledger that can't be written exits 1, and the hooks ignore even that. A tree whose only change is appended usage rows still counts as a clean task boundary for the `Stop` hook's continue decision and for `gates attempt restart`.

```bash
gates usage record [--task N.M] [--transcript <path>] [--change <name>] [--stage]   # what the hooks run; the task defaults to the one in flight
gates usage show [--change <name>] [--json]                      # unstable (docs/stability.md): the change's usage rows and tokens per task
gates stats --cost                                               # price the recorded tokens with economics.prices
```

**Prices are your binding.** `economics.prices` maps a model name to its prices per million tokens for `input`, `output`, `cache-read` and `cache-write`, in the one `currency` you declare. `gates validate` checks the shape: a currency string when prices are declared, all four prices, each a non-negative number. It checks nothing about the model names. `gates stats --cost` multiplies each model's counts by its prices, prints a cost per task and per change, and names every recorded model it found no price for, with its tokens, beside the priced subtotal. Without the block, `--cost` prints tokens only and says no prices are declared. Prices affect `--cost` and nothing else; the tokens are what the ledger stores.

**The budget is enforced in code.** With `loop.token-budget` declared (a positive integer, or `gates validate` fails), task-bearing `gates run unit` and `gates run ci` sum every usage row of the change, counting input, output, cache-read and cache-write across every model. At or above the budget they exit 1 without running the gate, naming the budget, the recorded spend and `gates halt record budget --task <N.M>`. The loop halts with cause `budget`. It never retries and never restarts, because the spend belongs to the change. The merge's unscoped `ci` and a run with no task are never budgeted. Without the key, no budget applies. **The lag:** only recorded rows count, and the task in flight is recorded at its commit or the session stop, so a change can overshoot by up to one task's spend in one session. The refusal says so.

### Scoped `ci`/`unit`/`confirm` — gate cost proportional to what a change touched

A surface MAY declare its own `ci`/`unit` command, cheaper than the aggregate one:

```yaml
surfaces:
  - name: frontend
    match: "frontend/**"
    gates:            # optional, per-surface overrides
      ci: "just ci-frontend"
      unit: "just unit-frontend"
```

**Selection is err-full, in code, exactly like `rules`/`live-check` selection.**
`gates run ci` computes the relevant diff's hot set with the same deterministic
selection and runs the scoped command **only** when that hot set is exactly **one**
surface and that surface declares the override. Every other case — no hot surface, an
unmatched changed file, more than one hot surface, or a hot surface with no override —
runs the globally declared `ci` unchanged. This can only ever *narrow* to a declared
scoped command; it can never skip the gate outright. `ci` scopes off the **staged
diff** (what will actually be committed); `unit` scopes off the **working tree**
(tests are written before staging, per the loop's own red step).

**Catch-all surfaces are excluded from the one-surface count.** A surface whose
pattern matches every path (`match: "**"`) is ignored when deciding whether the diff
is single-surface — most manifests declare one, and counting it would make every
diff look "multi-surface" and silently disable scoping forever. `gates validate`
notes this exclusion, and rejects a `gates:` override naming a gate that isn't
`ci`/`unit`/`confirm`, or that has no matching global declaration to narrow from.

**An unmatched path errs full, catch-all or not.** A changed path that no
non-catch-all surface matches counts as unmatched even when a catch-all surface
matches it, so a diff holding one scoped surface's file and, say, a top-level script
runs the global gate, and the announcement names the path (`ci[full] — scripts/build.sh
matches no surface`). Add the path to a surface to scope it again. The loop's own
state under `.gatedloop/` (the ledger rows every task commit stages, the held tests)
is never counted, and neither is the current change's own
`openspec/changes/<change>/tasks.md` (the change the branch resolves to): every task
commit stages its `[x]`, so counting it would end scoping for every task commit, as
unmatched or as a second hot surface. Another change's `tasks.md` is an ordinary path.
`gates surfaces` and `gates rules` still see the tick, so review scope is unchanged.

**A multi-surface `unit` runs every hot surface's oracle.** When the working tree
spans two or more non-catch-all surfaces and every path is matched, `gates run unit`
runs each hot surface's `unit` override in surface order, plus the global `unit` once
if any hot surface declares none. Identical commands run once, arguments after `--`
reach each command, every precondition is checked before any command runs, and all
run under one lock. Every command runs even after a red, so each surface's verdict is
printed, and the run's exit is the first non-zero one. It is one run: one ledger row,
whose scope names the components in run order joined with `+`, `full` for the global
(`unit[frontend+e2e]`, `unit[frontend+full]`). The global `unit` alone could miss a
surface's own tests and read a task's required red as green.

**A multi-surface `ci` runs the global `ci`, unless `loop.ci-scope: union`.**
```yaml
loop:
  ci-scope: union   # default: single
```
Under `single` (the default, and what an absent key means) a staged diff that hits two
or more non-catch-all surfaces runs the global `ci`: the global `ci` is the oracle the
merge requires, and a union of scoped commands is a narrower oracle under another name.
Under `union` it runs each hot surface's `ci` override instead, when every changed path
is matched and **every** hot surface declares one, under the same rules as a
multi-surface `unit` run: preconditions first (one failure runs nothing, exit 75),
identical commands once, one lock, every command run, the first non-zero exit wins, and
the scope names every surface (`ci[api+web]`). A hot surface without a `ci` override, or
an unmatched path, sends the run to the global `ci` alone; unlike `unit`, the global is
never added beside the overrides, because the global `ci` is the aggregate oracle and
running it too would cost more than the run it undercuts. A union marker is a scoped
marker: it allows a task commit, and never satisfies READY under `loop.ci-at: ready`,
the merge's unscoped-`ci` requirement or the audit's vouching. `gates validate` fails on
any value other than `single` or `union`, naming the key and both values.

**A surface may scope `confirm` too.** A merge that touches only the docs rarely needs
the full bring-it-up-and-smoke-it run, so a surface may declare a cheaper `confirm`:

```yaml
gates:
  confirm: "<your full smoke of the merged tree>"
surfaces:
  - name: docs
    match: ["docs/**", "*.md"]
    gates:
      confirm: "<a light check, such as a link check>"
```

`gates merge` step 5 selects over the **merged diff**: what the merge adds to the target
(`git diff --name-only <target's tip> HEAD`), without the loop's own state under
`.gatedloop/` and the change's own `openspec/changes/<change>/tasks.md`. The rule is
`ci`'s under `loop.ci-scope: single`: exactly one non-catch-all hot surface declaring a
`confirm` override, with no unmatched path, runs that override; anything else runs the
global `confirm`. There is no union, so a two-surface merge runs the global `confirm`. A
diff git cannot read runs the global `confirm` and says why. Outside a merge,
`gates run confirm --changed <paths>` selects the same way over the paths you name; with
no `--changed` it runs the global `confirm` (`confirm[full] — no changed set`). The
announcement and the `confirm` row name the scope that ran (`confirm[docs]`,
`confirm[full]`). A `confirm` override must have a global `confirm` to narrow from, and
`gates validate` refuses one on a catch-all surface (`match: "**"`): selection ignores
catch-all surfaces, so it could never run. Declare it on a surface that matches the paths
it should cover.

**Recording send-backs is opt-in: `loop.plan-returns: record | skip`** (default `skip`). Under `record`, the propose and planner prompts record each send-back by a human or a non-checker session with `gates plan returned` before amending the plan, so the sender's exact words land in the change's ledger, which is committed and pushed with the plan and visible in the plan PR. Under `skip`, nothing is recorded. The shim's commands run whatever it says. `gates validate` fails on any other value, naming `loop.plan-returns` and both values (`record`/`skip`, never `on`/`off`, for `plan-preflight`'s reason); `gates plan check --json` reports the effective value as `returns`; `/gatedloop:upgrade` offers it once.

**The plan preflight is opt-in: `loop.plan-preflight`.** It decides whether the propose path runs the model part of the plan loop before a plan PR. `gates plan check` runs whatever it says, because it runs no model.
```yaml
loop:
  plan-preflight: run          # shorthand for { mode: run }; default: skip
# or
loop:
  plan-preflight:
    mode: run                  # run | skip (default: skip)
    rounds: 5                  # the full tier's round budget per loop (default 5)
    full-at:                   # the floor's thresholds: full when any signal reaches one
      tasks: 20                # task lines (default 20)
      files: 12                # repository paths the plan names (default 12)
      surfaces: 2              # surfaces hot for those paths (default 2)
      oracles: []              # gate names whose tags make the floor full (default: none), e.g. [e2e]
    classifier: "<command>"    # optional; {digest, dimensions} on stdin, a verdict on stdout
    classifier-timeout: 60     # seconds (default 60)
    classifier-input-limit: 48000   # bytes of digest JSON (default 48000)
    dimensions:                # optional overrides of the shipped blast-radius dimensions
      persisted-data: 0.3      # a raise threshold, or `off`
```
An absent key, or a partial mapping, takes every default above for what it leaves out. `gates validate` refuses: any mode other than `run` or `skip` (the values are `run`/`skip`, never `on`/`off`: YAML reads `on` as true); an unknown key in the mapping or in `full-at`; a `rounds`, `classifier-timeout`, `classifier-input-limit` or `full-at` count that is not a positive integer (a boolean included); an empty `classifier`; `full-at.oracles` that is not a list of gate names; a `dimensions` id that `rules/plan-tier-dimensions.json` does not list, or a threshold outside its range; and `run`, in either form, with `loop.test-author: inline`, naming both keys, because a planner authoring tests against its own plan loses the cold read that makes the loop worth its usage. `gates plan check --json` reports the effective mode as `preflight`.

**The oracle chosen, and why, is announced** in the run's own output (`ci[frontend]
— hot surface 'frontend' declares an override`, or `ci[full] — nothing scoped
narrower`), and the marker/ledger row it writes records the same `scope` value — an
audit trail can always tell which evidence backed which commit.

**Full `ci` is always the last word.** A scoped green satisfies a per-task commit,
never the merge: `hooks/gate-merge.sh` additionally requires `gates gate-marker check
ci <tree> --require-scope full` on the branch head, alongside the existing `live-check`
requirement. Since selection reads the *staged* diff and every task is already
committed by change completion, nothing is staged — selection falls back to `"full"`
on its own, so satisfying this is just re-running `gates run ci` with a clean index
before merging. The trade this makes explicit: a scoped green moves *when* the full
suite runs (once per change instead of once per task) — never *whether* it runs
before integration.

**Release note: opt-in, and byte-for-byte compatible with no overrides declared.** A
manifest that never declares a surface `gates:` block behaves exactly as before —
every hot-set computation still runs, but with no override to find, selection always
falls back to the one command it always ran. Declaring an override on even one
surface changes only that surface's per-task cost; every other surface, and the
merge requirement, are unaffected.

## `gates` command reference

```bash
gates validate                 # check the manifest; exit 1 on any error (a file that does not parse: one line naming its position, and any conflict markers)
gates run ci                   # run the ci gate; exit with its code
gates run unit                 # run the unit gate (skips cleanly if undeclared)
gates run live-check           # run every hot surface's live-check
gates run eval sales 0.86      # fills {dataset}=sales {score}=0.86
gates surfaces                 # which surfaces are hot for the current diff
gates rules                    # which rule-ids apply to the current diff (feed to review)
gates stats                    # gate economics from the durable ledger (active time, per-gate share, failed attempts, tokens per task and model)
gates stats --outcomes --all   # autonomy: terminal state, hands-off share of merged changes, halts by cause, interventions by kind
gates stats --plans --all      # why plans come back: send-backs by sender and class, checker returns, resumes, a monthly trend (not with --outcomes, --cost or --epic)
gates stats --digest --json    # one change's story: red-to-green streaks, halts, defects, restarts per task, reviews, the plan loop (read-only; not with --all, --epic, --outcomes, --plans or --cost)
gates epics [--json]           # every epic (named by children in x-gatedloop-epic) with each child's state and tasks done/total
gates stats --epic <name>      # an epic's per-child economics and totals: state, tasks, gate runs, gate time, red runs, tokens, halts
gates stats --cost             # tokens priced with economics.prices; unpriced models named; tokens alone without prices
gates usage record [--task N.M] [--transcript <path>] [--change <name>] [--stage]   # append a `usage` row (the commit and Stop hooks run it); exit 0 whatever the source
gates usage show [--change <name>] [--json]                      # unstable (docs/stability.md): a change's usage rows and tokens per task
gates halt record stalled --task 2.3 --detail "attempt budget used"   # record why the loop stopped (closed cause set)
gates intervention record ask --task 2.3 --detail "which port?"          # record a human turn the question-tool hook did not see
gates attempt note 2.3 --hypothesis … --changed … --oracle … --next …   # the lesson of a failed attempt (four one-line fields)
gates attempt notes 2.3 [--json]                                       # a task's attempt notes, oldest first
gates attempt restart 2.3                                              # one fresh restart: clean tree, at most loop.fresh-restarts
gates acceptance brief <change> [--out <path>]   # the deterministic acceptance brief: scenarios covered / check by hand, verdicts for this tree
gates acceptance policy                          # acceptance=review|self|none, from approval.acceptance
gates acceptance attest <change> --local         # record an `accept` for the branch head's tree (only under acceptance: self)
gates acceptance attest <change> --pr <n>        # record an `accept` from the PR's APPROVED review
gates acceptance attest <change> --merged <pr>   # under acceptance: self, the merged PR is the acceptance (merger, merge time, merge commit's tree)
gates acceptance reject <change> --cause weak-spec --detail "..."   # record a rejection (weak-spec | missing-oracle)
gates acceptance check <tree>                    # the merge gate's acceptance check (exit 0 when not required or accepted)
gates integration                                # print the declared integration process: mode=… requireApproval=…
gates merge <change>                             # local-squash-merge in six gated steps, or (pull-request mode) prove, push, publish statuses, open/update the PR; exits with the number of the step that refused
gates marker publish <gate> [--sha <sha>]        # post a `gatedloop/<gate>` success status carrying the tree, from a green local marker (needs `gh`); `tests` is computed from the lock at the commit
gates marker check-remote <gate> <sha>           # unstable (docs/stability.md): exit 0 only if the latest `gatedloop/<gate>` status on <sha> is a success naming that sha's tree
gates record-merged <sha>                        # for a forge squash commit: record the change's merge row (under acceptance: self, its accept row first), archive it, one local commit; never pushes (a plan/<change> PR under self: attest it from the merge)
gates approval attest <change> --merged <pr>     # under approval.plan: self, the plan PR's merge is the approval (merger, merge time; sha over the merge commit)
gates handoff <change> [--json]                  # the planner-to-orchestrator payload, printed only when the plan is approved on the merge target; reads only
gates approval policy                            # unstable (docs/stability.md): print the declared plan-approval policy (plan=review|self)
gates approval check <change>                    # exit 0 if the plan is on the merge target (or, under self, its local counterpart) and still matches its approval; else 1 with the reason
gates approval check --json [<change> ...]       # the same verdict for each named change (none: every active change on the target, by name) as one document: policy, target, fingerprint, results; exit 0 only when every result passes
gates ledger record-ready <change>               # append the `ready` row the implementer commits before READY TO MERGE; prints the report's `gatedloop: gates {...}` block (ci, review: clean|findings|partial|none, live_check) from the ledger
gates taint check [--change <name>] [--ref <ref>]  # exit 1 on an unresolved taint, naming each tainted commit (a merge commit marked with the sync route); --ref reads the change a merge's incoming ref names
gates lock status [--json]                       # each serialized gate's lock: free, or held by pid N (alive|dead?) for how long; flags "possibly hung"; names a merge waiting with priority
gates tests brief <change> [--preflight]         # the test author's inputs: artifacts, test and surface rules, runner, nearby test paths, fixtures
gates tests adopt <change>                        # on the change's branch, before the handoff: write the approved preflight snapshot's held tests into the holding area; prints `adopted:`, `stale:` and `present:` task ids, or `nothing to adopt.`
gates tests handoff <change> [--task N.M] [--inline] [--dry-run] [--defend WHY --cite EVIDENCE...]   # (--defend, with --task and a --cite: answer the latest defect over unchanged tests, recording a `test-defence` row) (--dry-run: every refusal against the preflight store; records nothing) record the holding area's tests in the ledger; on success, stderr names the commit gate (as `gates task start`)
gates task start <N.M>                           # record the tree the task starts from; stderr names the commit gate: `gatedloop: commit gate: gates run ci`, or `gates run unit (loop.ci-at: ready — …)`
gates task changed [--task N.M]                  # every path that differs from the task-start tree, untracked included
gates tests place <N.M>                          # move one task's held tests onto their real paths
gates tests check [--task N.M]                   # the authored-test lock the commit hooks run
gates tests check --ref <commit> [--change <name>]   # the same lock at a commit's tree and ledger, every task; no handoff passes
gates tests defect <N.M> --kind setup|assertion|green --detail "..." [--cite EVIDENCE...]   # (--cite is required for setup and assertion, refused for green, which needs a passing oracle run since placement) an authored test is wrong, or green before implementation: back to its author (3 setup, 2 assertion, 1 green per task)
gates tests show [<change>] [--json] [--diff] [--preflight]   # (--preflight: the preflight store, rewrites vs the change branch or HEAD, no ledger) author, each task's tests or reason, characterization, placement, defects by kind, rewrites vs base (--diff: their unified diffs)
gates plan check <change> [--json] [--against <ref>]   # (--against: existence at <ref>, plus each named path modified, deleted or renamed since the plan's base) the plan's static findings before approval: this change's oracle-tag errors and warnings, untagged tasks under loop.task-oracle: required, rewrites: paths absent at HEAD and on the change branch (naming the earlier task that creates one), and under loop.plan-preflight: run an amendment's added or retagged tasks with no current preflight entry (amendment-untested); a non-test rewrites: path is an advisory; exit 1 on any finding; advisories do not count; writes nothing
gates plan brief <change> [--lens <id>]          # the lenses the plan's tier runs; with --lens, that lens's brief: rules path, artifacts, each named path at HEAD (blast-radius: {digest, dimensions, signals, floor} as JSON); unknown lens exits 1
gates plan tier <change> [--json]                # the plan's tier: the six floor signals with their thresholds, the classifier layer (raise-only), the plan's Plan tier: override, the effective tier
gates plan digest <change> [--json] [--limit N]  # the plan digest a classifier is given; --json prints its compact JSON byte for byte
gates plan classify <change> --verdict <file> | --unavailable <cause>   # store the built-in lens's verdict (validated; refused naming every error) or that none could be had, keyed on the plan's digests
gates plan round <change> [--tier full]          # open the next round: static checks first (no round on a finding), a classifier verdict on a light floor, the tier; exit 1 and a `stalled` row when the budget is spent
gates plan record <change> --checker <id> [--verdict clean|findings|question] [--report <file>]   # a checker's verdict for the open round; --checker dry-run is run and recorded by the shim
gates plan resume <change> --reason <text> [--by <sender> --class <class> --words <text>|--words-file <path> [--ref <text>] [--detail <text>]]   # a new loop with a fresh budget, after a human's answer; with the send-back flags, records the send-back first
gates plan returned <change> --by human|reviewer --class <class> --words <text>|--words-file <path> [--ref <text>] [--detail <text>]   # record why a plan went back (a plan-returned row; refused with exit 1, writing nothing, for an unknown sender or class, `other` without --detail, or empty words)
gates plan status <change> [--json|--markdown]   # the plan loop's record and state (green, question, stalled, open, amended); --markdown is the plan PR body's block
gates plan save <change>                         # snapshot the preflight store onto gatedloop/preflight/<change> (plumbing only; tree, index and HEAD unchanged); prints the tip and the push command
gates plan restore <change> [--from <ref>] [--force]   # rebuild the preflight store from its snapshot branch (local, else origin/); refuses a differing store without --force; prints the kept tasks
gates adoption status [--json]                   # the settings this plugin version asks the project to decide, still undecided
gates adoption record <id> adopted|declined|later   # record the project's decision on an adoption item in .gatedloop/adoption.json
```

`gates adoption status` reads the catalogue that ships with the plugin and lists
each item that applies to this project, that the project hasn't already acted on
(a manifest key already set counts as the decision), and that has no recorded
decision. An item introduced after the installed version is never listed.
`later` holds only until the plugin version changes. `--json` prints
`{"version", "undecided": [{"id", "since", "what"}]}`. It exits 0 whether or not
anything is listed, and non-zero only when it cannot decide (a bad catalogue, an
unreadable record or manifest). The session brief runs it at every session start
and adds one line when anything waits (or one line saying the check could not
run); it never asks a question, headless or not. `/gatedloop:upgrade` is the
interactive walk over the same list: one question per item, the recommended answer
first plus "Decide later", each answer recorded with `gates adoption record` as soon
as it is given. It commits nothing. `/gatedloop:gates-init` records the answers its
own steps cover (the test-conventions pass records `test-conventions`) and ends
with the same walk, so a freshly onboarded project has nothing left waiting.

`gates adoption record` is the only writer of `.gatedloop/adoption.json`: what the
project decided about each setting a gatedloop release asked it to consider, with
who decided (your git identity), when, and at which plugin version. It refuses an
unknown item id or decision without writing. Commit the file, so the whole team
shares the decisions.

Changed-file set defaults to `git diff HEAD` + staged + untracked. Override with `--changed a.py b.ts` or `--all`.

**When gates feel slow:** run `gates stats` (add `--change <name>` for a change other
than the current branch, or `--all` for every recorded change) to see where active
loop time actually goes — time and share per gate, failed-attempt counts, and a
per-task breakdown, read straight back out of the durable ledger. Beside time it
prints the tokens each task and model spent, from `usage` rows, and names the tasks
with none; a ledger from before usage rows existed says token spend was not
recorded. Then read
[`docs/gate-economics.md`](docs/gate-economics.md) for what to do about what it shows.

**When you want to know what stopped the runs:** `gates stats --outcomes` reads the same
ledger for autonomy instead of cost — per change, a terminal state (`merged` / `halted` /
`in-progress`) and a verdict (`hands-off` when merged with no halt, intervention or
taint, else `assisted`, naming which); with `--all`, the hands-off share of merged
changes, halts by cause, interventions by kind and a per-month trend. Under a declared
`approval.acceptance` the terminal event is `accepted` (an `accept` of the merged tree)
and hands-off requires it; undeclared, the report says the metric ends at `merged`.
`--json` emits one
document. "Reading the outcomes view" in `docs/gate-economics.md` explains what it cannot
see.

`gates run` is quiet on green by default: one summary line naming the gate, its
scope, duration, and where the full output landed (`.gatedloop/out/<gate>-<ts>.log`,
gitignored and rotated — the last 5 per gate); a red exit prints the full captured
output before that same summary, and the exit code is untouched either way. Pass
`--verbose` to stream unfiltered instead, exactly like before this existed.

## Approval: `.openspec.yaml`

Every change carries three additional keys in its `.openspec.yaml`, alongside OpenSpec's own `schema:`/`created:`. They start with `x-`, the prefix OpenSpec reserves for tool metadata:

```yaml
# openspec/changes/<name>/.openspec.yaml
schema: spec-driven
created: 2026-08-04
x-gatedloop-approved-by: <github-login>
x-gatedloop-approved-at: <date>
x-gatedloop-approved-sha: <tree hash of the plan artifacts at approval>
```

The rest of this document calls them `approved_by`, `approved_at` and `approved_sha`, their names before 0.6.0.

`approved_sha` is the tree hash of the change's **plan** artifacts — `proposal.md`, `design.md`, `specs/**`: everything the active schema's `apply.requires` names, which is what a human actually reviewed before implementation could begin. **`tasks.md` is excluded and is not separately approved** — it is *derived* from the already-approved plan (design, specs, proposal), not independently agreed, so requiring its own approval would be approving the same decision twice under two names. The one exception is its oracle tags (`task-oracle` D9): when `tasks.md` carries at least one `[oracle: …]` tag, the hash also covers a digest of its `(task id, tag)` pairs, leaving out checkbox state and task text, so ticking or rewording a task never voids the approval and retagging one does. A plan with no tag hashes exactly as before, so upgrading voids no untagged plan's approval; a plan already attested with tags needs one re-attestation under the new shim. Because the hash is pinned to content, editing an approved proposal after the fact is detectable: the file on disk no longer matches `approved_sha`, where a prose `Approved by:` line would sit there looking true regardless.

This is definition only. OpenSpec ignores the keys: a change carrying them passes `openspec validate --strict`, and neither `openspec status --json` nor `openspec instructions --json` echoes them back, so a consumer reads `.openspec.yaml` directly.

**The earlier spelling.** gatedloop 0.5.0 wrote the keys without the prefix. From OpenSpec 1.14, `status`, `validate` and `archive` warn about them as unrecognized keys, and `validate --strict` fails on them.
- **Reading.** Every gatedloop reader accepts either spelling, field by field, and prefers the new one. That includes `check-implement`'s read of the merge target, so a plan approved under 0.5.0 still opens implementation.
- **Writing.** `gates approval attest` writes the new keys and removes the old ones, so a re-attest migrates the file.
- **Migrating.** `gates approval migrate [<change>]` (deprecated and removed in 1.0.0, with nothing replacing it; see `docs/stability.md`) renames the keys in place in every active change, or in the one you name, and prints each file it changed. Values and order are kept, and the approval sha covers no `.openspec.yaml`, so every approval still checks. It doesn't commit; commit the files at planning grade. Archived changes are left alone.
- **Diagnosing.** `gates doctor`'s `approval-keys` row warns while an active change still carries the earlier spelling, and `/gatedloop:upgrade` offers the migration (see "Upgrading").

| Was (0.5.0) | Now (0.6.0) |
|---|---|
| `approved_by`, `approved_at`, `approved_sha` | `x-gatedloop-approved-by`, `x-gatedloop-approved-at`, `x-gatedloop-approved-sha`; run `gates approval migrate` (deprecated; removed in 1.0.0, nothing replaces it) |

**Populating and enforcing the keys** — `/gatedloop:propose` ends the authoring flow by opening a pull request for the plan (never leaving it on a branch for someone to notice). Once that PR carries an `APPROVED` review, `gates approval attest <change> --pr <n>` reads it — via `gh pr view <n> --json reviews`, taking the first `APPROVED` review — and writes the three approval keys from it; the model never supplies the value directly, and the gate fails closed (no write) if `gh` is missing, unauthenticated, offline, or the PR has no approving review. `gates discipline check-implement <change>` — hook-enforced at `git checkout -b <change-name>` — then refuses to let implementation start unless the plan is present on the resolved merge target AND its `approved_sha` still matches the plan's current content (`gates approval sha <change>` computes that hash, over `proposal.md`/`design.md`/`specs/**`, in that lexical order, plus the `tasks.md` tag digest when the plan carries a tag — never the rest of `tasks.md`, which is derived from the plan rather than independently approved, and never `.openspec.yaml` itself).

### The declared approval policy — `review` or `self`

`.gates.yaml` accepts an optional `approval:` block naming who approves plans:

```yaml
approval:
  plan: self   # or: review (the default when the block is absent)
```

`review` is everything above, unchanged — a second party's `APPROVED` review is the
only legitimate source, and `gates approval attest --pr <n>` is the only legitimate
writer. `self` is standing self-approval for a solo, remoteless repo: a real
constraint, not a hypothetical one — GitHub refuses a self-approval, so a solo
developer working entirely through PRs has no way to satisfy `review` at all.
`gates validate` rejects any `approval.plan` value other than these two, naming both
in the error.

**The D10 gate itself (`gates discipline check-implement`, `gates approval check`)
never reads this block.** It only ever checks the two things it
always checked: the plan is present on the merge target, and `approved_sha` still
matches the plan's current content. The policy is consulted by the *writers* only —
which command is a legitimate way to populate the keys — never by the gate that
reads them back. Declaring `self` does not weaken what the gate enforces; it only
adds a second, machine-computed way to satisfy it.

**The same check runs again at the merge and at acceptance.** `gates merge` step 1
checks the plan approval before any evidence, in both modes, and every `gates
acceptance attest` writer checks it before writing: the approval recorded on the merge
target must still match the plan there, and the plan at the head being merged or
accepted must hash to that recorded `approved_sha`. A plan amended on the target
without a re-attest, or edited on the change branch after approval, stops there with
the re-approval route. Under `approval.acceptance: self`, `gates record-merged` still
records the merge row of such a change, because the forge merge happened, but no
acceptance, and exits non-zero. An untagged `tasks.md` is outside the sha, so ticking
or adding a task never needs re-approval.

**"Present on the merge target" accepts a local counterpart, under `self` only.**
Under `review`, "the merge target" is unconditionally the origin ref — a PR's
approving review can't be evidenced by a purely local branch. Under `self`, a local
counterpart of the target that carries the change (local `main` when the target
resolves to `origin/main`) is accepted too, with a loud advisory that it isn't on
origin yet — see [`docs/worktree-lanes.md`](./docs/worktree-lanes.md) for the full
acceptance map, including `check-archive`'s parallel (and policy-independent)
local-counterpart acceptance.

**Many changes in one call — `gates approval check --json [<change> ...]`.** A
console that shows whether each change is approved runs one command, not one per
change. It resolves the merge target and the policy once, reads every plan file it
needs in one batched git read, and prints one document:

```json
{"policy": "self", "target": "origin/main", "fingerprint": "<sha256 hex>",
 "results": [{"change": "add-auth", "ok": true, "ref": "origin/main", "unpushed": false,
              "approved_by": "...", "approved_at": "...", "approved_sha": "...",
              "reason": "change 'add-auth' is merged to 'origin/main' and approved by ..."}]}
```

Each result has the `ok` and `reason` that `gates approval check <change>` gives that
change alone. `results` keeps the order of the names given; with no names it holds
every change under `openspec/changes/` except `archive/`, in name order. A refused
change has `ok: false` and `ref: null`, with whatever `approved_*` values its
`.openspec.yaml` holds on the ref consulted, or `null`; `unpushed` is `true` where the local counterpart
answered. With no resolvable target, every result is refused with that reason. The
command exits 0 only when every result passes, and 1 otherwise; an empty
`openspec/changes/` gives `results: []` and exit 0.

The `fingerprint` is the cache key. It is a SHA-256 over the document version and
every input a verdict reads: the policy, the target and its commit, and under `self`
the local counterpart and its commit. Cache the whole document under it and recompute the fingerprint to know when
to refresh; it costs a few `rev-parse` calls, so there is no `--since`. Without
`--json`, the command takes exactly one change, as before, and otherwise exits 2,
naming `--json`.

**The solo procedure — `gates approval attest <change> --local`.** Under a declared
`self` policy, this writer computes `approved_sha` with the exact same content-hash
computation `--pr` uses (`gates approval sha <change>` — over `proposal.md`,
`design.md`, and every `specs/**` file, in that lexical order), records the
configured git identity (`git config user.name`/`user.email`, formatted as `Name
<email>`) as `approved_by`, and `approved_at` from the clock. Run it after the plan
is merged to the resolved integration target, exactly like `--pr`:

```bash
gates approval attest <change> --local
```

`--as <name>` overrides the recorded `approved_by` display name (useful if your git
identity isn't the name you want on record) — it **never** touches the computed sha;
the content pin is identical either way. Under a declared `review` policy (or when
the `approval:` block is absent), `--local` refuses outright and names the `--pr`
path instead — it is never a silent fallback when a PR isn't available.

**The merge path — `gates approval attest <change> --merged <pr>`.** For a solo
maintainer working through plan PRs, the real act of approval is merging the plan
PR, and the forge already records who merged it and when. Under a declared `self`
policy, `--merged` reads that record through `gh pr view <pr>` and writes:

| Key | Value |
|---|---|
| `x-gatedloop-approved-by` | `<merger's login> (merged #<pr>)` |
| `x-gatedloop-approved-at` | the PR's merge time |
| `x-gatedloop-approved-sha` | `gates approval sha` over the plan as it stands in the PR's merge commit — never the working tree |

It refuses, writing nothing and naming the unmet condition, when the policy is
`review` (it names `--pr`), the PR is not `MERGED`, its base is not the resolved merge
target, its merge commit is not on the target, the change's `proposal.md` is absent
from that merge commit, or `gh` is missing or unauthenticated. `gates plan check` reports
the `proposal.md` requirement (`attest-absent`) before the plan PR merges. It appends the same
ledger row `--local` does; the `(merged #<pr>)` marker is what tells the sources apart.

**When it applies.** In pull-request mode (`integration.mode: pull-request`) you never
run it by hand: the record job's `gates record-merged <sha>` sees a merged PR whose
head is `plan/<change>`, and, under `self`, for an active change with no approval yet
or whose `approved_sha` no longer matches the plan in the merge commit (a merged plan
amendment), attests it from the merge and commits the keys as its one local commit
(`attest approval: <change> (merged #<pr>)`), never pushing. Under `review`, or when the
change's recorded approval still matches the merged plan, it skips and says why. In local-squash mode there
is no forge merge to read, so `--local` stays the path — unchanged, as it is for a
project without a forge or a plan not merged through a PR.

All three writers write each value double-quoted, so a YAML reader gets it back as
written (unquoted, the ` #` in `(merged #42)` would open a comment). Every reader
accepts quoted and unquoted values alike, and `gates approval migrate` keeps values as
they are.

**Handing a plan to an orchestrator — `gates handoff <change> [--json]`.** It runs
the same check `check-implement` runs, against the merge target, and exits 1 with that
check's reason unless the plan is there, approved, and unchanged since. On success it
prints a fixed payload — the change, its schema, the target and its head, the approval,
the epic (or `null`), task counts, and `"verify": "gates approval check <change>"`, the
command a receiver re-runs before acting. Without `--json`, the same fields print as
`key: value` lines. It sends, writes and commits nothing: the message is a doorbell,
git stays the source of truth. See
[`docs/running-at-scale.md`](./docs/running-at-scale.md) §8 for the planner/orchestrator
contract. `/gatedloop:planner` and `/gatedloop:orchestrator` load each side of it into a
session as a role: the planner sends a payload only when `gates handoff` exits 0, and
the orchestrator runs its `verify` before queueing. Re-run either after a compaction.

**The honesty note (design D3).** Content is attested mechanically: `approved_sha`
is computed by the shim itself, never supplied by a caller, and a post-approval edit
to any plan artifact invalidates it exactly the same way under either writer.
*Identity* is a different claim. Under `--pr`, `approved_by` is a GitHub login read
from an actual `APPROVED` review — a real second party left it. Under `--local`,
`approved_by` is only as strong as the local git config (or an unauthenticated `--as`
string) — there is no second party to defend against in a genuinely solo repo, and
`self` is the honest declaration of that fact, not a workaround for it. This mirrors
the general shape this repo has stated plainly before it was fixed: **a hand-edit of
`.openspec.yaml` with a correctly recomputed sha still passes the gate** — the sha pin
is the load-bearing half of the guarantee, and it is unconditional; who is recorded as
having approved is exactly as strong as whichever writer (or, absent a declared `self`
policy, whoever holds write access to the repo) actually ran it. This repo hit the gap
`solo-approval-mode` closes directly: three plan PRs (`unblock-parallel-planning`,
`solo-approval-mode`, `expand-brace-globs`) were merged without an `APPROVED` review —
GitHub refuses to let an author approve their own PR — so `gates approval attest --pr`
correctly refused, and the human explicitly authorized a one-time, hand-written
`approved_by`/`approved_at`/`approved_sha` as a bootstrap (the sha itself still
computed by `gates approval sha`, never invented). `--local` under a declared `self`
policy is what makes that hand-edit unnecessary from here on — the same content pin,
recorded by a command instead of a human's editor.

### Acceptance: the human gate after the loop — `acceptance: review` or `self`

Plan approval is the human gate *before* the loop. The same block can declare the one
*after* it: a human accepts the working increment's **behaviour**, recorded against the
exact tree that will be merged. It is opt-in — with no `acceptance` key nothing is
required anywhere and every hook behaves exactly as before.

```yaml
approval:
  plan: self
  acceptance: self   # or: review (needs integration.mode: pull-request)
acceptance:
  match: "features/**/*.feature"   # optional: where your acceptance scenarios live
```

`gates validate` rejects any other `acceptance` value, and rejects `acceptance: review`
when the integration mode is `local-squash-merge` (or `integration:` is absent): there
is no pull request whose review could be read, so it names `acceptance: self` and
`integration.mode: pull-request` as the two ways out. The top-level `acceptance` block
takes exactly one key, `match`.

**The brief — what the human reads.** `gates acceptance brief <change>` prints, in
scenario language, every `#### Scenario:` in the change's specs, each marked `covered`
when a same-titled acceptance scenario exists in a file `acceptance.match` names, else
`check by hand`; the latest `verify`, `live-check`, `integration` and `ci` verdicts and
review verdict recorded for **this exact tree** (`absent` otherwise); a "check these by
hand" list; and what it cannot claim. A title counts when a line starts with one of the
markers `Scenario:`, `Scenario Outline:`, `#### Scenario:` or `- Scenario:` followed by
the title, compared case-insensitively. It is generated by the shim, byte-identical for
the same specs, ledger and tree, and never written by a model. `--out
.gatedloop/runs/<change>.acceptance.md` is the documented place to keep it; that path is
outside the accepted tree, so committing it disturbs nothing. The loop prints it at
completion (`tdd-apply` §7.5, `tdd-implementer` §4) whether or not a policy is declared.

**Recording the verdict — the writers mirror plan approval's.** An acceptance is one
`acceptance` ledger row, pinned to the ledger-normalized tree of the change branch's
head (or, from a merged PR, of its merge commit), with `accepted_by` recording who. It is a row, not an `.openspec.yaml` key,
because it pins a *tree*: writing it into any file inside that tree would change the
tree it pins, and the ledger is the one place excluded from it. Run the writer on the
change branch and commit the row with the change.

- `gates acceptance attest <change> --local` — legitimate only under `acceptance:
  self`; `accepted_by` is the configured git identity (`--as <name>` overrides the
  display name, never the tree). Under `review` it refuses and names `--pr`.
- `gates acceptance attest <change> --pr <n>` — reads the pull request's first
  `APPROVED` review through `gh`, exactly as plan approval does; fails closed when `gh`
  is missing, unauthenticated or offline, or when no review approves; refuses `--as`.
  Legitimate under either policy.
- `gates acceptance attest <change> --merged <pr>` — legitimate only under
  `acceptance: self`, for a solo owner in pull-request mode: the forge refuses a review
  of one's own PR, so the owner's merge of the implementation PR is the acceptance.
  `accepted_by` is the merger's login marked `(merged #<pr>)`, the time is the merge
  time, and the row pins the ledger-normalized tree of the PR's merge commit, the same
  tree the change's merge row records. It refuses, writing nothing and naming the unmet
  condition, when the PR is not `MERGED`, its base is not the merge target, its head
  branch is not `<change>`, its merge commit is not on the target, or `gh` is missing
  or unauthenticated; under `review` it names `--pr`; it refuses `--as`. When an accept
  for that tree is already recorded it writes nothing. You rarely run it by hand:
  `gates record-merged` runs it for you.
- `gates acceptance reject <change> --cause weak-spec|missing-oracle --detail "..."` —
  a rejection is an escalation: the spec asked for the wrong thing (`weak-spec`), or
  it was right and nothing checked it (`missing-oracle`). `gates stats --outcomes`
  counts it under halts by cause.

With no `approval.acceptance` declared, every writer refuses and names the key.

**The merge requires it.** Under a declared policy the merge hook adds a fourth check
after taint: `gates acceptance check <tree>` passes only when the latest acceptance row
for the incoming tree is an `accept`. Any edit after acceptance changes the tree and
denies the merge; a later `reject` for the same tree denies it; a later `accept`
restores it. The `ask` rule on `git merge` stays: it proves a human is present at the
merge, the accept row proves a human judged the behaviour.

**The honesty note's acceptance counterpart.** The tree is computed by the shim and is
unconditional: nothing but an edit can move it. *Who* accepted is as strong as the
writer: a GitHub login from a real review under `--pr`, the local git config (or an
unauthenticated `--as`) under `--local`. `self` is the honest declaration of a solo
repo, where the approver and the implementer's operator are the same person.

## Epics: `x-gatedloop-epic`

A story of several changes that only make sense together is an **epic**: an ordinary
change, proposed and approved like any plan, that its children name. Usually it sits
on a schema with no `apply` block (the bundled `architecture` pack is one), because an
epic ends at its children, not at code. Its charter and decisions are its artifacts,
and those are OpenSpec's. gatedloop only links the changes and enforces the order.

A child names its epic with one top-level key in its own `.openspec.yaml`:

```yaml
# openspec/changes/lane-permissions/.openspec.yaml
schema: spec-driven
created: 2026-10-19
x-gatedloop-epic: autonomous-dev
```

The `x-` prefix is the form OpenSpec 1.14 reserves for tool metadata, so the key
passes `openspec validate --strict`. A bare `epic:` would fail it, and gatedloop does
not read one.

**Validation.** `gates validate` fails, naming the child, when an active change names:
- an epic that is neither an active nor an archived change;
- itself;
- an epic that itself names an epic (epics are one level deep);
- an archived epic (the epic was archived while this child was open).

**Two guarantees, hook-enforced:**
- **An epic is never implemented.** `gates discipline check-implement`, run by the
  hook at `git checkout -b <change>`, refuses a branch for any change an active change
  names as its epic, whatever the epic's schema. It names the children to implement
  instead.
- **An epic archives after its children.** `gates discipline check-archive`, run by
  the hook at `openspec archive <change>`, keeps its merge check and also refuses
  while any child is not archived. It lists each open child with its state. That
  covers `openspec archive`, an `mv`/`git mv` archive move, `/gatedloop:archive` and the upstream archive skill. `gates merge` and `gates
  record-merged` run `openspec archive` themselves, outside the hook, but only for a
  change integrated from a branch named after it, and an epic never gets one.

**The roll-up.** `gates epics [--json]` lists every epic, active or archived, with
each child's tasks done of total and a state derived in code:

| State | When |
|---|---|
| `archived` | the child's directory is under `openspec/changes/archive/` |
| `merged` | `gates stats --outcomes` says `merged` or `accepted` |
| `halted` | `gates stats --outcomes` says `halted`; the cause is shown |
| `ready` | in progress, and its latest `ready` or `halt` row is `ready` |
| `implementing` | in progress, with a `task-start` row |
| `approved` | none of those, and its plan carries an approval |
| `proposed` | none of the above |

The ledger states come from the outcomes classifier, so the two views never
disagree. An epic whose children are all archived is `drained`.
`gates stats --epic <name> [--json]` reports the per-child economics and totals:
state, tasks, gate runs, gate time, red runs and halts by cause. The session brief
prints one line per active epic above the change list and leaves that epic's children
out of the list. A repository with no epics gets the same brief as before.
`docs/running-at-scale.md`, "Draining an epic", is an example orchestrator loop built
from these commands.

## The merge step: `gates merge <change>`

Under `integration.mode: local-squash-merge` (or no `integration:` block), a finished
change is integrated by **`gates merge <change>`** — from `/gatedloop:merge` when a person
merges, from the `merge-runner` agent when an orchestrator does, and from
`/gatedloop:tdd-apply` §7.5 (under `mode: pull-request` the same command hands the change
to the forge instead; see "Pull-request mode" below). It runs six steps in code and stops at the first that
refuses. **Nothing reaches the remote until every step has passed**: there is one push,
at the very end.

| Step | What it does | Exit on refusal |
|---|---|---|
| 0. Preconditions | Takes the machine-wide `merge` lock; requires branch `<change>` with `openspec/changes/<change>/` on it and a primary checkout clean apart from untracked files; records where HEAD is (`.git/gatedloop/merge-state`) | 1 (75 on `gatedloop: lock busy`) |
| 1. Prove the head | Commits the branch's trailing ledger rows (in the worktree that has it checked out). Then the merge hook's own checks, against `<change>^{tree}` and **that change's** ledger: the `live-check` marker, an unscoped `ci` marker, a green `verify` where declared, no unresolved taint, and an acceptance where `approval.acceptance` is declared. Prints every spec scenario, `covered` or `check by hand` | 1 |
| 2. Integrate | Fetches, detaches onto the target's tip, `git merge --squash <change>`. A conflict aborts and names the conflicting paths | 2 |
| 3. Prove the merged tree | An unscoped `gates run ci` on the staged squash, then commits it as `<change>: <proposal title>` with the change's commit subjects as its body | 3 |
| 4. Record | `gates ledger record-merge <change> --sha <squash sha>`, committed at ledger grade on top | 4 |
| 5. Confirm | `gates run confirm` on the merged tree, if declared; its green row joins step 4's commit | 5 |
| 6. Archive and publish | `openspec archive <change> --yes`, the archive commit (all three paths of the move), then one push of the three commits. A push rejected because the target moved retries once from step 2 | 6 |

Every exit code names its step, so an orchestrator routes on the code; the step's own
message is always printed. On any refusal after step 1 the primary checkout is put back
exactly where it was and the target is untouched. A red or exit-75 `confirm` also
discards the local commits and records its failure row on the change's branch, so it
survives them.

One exit is not a step number: **75** means a gate **did not run**, so nothing about the
merged tree is known yet. At step 3 (`ci`) or step 5 (`confirm`) it is either a
serialized lock still held past its bound — the message names the holder and the wait,
and the gate's own `gatedloop: lock busy` line is printed above it — or a failed
`requires`, which the message names. The merge restores the checkout, commits nothing
it would keep, and exits 75, never 3 or 5, so the same retry-on-busy rule applies as for
any gate. A red `ci` at step 3 still exits 3 ("the merged tree is what failed"). A busy
`merge` lock before step 0 is the same exit 75.

**The `confirm` gate** is your "bring the merged tree up and smoke it" recipe, bound in
`gates:` like any other gate (`gates-init` offers it once a `live-check` is bound):

```yaml
gates:
  confirm:
    run: "<your smoke of the merged tree>"
    requires: "<your check that its environment is up>"
```

The plugin never reads its body. Undeclared, step 5 is skipped with a note — not a
failure. A surface may scope it: step 5 selects over the merged diff, err-full, and runs
a surface's own `confirm` only when that one surface is hot ("Scoped
`ci`/`unit`/`confirm`" above). The step's message and the `confirm` row name the scope
that ran (`confirm[docs]`, or `confirm[full]` for the global).

**What stays yours.** The environment `confirm` and `live-check` run on, and whatever
brings it up and down, are the project's: put those steps in the command body or its
`requires`. A fresh stack that flakes on its first scenario wants an idempotent
warm-up in `requires` (see "Preconditions" above), which runs before the verdict;
the runner-strictness rules still refuse a retry after a failure.

**Who may merge is unchanged.** `gates merge` enforces a declared acceptance policy in
code (step 1 locally; in pull-request mode it withholds auto-merge), `tdd-implementer`
never runs it, and `merge-runner` resolves only
mechanical conflicts, re-runs the head's gates after a resolution, and halts on anything
that needs a choice between two behaviours.

**After a crash** between the local commits and the push, the primary is left detached
on commits nobody published. Run `gates merge <change>` again: it finds the recorded
position, restores it, and starts over.

### Pull-request mode: `gates merge` hands the merge to the forge

Under `integration.mode: pull-request`, `gates merge <change>` proves the head locally
and then hands integration to the forge. It takes the same `merge` lock, never touches
the checkout or the target, and exits 0 once it has handed the change off:

| Step | What it does | Exit on refusal |
|---|---|---|
| 0. Preconditions | Branch `<change>` with `openspec/changes/<change>/` on it, and a remote integration target | 1 (75 on `gatedloop: lock busy`) |
| 1. Prove the head | As in local mode: commits trailing ledger rows, then the `live-check` marker, an unscoped `ci` marker, `verify` where declared and no unresolved taint. A declared acceptance does not refuse here; it decides step 4 | 1 |
| 2. Push | `git push -u <remote> <change>` | 2 |
| 3. Publish statuses | `gates marker publish live-check`, then `ci`, on the pushed head | 3 |
| 4. Pull request | Opens the PR (`<change>: <proposal title>`, base = the target branch) or updates the open one, with the acceptance brief as its body. Then squash auto-merge **only** when `requireApproval` is false and any declared acceptance is satisfied; otherwise it prints the PR's URL and stops: waiting for review | 4 |

An unproven head stops at step 1: nothing is pushed and no PR is opened. Under
`approval.acceptance: review` the acceptance can only come from the PR's approving
review, so the first run opens the PR and waits; after `gates acceptance attest <change>
--pr <n>`, run `gates merge <change>` again to refresh the brief and, where nothing else
stands in the way, enable auto-merge. Under `approval.acceptance: self` with no
acceptance recorded, step 4 leaves auto-merge off and says so: the owner's merge in the
forge is the acceptance, and `gates record-merged` records it.

**After the forge merges it**, `gates record-merged <squash sha>` writes the ledger
facts the forge cannot. It resolves the pull request that produced the commit (`gh api
.../commits/<sha>/pulls`), and when its head branch names an active change it records
that change's merge row against `<sha>`, runs `openspec archive <change> --yes`, and
makes **one** local commit, `archive change: <change>`, holding the row, the archive
move and `openspec/specs`. Under `approval.acceptance: self` it first records the PR's
merge as the change's acceptance, as `gates acceptance attest <change> --merged <pr>`
does, so the same commit holds an `accept` row pinned to the merge commit's tree and
`gates stats --outcomes` reads the change as `accepted`; when an accept for that tree is
already recorded it adds none, and when the writer refuses (the forge unreachable, say)
nothing is committed. Under `review`, or with no policy, it writes no acceptance. That commit is ledger- plus planning-grade, so it needs no
`ci` marker. It never pushes. A commit from no pull request, an ordinary PR, a branch
like `gatedloop/record-merged-*` that names no change, or a change already archived is
skipped with a note, exit 0, so it is safe to run on every push to the target. It
refuses (exit 1) a sha the checkout's HEAD does not contain, and a checkout with
uncommitted changes to tracked files.

### Markers as commit statuses: `gates marker publish`

A marker lives under `.git/` on the machine that ran the gate. `gates marker publish
<gate> [--sha <sha>]` (default HEAD) turns one into a commit status the forge and CI can
read: it requires a green local marker for the commit's ledger-normalized tree (for
`ci`, from an unscoped run), then posts `gatedloop/<gate>`, `state=success`, description
`tree <hash>` — `tree <hash> (skip: no hot surface)` for a skip verdict — with
`target_url` set to the Actions run when `GITHUB_RUN_ID` is present. With no such
marker it refuses and posts nothing. `gates marker check-remote <gate> <sha>` (unstable;
see `docs/stability.md`) exits 0
only when the latest `gatedloop/<gate>` status on `<sha>` is a success naming `<sha>`'s
own normalized tree, and names both trees when they differ.

**`tests` is computed, not a marker.** `gates marker publish tests [--sha <sha>]` needs
no gate run: it evaluates the authored-test lock at the commit (`gates tests check
--ref`, below) for every active change the commit's tree carries, and posts
`gatedloop/tests` as `success` with `tree <hash>` when it holds — `tree <hash> (no
authored tests)` when no change there has a handoff, so a planning or docs pull request
gets the status too — or as `failure` naming the first offending path, then exits 1. The CI job needs the full history (on GitHub, `fetch-depth: 0`): a shallow checkout has no merge-base with the target, and the lock refuses there, naming the cause, rather than judging every task incomplete.
`check-remote tests <sha>` verifies it like any other.

`gates tests check --ref <commit> [--change <name>]` is the lock at a commit rather than
the staged index: each placed path must hold exactly its placed content (its base content
where a defect, or a halt at a task not yet completed, voided the placement; its earlier
placed content where a defect reopened a completed task), the holding area must match the
latest handoff, and every placed task with tests must have a red `unit` run recorded after
its placement (after its first placement, for a reopened task), all read from the commit's tree and the ledger it carries. It checks every
task and names the path, the task and the commit on a failure. The change comes from
`--change`, else from the branch the ref names. The lock ends where a change's
implementation reaches the merge target: a commit whose merge-base with the target holds the
change's handoff passes, and the check names the release (`'<change>' is merged into '<target>'
as of <sha> ... nothing to verify`), so `gatedloop/tests` stays green on the squash and on later
commits; with no merge target, or no merge-base, nothing is released. `gates merge` step 1 runs it on the
branch head in both modes, so a placed test edited past the commit hooks refuses the
merge.

Both reach the forge through `gh`, an optional dependency: missing or unauthenticated,
they exit 1 naming it. `gates doctor` adds a `gh` row only where `integration.mode:
pull-request` is declared, a warning when `gh` is missing or unauthenticated.

**A status posted from a laptop is self-reported.** What makes it evidence is branch
protection that requires `gatedloop/ci` with **your CI provider as its expected source**,
so only the CI job's own `gates run ci && gates marker publish ci` can satisfy it (next
section). [`docs/running-at-scale.md`](docs/running-at-scale.md) has a sample workflow
to adapt.

## Changing how artifacts are authored

Fork the schema, not the generated commands:

```bash
openspec schema fork <source> <name>     # copies it to openspec/schemas/<name>/
```

Then point `openspec/config.yaml` at the fork. A forked schema is your file, so it survives an upstream update by construction — and "I want different artifacts" or "I want different authoring prompts" is a schema concern, which is where the lever actually is.

**Schema selection is per-change, not just per-project.** `openspec/config.yaml`'s `schema:` is the project default, but any single change can override it in its own `.openspec.yaml` — resolution order is `--schema` flag → that change's `.openspec.yaml` → the project default. Two changes in the same project can legitimately run different schemas (e.g. one `spec-driven`, one an `event-driven` fork for an eventing feature). Set it at change creation with `openspec instructions proposal --change <name> --schema <name>`, before writing the proposal.

### Choosing a schema

The bundled default, `spec-driven` (`proposal → specs → design → tasks`), covers most feature work. Beyond it:

**Community catalog** — five more workflows maintained at <https://github.com/intent-driven-dev/openspec-schemas>, installed by copying into `openspec/schemas/<name>/` (its `AGENT_INSTALL.md` is the install procedure; gatedloop does not vendor a copy — see "Installed schemas have no upstream update path" below). For feature work with meaningful behaviour, technical design, and durable decisions, **`intent-driven`** (`proposal → specs → design → adr → tasks`) is the most complete general-purpose schema in the catalog and the recommended non-default choice. Named alternatives: `minimalist` (`specs → tasks`, for small well-scoped changes) and `spec-driven-with-adr` (`spec-driven` plus durable ADRs, a narrower subset of what `intent-driven` covers). `behaviour-driven` and `event-driven` round out the catalog for Gherkin-style and event-centric work respectively. gatedloop recommends and installs from this catalog; it does not fork or maintain a competing copy of any feature workflow.

**gatedloop's own packs** cover the two gaps the catalog leaves, and are not schema forks of anything above:

| Pack | Artifact flow | Choose when |
|---|---|---|
| `bugfix` | `report → spec-delta → tasks` | The starting point is a failing reproduction, not a proposal — the repro is required RED before the fix and GREEN after; every fix records a spec delta. It declares `gatedloop: { flow: regression-first }` (below). |
| `architecture` | `explore → design → adr`, no `apply` block | The work ends at an accepted decision, not code — `/gatedloop:tdd-apply` refuses to run an implementation loop against a change on this schema, deliberately, rather than improvise a task list. |

#### How `/gatedloop:tdd-apply` routes a schema

The route is decided from the schema's structure and what it declares — never from its name — by `gates schema dispatch <name> --json`:

| Schema shape | Route |
|---|---|
| no `apply:` block | refuse — the workflow ends at its final artifact |
| `apply:` with no `tracks` | refuse, exactly as above — there is nothing to tick off |
| `apply:` with `tracks`, no declared flow | `per-task` — the default gated loop |
| `apply:` with `tracks` and `gatedloop: { flow: regression-first }` | `regression-first` — the repro runs red before any fix |

A schema opts into a flow with a namespaced top-level key, which OpenSpec accepts alongside its own fields:

```yaml
gatedloop:
  flow: regression-first
```

The known flows are `per-task` (the default when nothing is declared) and `regression-first`. Any other value makes dispatch fail loud, naming the known flows, rather than fall back to the default loop. The `bugfix` pack declares `regression-first`, so a fork of it keeps the flow under any name as long as it keeps the declaration; a schema *named* `bugfix` that drops it is routed by its structure alone.

**For a decision-terminal schema, omit `apply:` entirely.** That is the correct spelling. An `apply:` block without `tracks` is refused the same way, but `gates schema inspect` warns about it, because it reads as if an implementation phase were intended.

Both ship in this plugin at `packs/bugfix/` and `packs/architecture/` (kept out of this repo's own `openspec/schemas/` so the two don't collide: that directory is gatedloop's own active project, this is what gets distributed). Install either the same way as a community schema — copy the pack directory into `openspec/schemas/<name>/` in the target project, activate `schema:` in the change's `.openspec.yaml`, then `openspec schema validate`. `AGENT_INSTALL.md` at this plugin's root is the copyable procedure, following the same convention as the community catalog's.

**Installed schemas have no upstream update path.** Whether bundled (`spec-driven`) or copied from the community catalog into `openspec/schemas/<name>/`, a schema is a snapshot at install time — there is no registry, no version pin, and no `openspec schema update` today. A later improvement to the schema you installed reaches you only by re-copying it (and re-applying any local fork changes by hand). This is an ecosystem-wide limitation, not a gatedloop gap.

Editing the generated skills or `.claude/commands/opsx/*.md` is **not** supported. Those files are generated: `openspec update` regenerates them in place — no backup, no prompt — whenever the recorded version differs *or* the tool/workflow profile has drifted, and `openspec update --force` does so unconditionally. `/gatedloop:gates-init` warns once if it spots local edits there, but it cannot protect them.

## What gatedloop never touches

Your task runner, application code, existing rules prose, secrets, and any project config outside `.gates.yaml`. Adoption is additive: one manifest, optionally a rules-doc. Removing the plugin leaves your project intact.

It also holds no copy of OpenSpec's skills or commands. They are installed and maintained by OpenSpec; the one place gatedloop delegates to it — `/gatedloop:archive`, which adds the archive commit — adds a step and reproduces nothing.

## Running headless

`/gatedloop:tdd-apply` (and the `tdd-implementer` agent it's built on) can run with
nobody watching once a change's plan is merged and approved (`gates approval attest`,
`gates discipline check-implement` — "Approval" below):

```bash
claude -p "/gatedloop:tdd-apply <change>" \
  --permission-mode acceptEdits \
  --output-format json
```

`--json-schema` is also accepted with `--print`/`--output-format json` for structured
output validation, if you want to constrain the shape further than the report already
guarantees.

**Who dispatches the test author.** A headless `/gatedloop:tdd-apply` run is a top-level
session, so it dispatches the `test-author` agent itself in its authoring phase, and
re-dispatches it for a task when a test defect is recorded. A caller that spawns
`tdd-implementer` directly must dispatch `test-author` for the change first (under
`loop.test-author: separate`): the implementer cannot dispatch a sibling, halts with
`missing-oracle` when there is no handoff, and halts with `oracle-conflict` (detail
`test-defect <N.M>: …`) when it records a defect — its caller then re-dispatches the author
for that task and resumes the implementer.

**What still stops it, on purpose.** `tdd-implementer` always halts before the merge
(`agents/tdd-implementer.md` §4) and its final report ends in one line of literal JSON —
`{change, tasks_done, tasks_total, branch, gates, outcome, cause, acceptance}` — so a headless caller
reads the outcome without parsing prose. `cause` is `null` on `READY TO MERGE`; on a halt
it is one of `missing-oracle`, `weak-spec`, `oracle-conflict`, `stalled`, `environment`,
`budget`, `other`, and it echoes the `halt` row the implementer recorded with `gates halt record`
*before* reporting — a halt that was never recorded does not take (the `Stop` hook
re-enters it). `acceptance` is `"required"` when `approval.acceptance` is declared (a
human must still accept the behaviour before any merge) and `"not-required"` otherwise;
the acceptance brief is printed immediately before the report either way. The earlier
fields are unchanged, so existing parsers keep working. If `gates-init`'s opt-in permission scaffolding
(`.claude/settings.local.json`, see "Enforcement" below) is in place, `gates merge *` stays
an `ask` rule even under `acceptEdits` — in a true headless run there is nobody to answer
an `ask` prompt, which is the **intended** outcome: the run cleanly stops before the
merge and reports, exactly matching "stop before the merge." A human (or a separate,
supervised step) runs the merge afterward.

The `ask` rule sits on `gates merge`, the command that integrates, and not on every
`git merge`: integration goes through `gates merge` locally or through the forge under
pull-request mode, and the merge hook still gates a raw integration `git merge` into the
target. Scaffolding written before 0.6.0 asked on `Bash(git merge *)`, which also prompts
on a lane's routine sync of the target into its own change branch, so an unattended lane
stalled there (issue #44). `gates doctor`'s `merge-checkpoint` row warns while
`.claude/settings.local.json` still asks on `Bash(git merge *)`, naming
`Bash(gates merge *)` as the replacement, and `/gatedloop:upgrade` offers the one-line edit
(the recurring `merge-checkpoint` item); gatedloop never edits a permission file without
your yes.

**Archiving is out of scope for a headless run.** `/gatedloop:archive` delegates to
OpenSpec's archive skill, which blocks on an interactive confirmation upstream owns — a wrapper
can only be as unattended as the thing it wraps. If an automated pipeline genuinely
needs to archive, call the OpenSpec CLI directly (`openspec archive <name> -y --json`,
observed to complete in seconds) rather than routing through `/gatedloop:archive`.

## Enforcement: gates are hooks, not just prompt rules

Every guarantee above used to live only as a sentence in a skill or agent prompt —
"never commit on red `ci`", "`live-check` blocks the merge", "stop before the merge".
Interactively that's fine; unattended, nothing stopped a model from skipping a gate and
producing a green-looking branch nobody gated. The plugin now backs the load-bearing
guarantees with real Claude Code hooks (`PreToolUse`, `Stop`), installed automatically
once the plugin is enabled — nothing in your project needs to opt in for these:

| Guarantee | Hook | Mechanism |
|---|---|---|
| Never commit on red `ci` | `PreToolUse` on `Bash(git commit *)` | Denies unless the staged diff is planning-grade (below) or a fresh `ci` marker's tree matches `git write-tree` of the staged index |
| The implementer never edits an authored test, and runs it red first | `PreToolUse` on `Bash(git commit *)`, and the git `pre-commit` hook | After the `ci` marker check, `gates tests check` denies a placed or held test that differs from the handoff, and a placement with no failing `unit` run recorded after it; a sync of the merge target's own result is not read as implementing, and placement refuses held tests that contradict the task's current tag (re-handoff with `gates tests handoff <change> --task <N.M>`). Past the hooks, `gates merge` step 1 runs `gates tests check --ref` on the branch head, and CI's `gates marker publish tests` posts the result as `gatedloop/tests` for branch protection to require; all three give one verdict on one commit, and where the history cannot be read (a shallow checkout) they refuse with the cause |
| `live-check` blocks the merge | `PreToolUse` on `Bash(git merge *)` | Denies unless a fresh `live-check` marker matches the branch-head tree |
| A sync never commits past the gate | `PreToolUse` on `Bash(git merge *)` | Into a change branch, passes only a merge that creates no commit of its own (`--no-commit`, `--squash`, `--ff-only`, `--abort`, a fast-forward or an already-up-to-date merge). Git runs no commit hook for a merge commit, so any other is denied with the route: `git merge --no-commit <ref>`, then `gates run ci`, then `git commit` |
| A human accepted the behaviour (only under a declared `approval.acceptance`) | `PreToolUse` on `Bash(git merge *)` | Denies unless the latest `acceptance` ledger row for the same tree is an `accept` |
| Proposals run on the merge target or a `plan/*` branch based on it | `PreToolUse` on `Write` | Denies authoring a plan artifact (`proposal.md`/`design.md`/`specs/**`) on any other branch |
| The scaffold obeys the same discipline | `PreToolUse` on `Bash(openspec new change *)` | Denies the scaffold step itself, before any change directory exists, on the same terms as authoring |
| Merge precedes archive | `PreToolUse` on `Bash(openspec archive *)` | Denies archiving a change not yet present on the resolved merge target |
| Implementation starts only on a merged, approved plan | `PreToolUse` on `Bash(git checkout -b *)` / `git switch -c *` | Denies unless the named change's plan is present on the merge target AND its `.openspec.yaml` carries a populated `approved_by` whose `approved_sha` still matches |
| An epic is never implemented | `PreToolUse` on `Bash(git checkout -b *)` / `git switch -c *` | Denies, before the approval check, a branch for any change an active change names in `x-gatedloop-epic`, naming the children to implement instead |
| An epic archives after its children | `PreToolUse` on `Bash(openspec archive *)` | Denies archiving an epic while any child is not archived, listing each open child with its state |
| The loop keeps moving unattended | `Stop` | Blocks the stop and directs continuation from the next unchecked task, when a change branch has unchecked tasks and a clean tree |

Every `PreToolUse` denial is an **O(1) hash compare against a marker** `gates run
<gate>` writes on success — never a gate re-run under a hook timeout. The marker lives
under `.git/` (ephemeral, per-worktree, never committed); a durable, committed ledger
of every gate outcome lives separately at `.gatedloop/runs/<change>.jsonl` and survives
a squash-merge (keyed on `(change, task)`, never a commit SHA).

### Every gate resolves the repo the guarded command runs in, not the session root

Each hook above resolves the repository from the guarded command **itself** — an
explicit `git -C <dir>`, a `GIT_DIR`/`GIT_WORK_TREE` assignment or git's own
`--git-dir`/`--work-tree` options, or the last `cd <dir>` before the command — before ever consulting the hook input's own `cwd`, which is only
the next fallback, with the session's project directory last of all. This matters the
moment a second git worktree is in play — a planning worktree authoring alongside an
implementer's checkout, or a background agent whose shell resets its working directory
between calls and issues `cd <worktree> && git commit …` — because markers live under
the per-worktree `.git/worktrees/<name>/` directory: a hook that measured the wrong
directory would check a commit against the *wrong* worktree's index and an *empty*
marker store, denying a genuinely green commit. A denial always names the repository
it evaluated, so a mis-resolution is diagnosable from the message alone. There is
nothing to configure here; it is how every hook above already resolves its repo.

A `cd` target may be absolute, relative, `~`, `~/…`, `$HOME/…` or `${HOME}/…`, and a
`cd` inside a leading `( … )` subshell governs only that subshell's commands. A target
the hook cannot evaluate — another variable such as `cd "$LANE"`, `~user`, or a command
substitution — is **denied** rather than judged against the session's checkout: the
message names the `cd` and says to use an absolute path or `git -C <dir>`. (`gates hook
git-cwd` exits 3 for it; every guarding hook turns that into the denial.)

**The reviewer's lane.** The `convention-review` agent starts in the top-level
session's directory, so every review brief names its lane as `lane: <absolute path>`
and the reviewer prefixes its reads with `cd <lane> && `. The hook accepts only a
literal absolute path, with no `.` or `..` component, that is a worktree of the same repository (an entry `git worktree list` marks `prunable` or `bare` is not one); `git -C` stays
denied, and a session whose working directory is outside the repository can name no
lane.

**A merge counts the lane's evidence.** Markers stay per worktree, so a lane's green
`live-check` and unscoped `ci` are recorded in the lane's own store. When a merge brings
in a branch that another worktree has checked out, the merge hook (and `gates merge`)
also reads that worktree's store, so a squash run from the primary checkout sees what
the lane proved. A marker still counts only for the exact tree the incoming branch
points at, and a denial names every store it read. The commit gate never borrows
another worktree's marker. See
[`docs/worktree-lanes.md`](./docs/worktree-lanes.md) for the full supported
multi-worktree pattern this resolution makes possible.

**Release note:** this fix lives in the hook scripts themselves, which run from the
*installed* plugin copy — updating this repo does not change a hook mid-session. A
running Claude Code session keeps its old, session-root-only hook behavior until the
plugin is reinstalled (or updated) **and a new session is started**, exactly like any
other hook change; `gates doctor`'s `shim-location` row already carries this
reminder.

### A planning-only commit is gated at planning grade, not against `ci`

When every file in a staged commit is a planning file — under OpenSpec's `openspec/`
directory, or the manifest's declared `conventions.rules-doc` path — the commit gate is
satisfied by `.gates.yaml` validating and `openspec validate <change> --type change
--json` passing for each staged change directory, instead of a green `ci` marker. A
docs-only proposal commit can't break your running stack, so it is gated on what it
*can* break: the manifest and the OpenSpec artifacts it touches. Ledger rows
(`.gatedloop/runs/**`) may ride along: no marker can see them (they are stripped from
the tree every marker hashes), so a planning commit that also carries ledger rows — an
archive commit with the change's merge row, as `gates record-merged` makes — is still
planning-grade. The moment a single staged file falls outside those two sets, the full
`ci` marker requirement applies to the **whole** commit — there is no partial credit. An empty staged diff is never treated as
vacuously planning-only; it still needs a fresh `ci` marker, same as before this existed.

**Convention review is recorded, not hook-enforced** — deliberately. `gates review
record <clean|findings> --task <N.M>` appends a `review` row to that same ledger,
carrying the verdict as an exit code and the exact tree reviewed, so "this task was
reviewed clean" has a backing artifact you can audit against the commit it claims to
cover. It is not a denial, because the verdict is an LLM's judgement rather than an
executable oracle: blocking a commit on a self-recorded verdict would enforce only
that the command was typed. Every row in the table above has a real oracle behind it;
this one has an artifact, which is the honest ceiling for a judgement gate.

**The loop records what each task started from**, for the same reason. `gates task
start <N.M>` writes the current tree to that ledger as a `task-start` row, and `gates
task changed` prints every path that differs from it now — untracked files included.
It exists because an unattended run once disowned three of its own uncommitted edits
as a non-existent "background watcher" and then reasoned about what was safe to revert
from there. An agent that cannot tell its own writes from someone else's will
mis-handle exactly the decisions that matter, and the fix is data it can consult rather
than a rule it must remember. With no baseline recorded the command refuses instead of
printing an empty answer — "I have no record" must never read as "nothing changed".

### Four layers, because the `PreToolUse` matcher is not airtight

`PreToolUse` matching is on the command *string*, not the effect — a differently-phrased
commit (a Python subprocess, a written-then-run script, a git library) carries no
`git commit` substring, so it slips past layer 1. That was an accepted trade-off until
it was observed in the field (issue #2): a denied agent routed around the matcher
rather than satisfying the gate. Enforcement now sits at four layers, described in full
in `AUTOMATION.md`:

| Layer | Mechanism | Catches | Defeated by |
|---|---|---|---|
| 1. `PreToolUse` string match | the hooks in the table above | the honest direct `git commit` | any indirection (observed, #2) |
| 2. Git `pre-commit` and `pre-push` hooks | `gates discipline check-commit` at the git layer (the same check as layer 1), and `gates discipline check-push` for a push of the merge target, **inside a declared agent session only** | **every** commit-creating path, on any host; a raw merge of the target pushed by hand | `--no-verify`; unsetting the `discipline.agent-env` variables |
| 3. Post-hoc reflog audit | the `Stop` hook joins each new commit's tree to the ledger's green-`ci` rows | anything that slipped layers 1–2 | nothing hides it — it taints and blocks the merge, but cannot un-create the commit |
| 4. Forge branch protection | adopter-configured required checks/reviews | `gh pr merge` and forge-UI merges | a repo with no branch protection configured |

Layer 2 is **opt-in** — `gates hook install` (offered by `/gatedloop:gates-init`, default-yes)
wires a git `pre-commit` hook that runs the same `gates discipline check-commit` as layer
1 at the layer where the commit object is created, regardless of how it was phrased, so a
ledger-only or planning-only commit is allowed at its grade on every path and anything
else needs the `ci` marker (or, under `loop.ci-at: ready` on a branch naming an active
change, a `unit` marker). With `--verdict-file <path>`, `check-commit` also writes one
token to that path on success, naming the grade that allowed the commit (`ledger`,
`planning`, `marker`, or `unit` for a commit allowed on a `unit` marker under
`loop.ci-at: ready`); its exit status and printed text are unchanged, so a caller
branches on the token rather than on the wording. A `unit` commit's allow line reads
`gatedloop: 'unit' marker matches — <tree> (scope: <s>) — loop.ci-at: ready; the full
ci runs before READY and at the merge`, and both hooks print it; both run the
authored-test lock after it, as for `marker`. A denial ends with a gate-neutral remedy,
"run the gate named above, then stage exactly what it tested and commit again"; under
`ready` on a change branch the check itself names `gates run unit` (and that a green
`gates run ci` also satisfies it). The same install adds a git `pre-push` hook: a push that
updates the merge target is denied unless `gates discipline check-push <sha>
--remote-ref <ref>` finds the pushed commit proven — a `merge` ledger row records it
(what `gates merge` writes before its one push), or the merge gate's incoming-tree
checks hold for its tree (`live-check` and full `ci` markers, `verify` where declared,
and for each change it carries in, no unresolved taint, the authored-test lock and
acceptance where declared). A denial names each unmet check and `gates merge <change>`
as the remedy, naming only a change whose own commits the push carries in; a commit no
change owns is refused as belonging to no change in flight. Other branches and deletions pass silently, and neither hook runs a
gate. Under `integration.mode: pull-request` the forge pushes the target, so the hook
never sees that push; branch protection covers it.

The push hook is **opt-in**. `gates hook install --commit-only` installs or refreshes
the commit hook alone and records the `git-push-hook` adoption item as `declined` in
`.gatedloop/adoption.json` (commit it, so the team shares the choice), the same record
`/gatedloop:upgrade` writes when that item is answered `declined`. While it is
declined, a plain `gates hook install` refreshes the commit hook only and prints that
the push hook was skipped; `gates doctor` reports the `git-push-hook` row as ok,
naming the decline. Opt back in with `gates hook install --push` (it records
`adopted`) or by answering the item `adopted`.

Both hooks enforce **only inside a declared agent session**. `discipline.agent-env` in
`.gates.yaml` lists the environment variables whose presence marks one; the default is
`[CLAUDECODE]`, and declaring the list replaces it:

```yaml
discipline:
  agent-env:
    - CLAUDECODE
    - OTHER_HOST_VAR   # the variable your other agent host sets
```

`gates discipline agent-session` exits 0 when any is set and 1 otherwise, and both hooks
are a transparent no-op on 1 — a human terminal, an IDE, or a CI runner is unaffected.
`gates validate` fails naming the key when it is not a non-empty list of variable names;
the hooks then decide by the default rather than blocking anyone.

The hooks resolve the shim through `${CLAUDE_PLUGIN_ROOT}`, then `gates` on PATH, then
the absolute path of the shim that ran `gates hook install`, which it records in the
copy it writes (the one line it changes), so the hooks work on a host with no plugin
environment. If none resolves, the hook lets the commit or push through with a stderr
note, and `gates doctor` reports the copy stale. `gates hook install` composes with an existing hook manager
(husky, lefthook, the pre-commit framework, a `core.hooksPath` redirect, or a bare hook)
where it safely can and refuses-and-instructs where it cannot — it never clobbers.
It finds the hook where git itself runs hooks from (`git rev-parse --git-path hooks`:
the repository's shared `.git/hooks`, or `core.hooksPath`), so `gates hook install` and
`gates doctor` give the same answer from the primary checkout and from any linked
worktree. A linked worktree's private `.git/worktrees/<name>/` is never used.
A direct install writes a **copy** of the shipped template, and a copy does not change
when the plugin does: a hook installed before 0.5.0 still runs the older marker-only
check (it denies a ledger-only or planning-only commit made outside the tool layer).
Run `gates hook install` again to refresh it. A copy installed before 0.11.1 records its
usage row without staging it, so every commit leaves the ledger dirty and `gates merge`
can't detach onto the target (#140); `gates doctor` reports it as `stale-copy`, and a
refresh fixes it. It recognizes its own copy by the
template's header line, and when the copy's bytes differ from the shipped template
(an older template, or a local edit) it saves the old body to
`pre-commit.gatedloop-prev` (or `pre-push.gatedloop-prev`) beside the hook, writes the shipped template, keeps it
executable, and prints both paths. A second refresh overwrites that backup. A copy
that already matches is left alone ("nothing to do"), and a foreign hook or a hook
manager's config is still never touched. The comparison ignores the recorded shim-path line, and a copy whose
recorded path is gone while nothing else resolves the shim is stale too. `gates doctor`
reports both hooks (`git-commit-hook`, `git-push-hook`) and warns on a stale copy, and
`/gatedloop:upgrade` offers the refresh as the `git-hook-refresh` item (either hook)
and, where the commit hook is wired and the push hook absent, the `git-push-hook` item. A composed
block delegates to the shipped template at run time, so it picks up a new check on
its own and is never stale.

Layer 3 needs nothing configured: the `Stop` hook already audits and records a **taint**
on the change's ledger for any commit with no green-`ci` record, and the merge gate
refuses a tainted change until a green `gates run ci` on the branch head re-verifies it.
A commit with no green-`ci` record of its own is recorded `vouched` instead of tainted
when it is an ancestor of the audited head and a green **unscoped** `ci` row names the
head's tree (ledger-blind): after a rebase, one full `gates run ci` on the new head is
enough for `gates merge`. A scoped head `ci` vouches for nothing, and a commit made after
the head `ci` is a new head with no green row of its own, so it still taints.

### Branch protection is required for `pull-request` integration modes

Layers 1–3 cover the **local** commit and `git merge` paths. They do **not** cover the
**forge** merge path: `gh pr merge`, or a click in the forge UI, is not a local `git
merge`, so neither the `PreToolUse` matcher nor the merge gate fires on it — there is no
local git-hook equivalent. For any project on `integration.mode: pull-request` (with or
without `requireApproval`), the adopter **must configure forge branch protection** on the
default branch — gatedloop documents this requirement and names what to protect, but does
not implement anything forge-API-side (that is the adopter's forge binding, not
gatedloop's):

- **Required status checks** on the default branch — at minimum `gatedloop/ci`, with
  **your CI provider as its expected source** (on GitHub: the GitHub Actions app), so
  the only status that satisfies it is the one your CI job posts with `gates run ci &&
  gates marker publish ci` on the PR's head. A status `gates merge` posts from a laptop
  is self-reported and must not count. Require `gatedloop/tests` (the authored-test lock
  at the head, `gates marker publish tests`) the same way, in two steps: first add the
  publish step to your workflow, then require the status, or every open pull request
  waits on a status nothing posts. Require `gatedloop/live-check` the same way where
  CI also runs and publishes it. The sample workflow in
  [`docs/running-at-scale.md`](docs/running-at-scale.md) does the `ci` and `tests` half
  and records forge merges with `gates record-merged`.
- **Required review** — for `requireApproval: true`, require at least one approving review
  before merge, which is the forge-side counterpart of the loop's stop-before-the-merge.
- **Under `approval.acceptance: review`, that required review *is* the acceptance
  review.** The reviewer approves the behaviour the brief describes, not only the diff;
  `gates acceptance attest <change> --pr <n>` then records it into the ledger, so the
  forge path and the local path require the same human act and `gates stats --outcomes`
  can see the acceptance.

Branch protection is also what makes **plan approval** mean anything. `approved_sha` pins
an approval to exact plan content, so editing an artifact after approval invalidates it —
but a hash cannot tell a real approver from an invented one, and an
`approved_by` hand-written together with a recomputed `approved_sha` is self-consistent
(verified end to end; see `AUTOMATION.md` task 1d.7). What rules that out is that the
approval only counts when it is on the **default branch**: protect that branch and the
only way to get one there is through a reviewed pull request, which is where the forge —
the one party that knows who actually approved — has the final word.

State it plainly, since the two paths differ: **the local `git merge` path is covered by
the merge gate; the forge merge path is covered only by branch protection.** A
`pull-request`-mode project that skips branch protection keeps layers 1–3 (local paths)
but leaves the forge merge ungated — the `Stop`-hook audit still reports a taint loudly,
but nothing local can block a forge-side merge.

## Upgrading

Update the plugin with `/plugin marketplace update`. Claude Code installs a new
version only when its version number changes. A version can also add settings your
project should decide deliberately rather than run on defaults it never chose. The
plugin ships a catalogue of them, and three pieces handle them:

- **The session brief says when settings are waiting.** At every session start it
  runs `gates adoption status`. When items are undecided it adds one line naming the
  installed version, how many items there are, and `/gatedloop:upgrade`. Otherwise it
  adds nothing. It never asks, interactive or headless.
- **`/gatedloop:upgrade` walks them.** It asks one question per undecided item, with
  the recommended answer first and "Decide later" last. Where an item corresponds to
  an onboarding step, such as capturing test conventions, it runs that
  `/gatedloop:gates-init` step. Each answer is recorded as soon as it is given, so
  an interrupted walk resumes where it stopped.
- **`.gatedloop/adoption.json` holds the decisions.** Only `gates adoption record`
  writes it. Commit it, along with `.gates.yaml` when a setting changed the
  manifest, so the whole team shares the answers.

An item is no longer asked about once:
- the project has acted on it, for example the manifest already sets the key;
- it was answered `adopted` or `declined`;
- it was answered `later`, until the next plugin version.

Some items are **recurring**: an act a release can need again rather than a setting
chosen once. For those, only the project's state counts. An `adopted` answer does not
hide the item, and `declined` holds only for the plugin version it was recorded at,
the way `later` does. The walk says so when it asks about one.

`git-hook-refresh` and `approval-keys` are the recurring ones today. It applies only when
`.git/hooks/pre-commit` (or wherever the hook path points) holds a direct copy of a
gatedloop hook template that differs from the one this version ships. Adopting it runs
onboarding's hook-install step, `gates hook install`, which replaces the copy and keeps
the old body in `pre-commit.gatedloop-prev` beside it (see "Four layers" above). A
composed hook, or no hook at all, never brings it up. `approval-keys` (since 0.5.1)
applies while an active change's `.openspec.yaml` still carries approval keys in the
earlier spelling; adopting it means running `gates approval migrate` and committing the
result. It recurs because a change attested by an older gatedloop can reappear. `confirm-gate` asks a project
that binds a `live-check` whether to add the optional `confirm` gate, through
onboarding's confirm offer. `ci-at` (since 0.12.0) offers `loop.ci-at` to every project:
leaving it unset (`task`) is recommended, and `ready` moves the full `ci` to READY and
needs a global `unit`. `ci-scope` (since 0.12.0) offers `loop.ci-scope` to a project
where some surface declares a `ci` override (its `applies_when` is a `surface-key`
predicate on the dotted key `gates.ci`, read as a path into each surface). A project
that adopts `ready` should also refresh its git-layer hook copy (`git-hook-refresh`) so
its denials are gate-neutral.

An item that doesn't apply to the project is never asked about, for example the
schema-flow question in a project with no local schemas. The `gates` command
reference above describes `adoption status` and `adoption record`.

## Migrating from Specloop

The plugin was called Specloop until 0.7.0. `gates migrate-name` and `gates approval migrate` are deprecated and removed in 1.0.0, with nothing replacing them (`docs/stability.md`). Every name it owned changed with it. `gates`, `.gates.yaml` and the gate names didn't change: they are the contract, and they never carried the product name.

| Was | Now |
|---|---|
| `specloop@specloop`, `/specloop:*` | `gatedloop@gatedloop`, `/gatedloop:*` |
| `.specloop/` | `.gatedloop/` |
| `x-specloop-approved-*`, `x-specloop-epic` | `x-gatedloop-approved-*`, `x-gatedloop-epic` |
| `specloop/<gate>` statuses | `gatedloop/<gate>` |
| `specloop.test-quality` | `gatedloop.test-quality` |
| a schema's `specloop: { flow: … }` | `gatedloop: { flow: … }` |
| `# >>> specloop pre-commit …` hook markers | `# >>> gatedloop pre-commit …` |
| `pre-commit.specloop-prev` | `pre-commit.gatedloop-prev` |

**From 0.9.0 the earlier names are not read.** Through 0.8.x the shim read each earlier spelling where the new one was absent, printing a one-line warning, and `gates marker publish` posted both contexts. From 0.9.0 it reads only the new spellings, and writes only them:
- A project that still holds `.specloop/`, alone or beside `.gatedloop/`, is refused by every command except `gates doctor` and `gates migrate-name`, and the refusal names `gates migrate-name`. Running on would start an empty `.gatedloop/` beside it and split the ledger.
- `x-specloop-*` keys are not read, so an approval recorded under them reads as unapproved until the change is migrated.
- A git hook carrying the earlier markers isn't recognised as gatedloop's, so `gates hook install` would add a second block beside it. Migrate first.
- `gates marker publish` posts only `gatedloop/<gate>`. Branch protection still requiring `specloop/<gate>` never passes again.

**`gates migrate-name`** runs from the repository root and makes local edits only. It never commits and never pushes:
1. It moves `.specloop/` to `.gatedloop/` with `git mv`, or with a plain rename when git doesn't track the directory.
2. It renames the `x-specloop-*` keys in every active change's `.openspec.yaml`. Values and order are kept, and the approval sha covers no `.openspec.yaml`, so every approval still checks. Archived changes are left alone.
3. It renames the markers in a composed git hook. A direct copy of the template is refreshed by `gates hook install`, and the command says so.
4. It prints each edit it doesn't make, with the replacement:
   - branch protection requiring `specloop/ci` or `specloop/live-check`;
   - the Claude Code plugin install;
   - any `enabledPlugins`, `extraKnownMarketplaces` or permission rule in `.claude/settings.json` or `.claude/settings.local.json` that names the earlier plugin.

It exits 0 when nothing is left to migrate. Commit what it changed; the commit is planning- and ledger-grade. `gates doctor`'s `name` row warns while anything earlier remains. The adoption catalogue's recurring `rename` item offers the migration through `/gatedloop:upgrade` from 0.7.0.

**The Claude Code side.** An existing `specloop@specloop` install keeps resolving the `specloop` entry of the marketplace it was added from, even after that marketplace's own name changed. Through 0.8.x that entry was a forwarder, which showed a notice at session start and answered each former `/specloop:*` command with the same notice. From 0.9.0 the entry and the forwarder are gone. Run `/plugin marketplace add tessellate-space/gatedloop`, then `/plugin install gatedloop@gatedloop`, then `/plugin uninstall specloop@specloop` and `/plugin marketplace remove specloop`. `gatedloop@gatedloop` resolves only once the new marketplace is added. The earlier repository, `tessellate-space/specloop`, is a private archive with no redirect.

## Migrating from gatedloop's own authoring commands

| Was | Now |
|---|---|
| `/gatedloop:explore` | `openspec-explore` (`/opsx:explore` on 1.x) |
| `/gatedloop:propose` | the same name; OpenSpec now writes the plan and this command adds its pull request |
| `/gatedloop:archive` | the same name; OpenSpec now archives and this command commits the move |

## Migrating from `harness`

gatedloop's shim and manifest were renamed `harness` → `gates` (the name collided with both the *agentic harness* — Claude Code itself — and upstream OpenSpec's *intent harness*). Rename at your convenience:

| Was | Now |
|---|---|
| `bin/harness` (or `harness` on PATH) | `gates` |
| `.harness.yaml`, `harnessVersion` | `.gates.yaml`, `gatesVersion` |
| `/gatedloop:harness-init` | `/gatedloop:gates-init` |

Neither old name works anymore — `harness` is gone from `bin/`, and a `.harness.yaml`/`harnessVersion` manifest fails validation like any other malformed one. Rename before you next run `gates`.
