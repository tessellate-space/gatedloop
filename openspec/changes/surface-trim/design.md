# Design

## Context

`tests/contract.json` records every `gates` subcommand as `public` or `internal`, and
ci fails when it drifts from the code (`stability-contract` D3, D4). A subcommand is
`internal` only when `CONTRACT_INTERNAL` in `tests/test_contract.py` lists it, or a
parent of it, with a reason; `docs/stability.md` defines `internal` as "one the bundled
hooks or skills call". `scripts/release status` diffs the snapshot at the latest tag
against `HEAD` and reports each public entry that is no longer public as breaking; `cut`
drafts a `### Breaking` line for each, and `publish` refuses until each has a migration
step.

What the inventory for #325 found, on `main` at 0.14.0 (grep over `commands/`,
`skills/`, `agents/`, `hooks/`, `templates/`, `.github/workflows/`, and the docs that
show adopters a workflow):

| Subcommand | In the snapshot today | Called by |
|---|---|---|
| `migrate-name` | public | nothing shipped; named by the doctor `name` row, the `rename` adoption item and the earlier-state-directory refusal |
| `approval migrate` | public | nothing shipped; named by the doctor `approval-keys` row and the `approval-keys` adoption item |
| `gate-marker clear` | internal (through `gate-marker`) | nothing (the hooks call `gate-marker check` only) |
| `marker check-remote` | public | nothing (the CI workflows call `marker publish` only) |
| `usage show` | public | nothing (the hooks call `usage record` only) |
| `approval sha` | public | the plan-check job in `docs/running-at-scale.md` §8; SETUP presents it as how an approval is computed; the `plan-preflight` spec uses its output as an observable |
| `approval policy` | public | nothing |
| `audit` | internal | `hooks/continue-loop.sh` and `hooks/gate-merge.sh` |

## Goals / Non-Goals

**Goals:**
- Deprecate `migrate-name` and `approval migrate` in 0.15.0 under the existing policy.
- Take out of the public contract each of the six that nothing calls, without changing
  what any of them does.
- Write down, for the 1.0.0 change, exactly what goes with the two deprecated commands.

**Non-Goals:**
- Removing anything. The 1.0.0 removal is its own change (D6).
- `gates epics`, `gates stats` and pull-request mode, which stay as they are.
- The doctor rows and adoption items that point at the two deprecated commands. They
  stay in 0.15.x, because the commands are still the way out until 1.0.0, and they go
  with the removal (D6).
- `gates acceptance policy`, the sibling of `approval policy`. #325 does not name it,
  so it stays public.

## Decisions

### D1. A third visibility, `unstable`, beside `internal`

`tests/test_contract.py` gains `CONTRACT_UNSTABLE`, a map of subcommand path to reason,
shaped like `CONTRACT_INTERNAL`. An entry it classifies is recorded with
`"visibility": "unstable"` and its `reason`. A subcommand's class comes from the
**longest** listed prefix across both maps, so a child can be classified apart from its
parent (`gate-marker clear` is `unstable` under an `internal` `gate-marker`). A path
listed in both maps is an error the generator raises, never a silent pick.

*Why not reuse `internal`?* `docs/stability.md` defines `internal` as what the bundled
hooks or skills call: its shape is free to change because the hooks that call it ship
with it. `check-remote`, `usage show` and `approval policy` have no bundled caller, so
calling them `internal` would make that definition false. `unstable` says something
different: the subcommand works, an adopter may run it, and no release promises its
flags, output or exit codes.

*Why not remove them?* The maintainer's decision: they cost little to keep, and a
person debugging a forge status or a token spend still reaches for them.

`scripts/release` needs no change. `contract_entries` already skips every entry that is
not `public`, so at the 0.15.0 cut each move reads as a public entry gone (one line per
subcommand; its flags fold into it). The maintainer writes "still works; no longer
covered by the contract (docs/stability.md); nothing to migrate" as the migration step.
The drafted line says "removed", which is wrong for a move, but the maintainer edits
every one of those lines anyway, so teaching the script the difference is not worth it
for three entries.

### D2. Which of the six move

- **Move to `unstable`:** `marker check-remote`, `usage show`, `approval policy`, and
  `gate-marker clear` (from `internal`, since no hook calls it; this is not a
  contract change, both sides being outside the contract).
- **Stays `internal`:** `audit`. Two bundled hooks call it, which is the `internal`
  definition exactly. Its recorded reason today names only the Stop hook; it is
  corrected to name `hooks/continue-loop.sh` and `hooks/gate-merge.sh`.
- **Stays `public`:** `approval sha`. The plan-check job in `docs/running-at-scale.md`,
  the one CI workflow the docs give adopters for planning PRs, calls
  `gates approval sha "$c"`. The brief for this change says a caller keeps a command
  public. Rewriting that job to avoid the call would only move the dependency.

