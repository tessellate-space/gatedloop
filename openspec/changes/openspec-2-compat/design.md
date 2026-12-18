# Design

## Context

See proposal.md, Why. What was observed, each with isolated installs (`HOME`, `XDG_*` and the npm prefix in a scratch directory, never the developer's):

| OpenSpec | `init --tools claude` writes | `/opsx:*` command files |
|---|---|---|
| 1.14.3, 1.16.0, 1.17.0 | `.claude/commands/opsx/{apply,archive,explore,propose,sync,update}.md` and `.claude/skills/openspec-{apply-change,archive-change,explore,propose,sync-specs,update-change}/SKILL.md`, both in the project | yes |
| 2.0.0 | `.agents/skills/openspec-*/` in the project, linked into `.claude/skills/` | no |
| 2.1.0, 2.1.1 | `~/.agents/skills/openspec-*/`, linked into `~/.claude/skills/`; nothing in the project but `openspec/` | no |
| 2.4.1 | as 2.1, plus the `openspec` router (with `references/`); `--scope project` puts them in `.agents/skills/` linked into `.claude/skills/` | no |

- `openspec update` (2.4.1) on a 1.x project prints `Removed: 6 command files (OpenSpec 2.0 installs skills only)`, deletes `.claude/commands/opsx/`, and moves the skills to `.agents/skills/` linked into `.claude/skills/`. `openspec init --tools claude` (2.4.1) on a 1.x project does the same, and keeps project scope.
- 2.1.0 installs through Vercel's `skills` installer; 2.1.1 (upstream #2283) installs the skills from the package itself.
- `openspec-verify-change` is not in 2.4.1's default (`core`) profile; `verify` is one of the "6 more workflows" added through `openspec config profile`. gatedloop's own `verify` skill is unaffected.
- The upstream archive skill moves the change with `mv "<changeRoot>" "<changesDir>/archive/<target-name>"`: 1.16.0's skill and command (line 183, 179) and 2.4.1's skill (line 203). It never calls `openspec archive`, so `hooks/gate-archive.sh` (which matches only `openspec archive`) has never guarded it. 2.3 also made the skill the recommended archive path ("The CLI can reject spec changes that the archive skill can reconcile").
- Every CLI surface the shim reads was compared between 1.16.0 and 2.4.1 in one scratch project each: `list --json`, `status --json`, `instructions --json` and `schemas --json` key sets are identical; `new change`, `validate` and `archive --yes` exit 0 and the archived `.openspec.yaml` keeps an `x-gatedloop-*` key. No task is needed for them.
- The 2.4.1 `openspec-latest` run fails only `test_session_brief.TestSessionBriefThreeStates.test_fully_onboarded_offers_the_loop_menu` (run 49443026196); `gates doctor` there warns `openspec-version` only.
- `tests/test_session_brief.py`'s `_openspec_init` runs `openspec init --tools claude` with the developer's `HOME`. With a 2.1+ CLI on `PATH` that writes `~/.agents/skills/` and `~/.claude/skills/` on every run.

## Goals / Non-Goals

**Goals:** every gatedloop surface that names an upstream step works on 1.14.3 through 2.4.1; merge-before-archive holds on the path upstream's skill takes; a red canary is seen; the suite never writes outside a temporary home.

**Non-goals:** adopting OpenSpec 2.x features (D6 lists them for `docs/candidates.md`); stores and `--store` (unchanged, still passed through by the upstream skills); migrating this repository's own project files to the 2.x layout (D7); any change to `openspec archive` as `gates merge` and `gates record-merged` call it.

## Decisions

### D1. The supported range is 1.14.3 to 2.4.1 (recommended), not 2.1.1 to 2.4.1

**Chosen: support both layouts.** `OPENSPEC_MIN` stays `1.14.3`, `OPENSPEC_MAX_TESTED` becomes `2.4.1`.

- The skill names are the same on every version in the range, so delegating by skill name (D2) costs one resolver, not two code paths. The 1.x support that remains is one fallback branch: a 1.x project whose skills were pruned still has its `/opsx:*` command.
- The maintainer and the implementation lanes run 1.16.0 today, deliberately, and adopters who installed gatedloop up to 0.15 are on 1.x. Raising the minimum would make 0.16 tell each of them to run `openspec update`, which deletes their `.claude/commands/opsx/` (tracked files, in their repository) as a condition of upgrading gatedloop.
- The CLI surface the shim reads did not change, so nothing in the shim needs the minimum raised.

**Alternative: raise `OPENSPEC_MIN` to 2.1.1**, the first 2.x that installs skills from the package with no network. It would drop the command fallback and the 1.x ci leg, and let the prompts say "the skill" with no aside. Rejected for 0.16 for the reasons above; it is the natural move once 1.x adopters have migrated, and is recorded in `docs/candidates.md` as "drop the 1.x layout" with the condition: when the maintainer's own checkout and lanes have moved to 2.x and one release has announced it (the Python floor's notice rule in `docs/stability.md`, applied to OpenSpec).

