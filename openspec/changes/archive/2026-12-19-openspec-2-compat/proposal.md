# Proposal

## Why

OpenSpec 2.0.0 removed the `/opsx:*` commands. From 2.x, `openspec init --tools claude` installs only skills: `openspec-propose`, `openspec-archive-change`, `openspec-explore`, `openspec-sync-specs`, `openspec-apply-change`, `openspec-update-change` and, from 2.2, an `openspec` router. From 2.1 they go to `~/.agents/skills/` by default, linked into `~/.claude/skills/`; under `--scope project`, or on a project that already holds 1.x files, they go to the project's `.agents/skills/`, linked into `.claude/skills/`. gatedloop still finds the authoring half by the 1.x command files. On a 2.x project the session brief drops every authoring entry and `/gatedloop:archive` without saying why, `/gatedloop:propose`, `/gatedloop:archive` and `/gatedloop:planner` delegate to commands that no longer exist, and `/gatedloop:gates-init` refuses to write a `.gates.yaml`. The weekly `openspec-latest` run has failed on this since 2026-11-16, five runs, and nobody saw it. 0.16 is the release that has to work on the OpenSpec adopters now install.

The skill names are the same on every OpenSpec this change supports (1.14.3 and 1.16.0 install the same skill names into `.claude/skills/` beside the commands), so naming the upstream step by its skill works across both layouts. That is why this change keeps the 1.x minimum rather than raising it (design D1).

This passes the rejection test as "makes a stated guarantee enforceable" and "gets a team running faster": onboarding's prerequisite check, the brief's "never offer a step that does not resolve", and merge-before-archive are guarantees gatedloop already states, and they stop holding on 2.x. It authors no artifact and names no stack command. The delegation stays a delegation (`no-forked-upstream-assets`).

Plan tier: full

## What Changes