### D3. One table of deprecations in the shim, read by the warning and the snapshot

`bin/gates` gains `DEPRECATED_SUBCOMMANDS`, mapping a subcommand path to the release
that removes it: `{"migrate-name": "1.0.0", "approval migrate": "1.0.0"}`. One helper
prints, as the first thing the command writes, one line on stderr:

```
gatedloop: warning: `gates <path>` is deprecated and is removed in <release>; nothing replaces it (its migration window has closed).
```

It runs once, in `main()`, right after `parse_args()`: when the parsed subcommand
path (`migrate-name`, or `approval` with `approval_cmd` `migrate`) is a key of the
table. That is before the earlier-state-directory refusal (which does not exempt `approval`),
before `load_manifest()` and before any dispatch. So the warning is the first line the
command prints in every case, including a refusal: a project still holding
the earlier state directory, a missing or invalid `.gates.yaml`, or `approval migrate`'s own
`no active change`. Calling it at each command's own entry point instead would let
those earlier refusals print first, contradicting the spec. The command's stdout, exit
code and effects are unchanged, and no other subcommand prints it.

`tests/test_contract.py` records `"deprecated": "<release>"` on an entry the table
lists. (Task 1.2 declares `tests/test_contract.py` as a rewrite, so the test author's
full-file rewrite carries this and D1's generator change; the implementer only
regenerates `tests/contract.json`, the precedent `review-provenance` 1.1 set.) The snapshot then shows the deprecation in review, and the 1.0.0 change has a
checked list of what it removes. A deprecated entry stays `public`: deprecation changes
the promise's end date, not what the command does today.

The new test module never spells the plugin's earlier name: it reads the directory's
name from the shim's `EARLIER_STATE_DIR_NAME`. `tests/test_name_allow_list.py` fails on
any occurrence outside its allow-list, and growing that list for one test file would
widen a lint the 1.0.0 change means to shrink to nothing. This plan's own artifacts
avoid the spelling for the same reason.

*Why stderr, and why every use?* `docs/stability.md` says "deprecated with a warning on
use". stdout is what a script parses, and both commands' stdout is pinned by tests and
read by people following the doctor's advice. A once-per-project warning would need
state for a command that runs once per project anyway.

*Why no `--help` change?* The help text is pinned by `tests/parser-structure.json`, and
a deprecation that shows only in `--help` is one nobody sees. The warning is the
notice.

### D4. Docs: label, don't delete

Each mention of `check-remote` or `usage show` keeps its description and carries the
word "unstable" and a pointer to `docs/stability.md` on its own line: SETUP's two
command listings, README's `/gatedloop:merge` row, AUTOMATION's pull-request row and
`docs/running-at-scale.md`'s primitives table. SETUP's `Markers as commit statuses`
section is labelled once instead: its heading drops `/ check-remote`, and the sentence
introducing `check-remote` says it is unstable. That table offers `check-remote` as a primitive to build on, so its
row names `marker publish` as the primitive and `check-remote` as an unstable
convenience. `approval policy` appears in no doc, so nothing changes for it.

Each passage on the two migration commands says it is deprecated and removed in 1.0.0:
SETUP's approval-key list (its **Migrating.** bullet) and table row, and the
earlier-name migration sections of SETUP and README (their `## Migrating from …` headings). `adoption/catalog.json` is not edited: its texts
are pinned by tests, and a person following an item still runs a working command and
sees the warning.

`docs/stability.md`:
- "What it does not cover" gains an `unstable` bullet naming the four `unstable`
  subcommands, each with the reason `CONTRACT_UNSTABLE` records, saying they change
  without a deprecation and that `CONTRACT_UNSTABLE` is the list of record.
- A new "Deprecated" subsection lists each deprecated subcommand and the release that
  removes it.

RELEASING.md's `## Breaking changes`, after its three-step list for retiring a covered surface, gains a second route: taking a surface out
of the contract without removing it. List it in `CONTRACT_UNSTABLE` with its reason,
regenerate the snapshot, and at the cut write "nothing to migrate" as the migration
step.

`scripts/release docs` checks only top-level subcommands, and none is added or
removed, so `DOCS_EXEMPT` needs no entry. The docs task verifies the check is clean.

### D5. What still reads the legacy forms (the check behind D6)

**The earlier approval keys** (`approved_by`, `approved_at`, `approved_sha`). Every
approval reader goes through `_approval_meta`, which falls back to them field by field:
- `_approval_check` / `_approval_check_at`, behind `check-implement`, `gates approval
  check` and `gates handoff`;
- `cmd_handoff`'s payload;
- `_read_approved_by`, which stamps `approved_by` on roughly twenty ledger-row writers;
- `_recorded_approval`, behind `gates record-merged` for a plan PR.

`_write_approval_keys` also deletes both earlier spellings before writing, so a
re-attest migrates a file as a side effect.