**The ci matrix** keeps `1.14.3` on every OS leg (the primary leg stays on the minimum and is the only one that publishes, as `public-contract` requires) and replaces the `include:` leg's `1.16.0` with `2.4.1`: the range's two ends. The record job stays on `1.14.3`. `docs/stability.md`'s range line and its ci paragraph name `2.4.1`. 2.0.0 and 2.1.0 lie inside the range but are not run by ci; the resolver (D2) handles their layouts the same way, and the doctor reports a broken install whatever the version.

**`tests/contract.json`** gains the two `internal` entries for `gates openspec` and `gates openspec steps`, written with `python3.15 tests/test_contract.py --write`. The range is not in the snapshot; `tests/test_stability_doc.py` already keeps the constants and the page in step.

### D2. The upstream step is named by skill, resolved by the shim, with the 1.x command as fallback

Claude Code loads skills from the project's `.claude/skills/` and from the personal skills directory (`$CLAUDE_CONFIG_DIR/skills` when `CLAUDE_CONFIG_DIR` is set, else `$HOME/.claude/skills`). It does not read `.agents/skills/`; 2.x makes those skills visible by linking them into a `.claude/skills/` directory. So the resolver checks what Claude Code can load, and treats `.agents/skills/` only as a diagnosis.

For each of the five steps, `(step, skill, command)`: `(explore, openspec-explore, explore)`, `(propose, openspec-propose, propose)`, `(apply, openspec-apply-change, apply)`, `(sync, openspec-sync-specs, sync)`, `(archive, openspec-archive-change, archive)`. In order, the first hit wins:

1. `<root>/.claude/skills/<skill>/SKILL.md` is a file (following links) → `state: ok`, `via: project-skill`, `invoke: /<skill>`.
2. `<personal>/skills/<skill>/SKILL.md` is a file → `ok`, `via: personal-skill`, `invoke: /<skill>`.
3. `<root>/.claude/commands/opsx/<command>.md` is a file → `ok`, `via: command`, `invoke: /opsx:<command>`.
4. `<root>/.agents/skills/<skill>/SKILL.md` or `$HOME/.agents/skills/<skill>/SKILL.md` is a file → `state: unlinked`, `via: null`, `invoke: null`, `path` naming it.
5. Otherwise `state: missing`.

