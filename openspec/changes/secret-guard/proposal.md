# Proposal

## Why

Agents in a gatedloop lane can read credentials, and nothing in the loop notices when a value they read reaches a commit, a pull-request body or the run ledger (#305). The shim itself never reads `.env` or records the environment, but the loop has no guarantee about what its artifacts carry, the permission scaffold has no deny rules, and SETUP.md's classifier example teaches reading a key from a `.env` file in the working tree.

Masking tool output and flagging reads of secrets are useful without gatedloop, so they belong in a separate standalone plugin and are out of scope here. This change makes the one guarantee gatedloop can enforce: **no secret leaves the loop in any artifact it produces.** It stands on its own without that plugin, and uses the plugin's output when it is present.

## What Changes

- A new opt-in manifest key, `loop.secret-scan`: `refuse` or `skip` (default `skip`), or a mapping `{mode, fingerprints, allow}`. Under `skip` nothing changes.
- A **built-in, stdlib-only secret scan** in `bin/gates`. It has two detectors. The first is a shipped pattern set, `rules/secret-patterns.json`, of narrow credential shapes with vendor prefixes. The second is an optional **fingerprint file** of SHA-256 digests of known values. The adopter or the companion masking plugin writes that file. The shim reads only digests, never a value, `.env` or the environment. A hit reports the detector, the path and the line, or the variable name for a known value, and **never the value**.
- Under `refuse`:
  - **At commit**, `gates discipline check-commit` scans the lines the staged diff adds, at every grade, ledger-only and planning commits included. A hit refuses the commit. The same check runs from both the `PreToolUse` commit hook and the git `pre-commit` hook.
  - **At `gates merge`** step 1, in both modes, the scan covers the lines the change adds against the merge base, its commit messages and, in pull-request mode, the pull-request body. That body is now rendered before the push. A hit halts the merge at step 1, before anything is pushed or integrated.
  - Inside an agent session (`gates discipline agent-session`), every commit requires the git `pre-commit` hook to be installed, because the tool hook can time out open; outside one the scan still runs without it (maintainer decision).
  - **At push**, the git `pre-push` hook's check scans every commit the push would publish that no remote-tracking ref holds, plan branches and preflight snapshots included.
  - `/gatedloop:propose` scans each plan pull-request body before publishing it.
  - Each commit or merge refusal appends a `secret-scan` ledger row that lists the hits without their values.
- `gates secrets check [--staged | --change <name> | --file <path> | --pr-body <file>]` runs the same scan by hand. It exits 1 on a hit. `gates secrets mode` prints the resolved mode.
- `gates secrets record --kind redaction|flagged-read --name <NAME> --tool <tool> [--task N.M]` appends a `secret-event` ledger row. It carries the variable name, the tool and the task, never a value, and refuses a name that the scan itself would flag. The companion plugin, or any hook of the adopter's, calls it. `gates merge` step 1 prints an advisory count of these rows.
- A new halt cause, **`secret-exposure`**. The implementer halts with it when the scan refuses its commit, or when it has read a live credential. It never retries around the scan.
- `/gatedloop:gates-init` step 9 offers opt-in **deny rules** for `.env` reads, environment dumps and remote shells. `/gatedloop:upgrade` offers them, and the key, through `adoption/catalog.json`.
- SETUP.md's classifier example stops reading `.env`. SETUP gains a section on keeping credentials out of the loop: secret-manager references, a proxy that injects credentials, an outbound allowlist and short-lived credentials. README, AUTOMATION and `docs/status.md` say what is and is not protected.

Rejection test: the scan makes a stated guarantee enforceable ("no secret leaves the loop in any artifact"). It names no stack command, and its patterns are data about credential formats, not tools. It authors no artifact. Masking and read-flagging, which would be "detect and advise" rather than "close", stay in the companion plugin. The choice of a built-in scan over a new optional gate is design D1.

## Capabilities

### New Capabilities

- `secret-guard`: the opt-in scan of what the loop commits and publishes, its detectors and their inputs, the record of secret events, and the credential deny rules offered at onboarding.

### Modified Capabilities

- `escalation-record`: the closed set of halt causes gains `secret-exposure`.

## Impact

- `bin/gates`:
  - the `loop.secret-scan` key;
  - the scanner (`_secret_scan`) and the pattern loader;
  - `gates secrets check` and `gates secrets record`;
  - the `secret-scan` and `secret-event` ledger events (in `NON_GATE_EVENTS`) and three new `LEDGER_ROW_FIELDS` (`hits`, `secret`, `tool`), placed before `v`;
  - a refusal in `_check_commit_verdict` (with the git pre-commit hook requirement), in `_merge_prove_head` and in `_check_push`;
  - the pull-request body rendered before the push in `_merge_pr_steps`;
  - `secret-exposure` in `HALT_CAUSES`.
- `rules/secret-patterns.json` (new), `schema/gates.schema.json`, `adoption/catalog.json`, `tests/contract.json`, `tests/parser-structure.json` and `tests/_ledger_fields.py`.
- `agents/tdd-implementer.md`, `agents/merge-runner.md`, `skills/tdd-apply/SKILL.md`, `agents/test-author.md`, `commands/gates-init.md` and `commands/propose.md`.
- README.md, SETUP.md, AUTOMATION.md and `docs/status.md`. (`docs/candidates.md` already holds the deferred "Halt on a credential prefix in any tool output" entry D9 points to; no task edits it.)
- One hook script change: `hooks/gate-commit.sh` passes the scan's allowed block through on a pass and gives a secret refusal its own denial line (design D6, a maintainer decision). The git `pre-push` template is unchanged: it already runs `gates discipline check-push` for every ref. Both commit hooks already call `gates discipline check-commit`, so the refusal itself needs no hook edit.