They are safe to stop reading in 1.0.0, for three reasons:
1. `openspec validate --strict` has failed on those top-level keys since OpenSpec
   1.14, and 1.14.3 is the supported minimum. So an active change carrying them
   already fails strict validation in every supported environment.
2. The writers have written only `x-gatedloop-approved-*` since 0.5.1, and a
   re-attest rewrites the file.
3. Nothing reads an archived change's approval.

After the removal, a change still carrying them reads as unapproved. `check-implement`
then refuses loudly, naming the missing approval, and re-attesting is the remedy; it
never passes silently.

**Not legacy:** the ledger row field `approved_by` (in `LEDGER_ROW_FIELDS`, and in the
contract) has the same name and is a different thing. It stays.

**The earlier name.** Earlier-name metadata keys have not been read since 0.9.0; only
`migrate-name`, the doctor's `name` row and the `rename` adoption item scan for them.
`_earlier_meta_key` is also used by `_write_approval_keys` and `_migrate_approval_text`,
to drop the earlier-name approval keys. The earlier-state-directory refusal runs on every command but
`doctor` and `migrate-name`.

### D6. The 1.0.0 follow-up (not in this change)

A separate change, planned for 1.0.0, removes the following under `### Breaking`, with
the migration step "run `gates migrate-name` / `gates approval migrate` with 0.15.x
before upgrading".

**With `migrate-name`:**
- `cmd_migrate_name` and its parser entry, `_migrate_name_text`, `_settings_edits`,
  `_move_state_dir` and `_SETTINGS_FILES`.
- The earlier-state-directory refusal: `_earlier_state_refusal`, `_state_dirs_conflict`,
  `main()`'s guard and its `("doctor", "migrate-name")` exemption.
- The earlier-name constants: `EARLIER_NAME`, `EARLIER_STATE_DIR_NAME`,
  `EARLIER_STATUS_CONTEXT_PREFIX`, `EARLIER_HOOK_BEGIN`/`_END`/`_TEMPLATE_MARK` and
  `EARLIER_EXPIRY`.
- The earlier-name metadata-key handling: `_earlier_meta_key` (and its two uses in the approval
  writers), `_earlier_name_remnants`, `_doctor_name_row` and doctor check 9, the
  `earlier_names` fact, the `earlier-name` detector kind and the `rename` catalogue
  item.
- The docs: the earlier-name migration sections of README and SETUP (their `## Migrating from …` headings), and the
  `docs/status.md` line.
- The tests: `test_migrate_name.py`, `test_earlier_name_refused.py`, the earlier-name
  half of `test_name_doctor_catalogue.py`, and the allow-list in
  `test_name_allow_list.py`, whose region shrinks to nothing.

**With `approval migrate`:**
- `cmd_approval_migrate` and its parser entry, `_migrate_approval_text` and
  `_changes_with_old_approval_keys`.
- Doctor check 7 and the `old_approval_changes` fact, the `old-approval-keys` detector
  kind and the `approval-keys` catalogue item.
- `_approval_meta`'s fallback to the earlier keys: `APPROVAL_KEYS` keeps only the new
  spelling.
- `_write_approval_keys`' deletion of the earlier spellings.
- SETUP's migration paragraph and table row.
- `test_approval_migrate.py`, and the earlier-spelling cases of
  `test_approval_meta.py` and `test_adoption_approval_keys.py`.

That change also removes the two entries from `DEPRECATED_SUBCOMMANDS`. When the
table is empty, the warning helper stays for the next deprecation.

**A decision for the 1.0.0 change, not this one.** Without the refusal, a 1.0 shim run
in a project that still holds the earlier state directory starts an empty `.gatedloop/` beside it,
which splits the ledger. That change chooses between two options:
- drop the refusal, as #325 says;
- keep a one-line refusal with no migrator, naming 0.15.x as the way out.

## Risks / Trade-offs

- [A script parses stderr from one of the deprecated commands] → It gains one line,
  first. Both commands are run by hand, once per project. The doctor and the upgrade
  walk only print their names.
- [`unstable` is read as "about to go"] → `docs/stability.md` says what it means: it
  works and changes without notice. Deprecation is a separate, recorded state (D3).
- [The 0.15.0 cut drafts "removed" for a move] → D1: the maintainer writes the
  migration step for every breaking line, and that text says "still works".
- [A later change adds a caller to an `unstable` subcommand from a hook] → The hook's
  author then moves it to `internal` with a reason. Both sides are outside the contract,
  so the snapshot diff shows the move and nothing is reported as breaking.

## Migration Plan

Nothing for adopters to do in 0.15.0. At the cut, write the migration step for each of
the three subcommands `status` reports. In 1.0.0, the D6 change.

## Open Questions

- (For the 1.0.0 change, D6) Keep a refusal for a project still holding the earlier state directory,
  or drop it. Either answer leaves this change unchanged.