`<root>` is the repository root (`_repo_root()`). With `HOME` unset or empty, the personal directory falls back to nothing (unless `CLAUDE_CONFIG_DIR` is set and non-empty) and the home `.agents/skills/` candidate is skipped: the resolver never raises, so the doctor and the brief keep working in a bare environment (amendment, PR #414 review). A skill wins over a command when both exist (every 1.x project), so the prompts and the brief speak one name on every version.

`gates openspec steps` prints one line per step (`<step>: <state> — <invoke or remedy> (<path>)`) and then the init line; `--json` prints `{"cli": <version or null>, "init": <init line>, "legacy_commands": <bool>, "steps": {<step>: {"state", "via", "skill", "invoke", "path"}}}`. `legacy_commands` is true when `<root>/.claude/commands/opsx/` is a directory. `init` is `openspec init --tools claude --scope project` when the installed CLI is 2.1.0 or later and `openspec init --tools claude` otherwise (1.x has no `--scope`, 2.0.0 has none and is project-local by default, and an unknown version gets the line every version accepts). It exits 0 when all five are `ok`, 1 otherwise, runs without a manifest (like `doctor`, since `gates-init` calls it before one exists), and writes nothing. It is `internal` in the contract: the brief, the doctor and `gates-init` are its callers, and adopters read the doctor.

**The prompts** name the skill and say where its spelling comes from, e.g. "Run OpenSpec's propose step: the `openspec-propose` skill, or, where `gates openspec steps` names `/opsx:propose` for it (a 1.x project without the skill), that command." They read back the change name and archive path from the upstream step's own summary, as today. Each still holds no copy of the upstream prompt.

**Alternatives.** By command name only: dead on 2.x. By skill only, with no command fallback: breaks a 1.x adopter who pruned skills and kept commands, for no saving. Resolution in prose inside each prompt: three prompts and a bash hook would each re-implement it and drift; the architecture puts selection in code (`bin/gates`) precisely so an agent reading files cannot get it wrong.

### D3. The brief, the doctor and onboarding read the resolver

- **Session brief.** `hooks/session-brief.sh` replaces `opsx()` with one call, `"${GATES}" openspec steps --json` (stderr discarded, failure tolerated: no output means no step resolves), and a helper that prints a step's `invoke` when its state is `ok`. The authoring line becomes "think through an idea, or author a change: `<explore>`, then `<propose>`" with whichever of the two resolve (one alone is offered alone); sync and `/gatedloop:archive` are offered when their steps resolve, as today. The "two projects" sentence reads "OpenSpec (its `openspec-*` skills; `/opsx:*` on a 1.x project) authors the artifacts, gatedloop (`/gatedloop:`) runs the loop over them." The shim's launcher check already runs in the brief, so a missing interpreter costs the menu entries, not the brief.
- **Doctor.** A new `openspec-skills` row, after `openspec-version`, from the resolver's result: `ok` naming how they resolve (`all five authoring steps resolve (project skills)`, the `via` values joined when mixed); `warn` naming each step not `ok`, with the remedy for its state (`missing`: run `<init line>`; `unlinked`: the skill is in `<path>` but not linked for Claude Code, run `<init line>` or `openspec update`). When `legacy_commands` is true and the CLI is 2.0.0 or later, the row (whatever its level) adds: "`.claude/commands/opsx/` is from OpenSpec 1.x; `openspec init` or `openspec update` on this CLI deletes it, and gatedloop no longer needs it." The `openspec-version` warning's "A pre-1.0 CLI can drift" sentence is replaced: "Versions outside the range are untested; this is a heads-up, not a failure. The `openspec-skills` row checks that the authoring steps resolve." The row stays advisory: the doctor never fails.
- **gates-init step 2.** The local-edit guard also looks at `.claude/skills/openspec-*` and `.agents/skills/openspec-*` in `git log`. Before running init, it runs `gates openspec steps --json`; when `legacy_commands` is true and `openspec --version` is 2.0.0 or later, it tells the adopter that the run deletes `.claude/commands/opsx/` and that the skills replace them, and proceeds (asking only under the existing local-edit rule). It runs the `init` line the resolver printed. The completion condition is `gates openspec steps` exiting 0; on exit 1 it names each step and its remedy from the output and writes no `.gates.yaml`, as today.

**Why `--scope project` on 2.1+.** gatedloop runs agents in worktrees, in CI and on teammates' machines. Project-scoped skills are committed with the repository, so every one of them resolves the same version of the upstream step; a global install depends on each machine and changes under every lane when anyone updates it. An adopter who wants the global install runs `openspec init --tools claude` themselves; the resolver accepts either.

### D4. An archive by directory move is matched by the archive hook

`hooks/_gate_match.py` gains `_match_archive_move(tokens)`: the simple command's program is `mv`, or `git` with the subcommand `mv` (global flags skipped as for other git kinds); flags are dropped (`-f`, `-n`, `-v`, `-i`, `-k`); there are exactly two remaining positionals; the source, with trailing `/` removed, has the parent directory name `changes` and a base name other than `archive`; the destination, with trailing `/` removed, has `archive` as its parent directory name and `changes` as that one's parent (`.../changes/archive/<target>`). It returns `(change, source)`, `change` being the source's base name; otherwise `None`. The `openspec-archive` kind matches a simple command that is either form; the first matching simple command wins. `_fallback_match` (unparsable input) keeps its `openspec archive` substring only: an unparsable `mv` is not guessed at.

**Amendment (PR #414 review): deny-biased spellings.** The two-positional shape misses the likeliest agent spellings of upstream's "prepend the date": an unquoted `$(date +%F)` or backtick substitution splits the destination into extra tokens; a destination of `changes/archive/` or `changes/archive` has `changes` as its parent; `cd openspec/changes && mv foo archive/<date>-foo` names neither path in full; `mv -t <dst> <src>` reverses the order. So the match is widened: drop flags, take `-t`/`--target-directory`'s value as the destination; the source is the first remaining positional, resolved (with `posixpath.normpath`) against the lexical chain of `cd`s earlier in the command (`_cd_prefix`); it matches when the resolved source's parent name is `changes` and its name is not `archive`, and the `-t` value or any token after the source contains `changes/archive`, equals `archive` or starts with `archive/`. Un-archiving and renames inside the archive still never match (their source's parent is `archive`). A false match only asks that the change be merged first.

`bin/gates`'s `_find_kind_command_index` anchors the `openspec-archive` kind on either form too, so `gates hook git-cwd openspec-archive` resolves a `cd` before an `mv` as it does before `openspec archive`. When the matched move's source is absolute, `_resolve_command_cwd` returns the source's parent directory (`.../changes`) after the `-C`/`GIT_*` rung and ahead of the `cd` chain, since an absolute source names the repository whatever directory the command runs from; a relative source keeps the existing rungs. The check then runs in the repository holding the change, not the session's. `gate-archive.sh` itself is unchanged: it already reads `change` and runs `gates discipline check-archive "$change"` in the resolved directory.

`check-archive` is the same check: the change must be on the merge target or its local counterpart. Its remedy text ("then re-run `openspec archive <change>`") is kept: that command is a valid way to archive after the merge on every supported version, and `tests/test_denial_message_remedies.py` pins it.

**Alternatives.** A lifecycle action (2.3) that has the archive skill call `gates discipline check-archive` first: advisory (an agent instruction), 2.3+ only, and it needs the adopter's `config.yaml`; it is a candidate (D6), not the guard. Matching any write under `openspec/changes/archive/`: too broad, and a `Write` tool is not how archives happen.

### D5. The canary opens one issue and closes it

`.github/workflows/openspec-latest.yml` gets `permissions: { contents: read, issues: write }`, `env: GH_TOKEN: ${{ github.token }}` on the job, and two last steps:

- `if: failure()`: `gh label create openspec-canary --color B60205 --description "the weekly openspec-latest run is red" --force`, then look up the open issue labelled `openspec-canary` (`gh issue list --label openspec-canary --state open --json number --jq '.[0].number'`); with one, `gh issue comment <n>` with the run URL and the installed OpenSpec version; with none, `gh issue create --title "openspec-latest is failing" --label openspec-canary` with the same body.
- `if: success()`: the same lookup; with one, `gh issue close <n> --comment` naming the passing run's URL.

The OpenSpec version comes from a step with `id: version` that writes `openspec --version` to `$GITHUB_OUTPUT`. The run URL is `${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}`. The workflow stays unrequired and publishes no status.

### D6. Upstream 2.x features: none adopted in 0.16; three candidates

Through the rejection test:

| Feature | Verdict | 0.16? |
|---|---|---|
| Delegate plan amendments to `openspec-update-change` | Amending is authoring, upstream's job; delegating would *remove* prose, not add a guarantee. Ours only as "no forked authoring". | No: amendments by hand work on every version; candidate. |
| A 2.3 lifecycle action that runs `gates approval check` / `gates discipline check-archive` before upstream's archive, and commits after | Would make a stated guarantee hold on the `/openspec` router's path (verify then archive, no commit) | No: advisory where D4's hook enforces, 2.3+ only, and it writes the adopter's `config.yaml` (an onboarding question); candidate. |
| `/gatedloop:start` and the `/openspec` router | They answer different questions (the loop's menu; OpenSpec's "where does it stand") and coexist | No change: the brief does not offer the router, because its archive path skips the archive commit `/gatedloop:archive` adds; archive stays routed through `/gatedloop:archive`. |

`docs/candidates.md` gains three entries: "Amend a plan through `openspec-update-change`", "Lifecycle actions for the archive guarantees (2.3+)", and "Drop the 1.x layout" (D1's alternative), each with why it is wanted and why it waits.

### D7. This repository keeps its 1.x project files in this change

This checkout holds 1.x's `.claude/commands/opsx/*.md` and `.claude/skills/openspec-*` (tracked), and the machine's global CLI is 1.16.0 while lanes run. Running `openspec update` with 2.4.1 here would delete the command files and move the skills to `.agents/skills/` under every running lane. Not needed: the resolver finds all five steps as `project-skill` here on either CLI, so dogfooding is unaffected. Migrating is a later chore, once the maintainer moves the global CLI; it is the "drop the 1.x layout" candidate's first step.

### D8. Tests run OpenSpec under a temporary home, and lay out 2.x by hand

- `tests/_openspec_home.py` provides `openspec_env(tmp: Path) -> dict`: a copy of `os.environ` with `HOME=<tmp>/home`, `XDG_CONFIG_HOME=<tmp>/home/.config`, `XDG_DATA_HOME=<tmp>/home/.local/share`, `CLAUDE_CONFIG_DIR` removed and `OPEN_SPEC_INTERACTIVE=0`, creating `<tmp>/home`. Every test that starts a real `openspec init` or `openspec update` passes it, and runs the hook it checks with the same env, so a 2.x global install lands in, and is read from, the temporary home.
- `tests/test_openspec_home_isolation.py` reads every `tests/*.py` and fails naming each file that contains `"openspec", "init"` or `"openspec", "update"` (as list items, the way the suite spells argv) and does not contain `openspec_env(`.
- Resolver and brief layout tests build each layout by hand in a temporary repository and home (`.claude/commands/opsx/*.md`; `.claude/skills/openspec-*/SKILL.md`; `.agents/skills/` with `.claude/skills/` symlinks; `<home>/.agents/skills/` with `<home>/.claude/skills/` symlinks; `.agents/skills/` alone; `CLAUDE_CONFIG_DIR/skills`), so they test the same thing whatever OpenSpec is installed, or none. The brief tests that need `openspec list --json` to report a root put a fake `openspec` first on `PATH` that prints `{"changes": [], "root": {"path": "<repo>", "source": "nearest"}}` for `list --json` and `2.4.1` for `--version`, as `tests/test_openspec_noninteractive.py` fakes it.
- The end-to-end brief tests keep using the real `openspec` on `PATH`, under `openspec_env`. CI's 1.14.3 and 2.4.1 legs run them against both layouts. Locally, the maintainer runs the 2.x leg with an isolated install first on `PATH` (`PATH=<scratch>/node_modules/.bin:$PATH python3.15 scripts/test-parallel`), which CLAUDE.md's Commands section states; the global CLI is never changed.

### D9. The docs say "OpenSpec's skills", with `/opsx:*` as the 1.x spelling

Shipped prompts and docs name the upstream step by skill (`openspec-propose`) and, where a reader on 1.x needs it, the command (`/opsx:propose`) once beside it. Historical text (CHANGELOG, `adoption/catalog.json`'s past `what` entries, archived changes) is not edited. `command-surface`'s "Cross-references point at the maintaining project" now names the skill; its Purpose line, which cannot be changed by a delta, still says `/opsx:*` until the archive's sync, and the archive step updates it by hand like any purpose line.

## Risks / Trade-offs

- [The `mv` match misses a variant, e.g. `cp -r` then `rm -r`, or a Python `shutil.move`] → The upstream skill's documented form is `mv`; D4 matches it and `git mv`. Other forms stay unguarded, as they were before; AUTOMATION.md's coverage table says so.
- [The `mv` match fires on a move that is not an archive] → It requires the `changes/<name>` → `changes/archive/<target>` shape exactly; a denial then only asks that the change be merged first, which is the rule anyway.
- [A personal skills directory differs from the one the session uses] → The resolver reads `CLAUDE_CONFIG_DIR` the same way Claude Code does; `SETUP.md`'s `CLAUDE_CONFIG_DIR` note already covers a profile mismatch.
- [Project-scope init on 2.1+ surprises an adopter who wanted global] → gates-init says which line it runs and why; the resolver accepts a global install.
- [The 2.4.1 leg lengthens pull-request ci] → It replaces the 1.16.0 leg; the leg count is unchanged.
- [Collisions] → #382 and #377 edit SETUP.md, README.md and CLAUDE.md; `sync-attempt-charging`'s amendment touches docs and hooks; the `review-verdict-handback` and `reviewer-lane-cwd` lanes touch hooks and agents. This plan's hook edits are confined to `hooks/session-brief.sh` and `hooks/_gate_match.py`; doc edits are line-local and rebase textually. Whichever lands second rebases.

## Migration Plan

Adopters on 1.x: nothing to do; the resolver finds their skills (or commands). Adopters on 2.x: upgrade gatedloop; `gates doctor` reports whether the steps resolve. The CHANGELOG's 0.16 entry says that 2.x is supported, and that `openspec update` on a 1.x project deletes `.claude/commands/opsx/`, which gatedloop no longer needs. Rollback is a gatedloop downgrade; no state is written.
