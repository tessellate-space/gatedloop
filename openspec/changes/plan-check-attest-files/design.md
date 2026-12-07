# Design: plan-check-attest-files

## Context

See proposal.md for why. Today the files an approval needs are spread over three writers in `bin/gates`:

- `cmd_approval_attest_local` (`--local`, legitimate only under `approval.plan: self`) and `cmd_approval_attest` (`--pr`, the `review` writer) both hash the working tree with `_approval_sha_worktree`, which returns `None`, and the writer refuses ("no plan artifact files found"), when none of `proposal.md`, `design.md` or `specs/**/*.md` exists. Both then write into `.openspec.yaml` through `_write_approval_keys` and refuse when it is absent.
- `_merged_plan_approval` (`--merged`, under `self`; also what `gates record-merged` runs on a merged `plan/<change>` PR) refuses when `openspec/changes/<change>/proposal.md` is absent from the PR's merge commit, then hashes the plan there with `_approval_sha_ref`, then writes `.openspec.yaml`.

`_plan_check_findings` knows none of this. `_plan_round` refuses to open a round on any of its findings, so whatever it reports also stops the loop. `_plan_record`'s `dry-run` checker runs `gates tests handoff <change> --dry-run` in a subprocess and records its exit.

## Goals / Non-Goals

**Goals:**

- A plan that an approval writer legitimate under the declared policy would refuse for a missing file is refused by `gates plan check`, so by `gates plan round`, before the plan PR merges.
- The writer and the check read the requirement from one place, so they cannot drift again.

**Non-Goals:**

- Changing what any writer accepts or refuses, or its message.
- Checking files an adopter's schema or process requires that no gatedloop command refuses on (#324 also named two such files; nothing in the shim reads them).
- Checking that a required file is committed. Like every other plan-check finding, this one reads the working tree; `/gatedloop:propose` commits the whole change directory.
- Changing `gates tests handoff --dry-run`, which also runs on change branches after approval.

## Decisions

### D1. One requirement list, keyed by writer

A module-level table in `bin/gates` names, per approval writer (`local`, `pr`, `merged`), what it requires of the change directory: `.openspec.yaml` for all three; "a plan artifact" (any path `_is_plan_artifact_relpath` accepts) for all three; and `proposal.md` for `merged`. `APPROVAL_POLICY_WRITERS = {"self": ("local", "merged"), "review": ("pr",)}` names the writers each policy makes legitimate. The helper `_approval_unmet(policy, present)` takes the policy and the set of POSIX paths, relative to the change directory, present in it, and returns, for each unmet requirement of the policy's writers, `(path, writers)`: `path` is the relative file name (`.openspec.yaml`, `proposal.md`) or, for the plan-artifact requirement, the sentinel `APPROVAL_PLAN_ARTIFACT` itself; `writers` is the tuple of writer names that would refuse. `_attest_absent_findings` (D2) maps a relative file name to `openspec/changes/<change>/<name>` and the sentinel to `openspec/changes/<change>/`. It returns them in a fixed order: `.openspec.yaml` first, then `proposal.md`, then the plan-artifact requirement.

The shape is two constants. `APPROVAL_COMMON_REQUIRES = (".openspec.yaml", APPROVAL_PLAN_ARTIFACT)` holds what all three writers require, where `APPROVAL_PLAN_ARTIFACT` is a sentinel string meaning "a path `_is_plan_artifact_relpath` accepts". `APPROVAL_WRITER_REQUIRES = {"local": (), "pr": (), "merged": ("proposal.md",)}` holds only what a writer requires beyond the common ones, as paths relative to the change directory. The helper reads both.

`_merged_plan_approval` loops over `APPROVAL_WRITER_REQUIRES["merged"]` instead of the literal, and checks only those paths in the merge commit, with its existing refusal text (`openspec/changes/<change>/<path> is absent from PR #<pr>'s merge commit ...`), which is byte for byte today's for `proposal.md`. It does not check the common requirements at the merge commit: its existing `_approval_sha_ref` and `_write_approval_keys` refusals already cover them, so nothing about `--merged` changes. `--local` and `--pr` keep their existing refusals unchanged; the table records what they already require, and the tests pin agreement for the two `self` writers this repository's own record job and planners use: `--merged` refuses a plan the check flags for `proposal.md` and attests the same plan once the check passes it, and `--local` refuses a plan the check flags for having no plan artifact and one it flags for a missing `.openspec.yaml`. `--pr` is not driven by a test here: it runs the same `_approval_sha_worktree` and `_write_approval_keys` refusals `--local` does, after a forge read the agreement does not depend on.