- **The supported range widens to 1.14.3–2.4.1.** `OPENSPEC_MAX_TESTED` becomes `2.4.1`, `OPENSPEC_MIN` stays `1.14.3`. The pull-request ci gains a 2.4.1 leg in place of the 1.16.0 one. `docs/stability.md`, README and SETUP state the new range.
- **One resolver names each upstream step.** A new internal `gates openspec steps [--json]` resolves the five steps gatedloop's prompts name (explore, propose, apply, sync, archive) by skill name in the project's `.claude/skills/`, then the personal skills directory (`$CLAUDE_CONFIG_DIR/skills` or `~/.claude/skills`), then by the 1.x command file. It tells a skill installed under `.agents/skills/` but not linked for Claude Code apart from a missing one, and prints the `openspec init` line for the installed CLI. It exits 1 when any of the five does not resolve. The session brief, `gates doctor` and `/gatedloop:gates-init` read it. It never writes.
- **The prompts delegate by skill name.** `/gatedloop:propose`, `/gatedloop:archive` and `/gatedloop:planner` name OpenSpec's `openspec-propose` and `openspec-archive-change` skills, with the 1.x `/opsx:*` command as the fallback the resolver names. They still hold no copy of either.
- **The session brief offers what resolves.** Its menu names each authoring step as the resolver prints it (`/openspec-propose`, or `/opsx:propose` on a 1.x project without skills) and keeps omitting a step that does not resolve. `/gatedloop:archive` is offered when the archive step resolves.
- **`gates doctor` checks the authoring steps.** A new `openspec-skills` row warns naming each step that is missing or not linked, with the remedy. The version row loses its stale "pre-1.0 CLI can drift" wording. On a 2.x CLI with 1.x command files still in the project, the row says that `openspec init` or `openspec update` deletes them, and that gatedloop's prompts no longer need them.
- **Onboarding works on 2.x.** `/gatedloop:gates-init` step 2 runs the `openspec init` line the resolver prints (`--scope project` on 2.1 and later, so the skills travel with the repository), says beforehand when that run will delete 1.x command files, and completes when `gates openspec steps` exits 0 rather than when five command files exist.
- **Archiving by moving the directory is guarded.** The upstream archive skill moves the change with a plain `mv`, on 1.x and 2.x alike, so `hooks/gate-archive.sh` never fires and merge-before-archive is not enforced on that path. The `openspec-archive` hook kind now also matches an `mv` or `git mv` of `openspec/changes/<name>` into `openspec/changes/archive/`, and runs the same `gates discipline check-archive`.
- **The canary is loud.** A failing `openspec-latest` run opens one GitHub issue labelled `openspec-canary`, or comments on the open one; the next passing run closes it.
- **No test touches the developer's home.** Every test that runs `openspec init` runs it under a temporary `HOME`, `XDG_CONFIG_HOME` and `XDG_DATA_HOME`, and a test fails if one does not. Layout tests build the 1.x and 2.x trees by hand, so they run the same on any installed OpenSpec.
- **The docs follow.** README, SETUP, AUTOMATION, CLAUDE.md, `docs/conventions.md`, `docs/status.md`, `docs/topology.md`, the rules-doc template, the feedback skill and the issue and PR templates name the upstream step by skill, with `/opsx:*` as the 1.x spelling.
- **Unchanged:** every OpenSpec CLI surface the shim reads (`list`, `status`, `instructions`, `validate`, `new change`, `archive --yes` keeping the `x-` keys, `schemas`, `config.yaml`, the archive layout) behaves the same on 2.4.1 as on 1.16.0; this was checked and needs no task. This repository keeps its 1.x project files (`.claude/commands/opsx/`, `.claude/skills/openspec-*`) and does not run `openspec update` in this change (design D7).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `command-surface`: authoring is delegated to OpenSpec's skills, named by skill with the 1.x command as a fallback; onboarding checks the steps resolve by skill or command; the brief offers each step as it resolves.
- `onboarding`: the doctor checks the authoring steps and drops the pre-1.0 wording; the bootstrapper runs the `openspec init` line for the installed CLI and warns before it deletes 1.x command files.
- `loop-enforcement`: an archive by directory move is guarded like `openspec archive`.
- `public-contract`: the scheduled run against OpenSpec's latest reports a failure in one issue and closes it on success; tests that run OpenSpec never write outside a temporary home.

## Impact

- `bin/gates`: the range constants, `doctor_checks` and `cmd_doctor` (the `openspec-skills` row, the version row's wording), a new `openspec steps` subcommand and its resolver, the `openspec-archive` kind in `_find_kind_command_index` and `_resolve_command_cwd`.
- `hooks/_gate_match.py`, `hooks/gate-archive.sh`, `hooks/session-brief.sh`.
- `commands/propose.md`, `commands/archive.md`, `commands/planner.md`, `commands/gates-init.md`, `skills/feedback/SKILL.md`, `templates/rules-doc.template.md`.
- `.github/workflows/gatedloop.yml`, `.github/workflows/openspec-latest.yml`, `.github/ISSUE_TEMPLATE/*.yml`, `.github/pull_request_template.md`.
- `tests/`: new `_openspec_home.py`, `test_openspec_steps.py`, `test_archive_move_hook.py`, `test_openspec_canary.py`, `test_openspec_home_isolation.py`; changes to `test_session_brief.py`, `test_doctor.py`, `test_gate_match.py`; `tests/contract.json` gains the internal `openspec` and `openspec steps` entries.
- Docs: README.md, SETUP.md, AUTOMATION.md, CLAUDE.md, docs/stability.md, docs/conventions.md, docs/status.md, docs/topology.md, docs/candidates.md.
- Collisions: open plan PRs #382 (`bundle-pyyaml`) and #377 (`python-floor-313`) edit SETUP.md, README.md and CLAUDE.md; a pending amendment of `sync-attempt-charging` touches docs and hooks; the `review-verdict-handback` and `reviewer-lane-cwd` lanes touch hooks and agents. None edits the lines this plan names except the shared docs, which merge textually.
