# Proposal: plan-check-attest-files

## Why

`gates plan check` and `gates approval attest` disagree about which files a plan needs (#324). An adopter proposed a fix under a bugfix-style schema that writes no `proposal.md`. `gates plan check`, `openspec validate`, every plan-loop round and the preflight test author all passed it, and the plan PR merged. Only then did `gates approval attest <change> --merged <pr>` refuse it, because `proposal.md` was absent from the merge commit. The plan could never be approved, so the fix cost a second plan PR and a second human merge. A check that predicts what the handoff refuses should also predict what the attestation refuses, before the plan merges.

## What Changes

- **One list of the files approval needs.** The shim holds, in one place, the files each approval writer requires of a change: `.openspec.yaml` (where every writer records the approval), at least one hashed plan artifact (`proposal.md`, `design.md` or `specs/**/*.md`, without which there is nothing to hash), and, for `--merged`, `proposal.md` (its proof that the PR merged this change's plan). `gates approval attest --merged` reads its `proposal.md` requirement from that list. Its refusal and its wording are unchanged.
- **The plan check reports them.** `gates plan check <change>` reports a new finding, `attest-absent`, for each file a writer legitimate under the declared `approval.plan` policy requires and the change lacks: under `self` (`--local`, `--merged`), `.openspec.yaml` and `proposal.md`; under `review` (`--pr`), `.openspec.yaml` and at least one plan artifact. Each finding names the file and the writer that would refuse. `gates plan round` refuses to open a round on it, because it already reads the same findings.
- **The loop's dry-run checker reports them too.** `gates plan record <change> --checker dry-run` records `findings`, exits 1 and names the file when a required file went missing after the round opened. `gates tests handoff --dry-run` on its own is unchanged.
- Docs: `SETUP.md` (the plan check's findings, and the `--merged` paragraph), `README.md` (the plan check's one-line summary) and `AUTOMATION.md` (the row on what opens no round).

Out of scope: files an adopter's own schema or process requires that no gatedloop command refuses on. The check reports what the shim refuses, and nothing else.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `plan-preflight`: the plan check, and so the round, refuses a plan missing a file the policy's approval writers require; the dry-run checker records the same refusal.

## Impact

- `bin/gates`: a shared requirement list consulted by `_merged_plan_approval`, `_plan_check_findings` (and through it `_plan_round` and `_plan_check_doc`) and `_plan_record`'s dry-run checker.
- `tests/`: a new `tests/test_plan_check_attest_files.py`. No existing test module is expected to change: the fixtures that drive the plan check already write `proposal.md` and `.openspec.yaml`.
- Public contract: `tests/contract.json` is unchanged. No subcommand, option, document key or ledger field is added; `attest-absent` is a new value of an existing `kind` field in `gates plan check --json`.
- Docs: `SETUP.md`, `README.md`, `AUTOMATION.md`.