*Alternative: relax `--merged` to accept any plan artifact.* It would make the two agree by accepting bugfix-style plans, but `proposal.md` is `--merged`'s evidence that the PR merged this change's plan, and `_change_title` and the plan digest read it too. The issue asks for a loud refusal at check time, not a weaker attestation.

*Alternative: one list for every policy.* Requiring `proposal.md` under `review` would refuse plans that `--pr` accepts today, a new restriction with no writer behind it. The check reports only what the declared policy's writers refuse.

### D2. The plan check's `attest-absent` finding

`_plan_check_findings` lists the change directory's files (relative POSIX paths, as `_approval_sha_worktree` sees them, plus `.openspec.yaml`) and appends one finding per unmet requirement from D1's helper under `_approval_policy(m)`, in the helper's order and after every finding `_plan_check_findings` computes today. Under `--against`, `_plan_check_doc` still appends its `drift` findings after these, so the order is: today's static findings, then `attest-absent`, then `drift`. The findings are built by one function, `_attest_absent_findings(m, root, change)`, which `_plan_check_findings` calls and D3 reuses, so the path and detail are the same everywhere. The detail forms: kind `attest-absent`, task `None`, path the missing file (`openspec/changes/<change>/proposal.md`, `openspec/changes/<change>/.openspec.yaml`) or, for the plan-artifact requirement, `openspec/changes/<change>/`. The detail names the writer and the policy and ends in the remedy, in these forms. In each, `<change>` is replaced with the change's name; `<pr>` and `<n>` are printed literally, because the check knows no PR number; the backticks are literal characters of the detail, and the backslashes before them below are only markdown escaping and are not printed:

- `proposal.md is absent — under approval.plan: self, \`gates approval attest <change> --merged <pr>\` refuses a plan PR whose merge commit lacks it, so this plan could merge and never be approved; add proposal.md to the change, whatever its schema generates`
- `.openspec.yaml is absent — every approval writer (\`gates approval attest <change> --local | --merged <pr>\` under self, \`--pr <n>\` under review) records the approval there; restore it (\`openspec new change\` writes it)`
- `no plan artifact (proposal.md, design.md or specs/**/*.md) — \`gates approval attest <change> --pr <n>\` has nothing to hash and refuses; add one`

Under `self` the plan-artifact requirement is implied by `proposal.md`; the helper reports only the `proposal.md` finding then, so one missing file is one finding. The finding is not an advisory: `gates plan check` exits 1 and `gates plan round` opens no round and counts none, exactly as for the other static findings.

### D3. The dry-run checker re-reads the list

`_plan_record` with `--checker dry-run` runs `_attest_absent_findings` (D2) inside its `dry-run` branch, after the existing `--verdict` refusal and immediately in place of the subprocess, so every existing refusal (no open round, a moved digest, a checker the tier does not run, a `--verdict` given) still comes first. When it reports anything, the checker prints one `attest-absent: <path>: <detail>` line per finding to stdout, with `<path>` and `<detail>` exactly the `path` and `detail` that `_attest_absent_findings` (D2) returns, (where the subprocess's output is echoed today), records `findings` with a report holding those same lines, prints the usual `gatedloop: recorded dry-run: findings ...` line, and exits 1 without running the subprocess; otherwise it runs as today. `--report <file>` keeps its current precedence on this path too: when given, its contents replace the attest-absent lines as the stored report, exactly as they replace the subprocess's output today. In practice the round already refused such a plan, and deleting `proposal.md` after the round opened moves `plan_sha`, which `_plan_record` already refuses. The case this catches is `.openspec.yaml` removed mid-round, which no digest covers. It costs one directory listing.

## Risks / Trade-offs

- [A project that never had `proposal.md` under `self` now fails the plan check] → That plan could not have been approved through `--merged`, and `gates record-merged` runs `--merged`. Failing earlier is the point; the detail names the remedy.
- [The table and a writer drift again] → `--merged` reads the table; the tests drive `--merged` and `--local` against plans the check passes and flags; `--pr` shares `--local`'s two file refusals.
- [Public contract] → No change to `tests/contract.json`: no subcommand, option, document key or ledger field is added. `attest-absent` is a new value of the existing `kind` field, which the contract does not enumerate.
