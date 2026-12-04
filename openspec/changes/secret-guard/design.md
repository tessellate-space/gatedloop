# Design

## Context

See proposal.md for the motivation. The relevant current state:

- **Commit enforcement.** Both commit layers, `hooks/gate-commit.sh` (`PreToolUse`) and `templates/git-hooks/pre-commit` (git layer), call `gates discipline check-commit <tree>`, which runs `_check_commit_verdict(m, root, tree)`. It grades the staged diff in one of three ways:
  - `ledger`: only `.gatedloop/runs/**` is staged.
  - `planning`: `openspec/**`, the rules-doc and ledger rows. The check is manifest plus OpenSpec validation.
  - `marker`: anything else, which needs a `ci` marker on the tree.
  Ledger rows are stripped from every hashed tree, so no `ci` run has ever seen them.
- **Hook timeouts fail open.** A `PreToolUse` command hook that exceeds its timeout lets the tool call continue (Claude Code hooks docs, "Timeouts", checked 2026-12-03). `gate-commit.sh` has a 10 s timeout. The git `pre-commit` hook has no timeout, so it is the layer that holds.
- **The merge.** `_merge_prove_head(m, root, change, require_acceptance)` is step 1 in both modes. In pull-request mode, `_merge_pr_steps` pushes the branch at step 2 and only renders the body (`_render_acceptance_brief`) at step 4, after the push.
- **Halt causes.** `HALT_CAUSES` is the closed set that the `escalation-record` spec owns. `tests/test_outcomes.py` pins it.
- **The shim's existing promise.** SETUP.md (the `loop.plan-preflight.classifier` paragraph) says that the shim never reads `.env` or any key, passes its environment through, and never prints or records it. This change keeps that promise and extends it to the scan.
- **Facts about the host, checked against the Claude Code docs on 2026-12-03:**
  - Deny rules are evaluated before ask and allow. A deny at any settings level cannot be allowed at another, and deny rules hold in every permission mode.
  - `Read(./.env)` and `Read(./.env.*)` is the documented syntax. `Read` deny rules are applied best-effort to Grep, Glob and the file commands Bash recognises (`cat`, `head`, …), but not to arbitrary scripts.
  - `Bash(x *)` matches `x` with any arguments and the bare `x`.
  - `sandbox.network` has `allowedDomains`, `deniedDomains`, `httpProxyPort` and `socksProxyPort`. `strictAllowlist` takes effect only from user or managed settings, never from a repository's files.
  - PostToolUse `updatedToolOutput` replaces a built-in tool's output before Claude sees it, and `decision: "block"` does not hide it. PreToolUse `updatedInput` is what permission rules match.

## Goals / Non-Goals

**Goals:**

- When the adopter opts in, nothing the loop commits, merges or publishes carries a credential the scan can recognise.
- The shim never holds a secret value: not from `.env`, not from the environment, and not from its own input.
- It works without the companion masking plugin, and uses that plugin's output when it is present.
- It costs nothing when off, and stays O(diff) when on.

**Non-Goals:**

- Masking tool output or flagging reads (layers 1 and 2 of #305). Those belong to the standalone plugin. This change only records what that plugin reports (D7).
- Stopping a determined or prompt-injected agent. The scan catches accidents: a value split, encoded or reworded passes it.
- Protecting the model's context or the host's telemetry. A value an agent read was already sent to the model. The scan stops it from also landing in git or on the forge.
- Scanning the history that existed before opt-in. The scan covers what each commit and each change adds.
- Scanning commits and pushes a human makes outside an agent session. Both git hooks are no-ops there (git-layer-enforcement D1), and the `PreToolUse` hook never sees them.
- Scanning pull-request bodies written outside `gates merge` and `/gatedloop:propose` (a body a human or an agent writes with `gh` directly).

## Decisions

**D1. A built-in stdlib scan, not an optional declared gate.** Two options were weighed.

- *(a) A new abstract gate, `secret-scan`, that the adopter binds (to any scanner), skipped cleanly when it is undeclared.* It fits `stack-agnostic-prompts` and gives the best detection. But:
  1. The commit hook must not run a gate. A full scanner under a 10 s hook timeout is the same problem `ci` has, and hook timeouts fail open. So (a) would need a second per-tree marker, which an adopter can already get today by adding a scanner to `ci`.
  2. The two artifacts #305 cares most about are invisible to any gate. Ledger rows are stripped from every hashed tree, so no gate ever vouches for them. The pull-request body is rendered by the shim inside `gates merge`. A gate would need a new argument contract to receive them.
  3. A gate knows no known values unless the adopter wires them in.
  4. An optional gate that is skipped when undeclared turns the guarantee into "whatever you bound". Requiring it under the key just restates (b) with a binding step added.
- *(b) A small built-in scan in the shim.* It is deterministic and lives in code, which is where gatedloop puts every selection an agent must not skip. It sees exactly the bytes the shim commits and publishes. It costs O(added lines) and fits inside the hook timeout, and the git-layer hook has no timeout at all. It needs no third-party code, so `zero-dep-shim` holds.

**Decision: (b).** Rejection test:
- Does it author an artifact? No.
- Does it know a stack command? No. The patterns describe credential formats, not tools.
- Does it make a stated guarantee enforceable? Yes.

So it is ours. Option (a)'s strength stays available without a new gate: an adopter who wants a full scanner puts it in `ci`. SETUP says so, as an offer rather than a binding.

**D2. The key: `loop.secret-scan`, a scalar or a mapping, default `skip`.**

```yaml
loop:
  secret-scan: refuse          # or skip (the default)
  # or:
  secret-scan:
    mode: refuse               # refuse | skip, default skip
    fingerprints: ~/.config/myproject/secret-fingerprints.json   # optional
    allow: ["tests/fixtures/**"]                                  # optional
```

The values are `refuse` and `skip`, never `on` and `off`, for the PyYAML reason in plan-preflight D12.

- The mapping form follows `loop.plan-preflight`.
- `gates validate` rejects:
  - any other mode, naming both values;
  - an unknown mapping key, naming `mode`, `fingerprints` and `allow`;
  - a `fingerprints` that is not a string;
  - an `allow` that is not a list of strings;
  - a `fingerprints` path that lies inside the repository and is not ignored by git. The path, resolved as `_secret_scan_settings` resolves it, is inside the repository when it lies under the main worktree's root or under the current worktree's root; it is then checked with `git -C <that root> check-ignore -q <path relative to that root>` against each of the two roots that contains it (both, for a lane nested inside the main checkout), and rejected when any of those checks exits non-zero. A path under neither root is outside and accepted.
- The mode is opt-in, per the maintainer's rule. A scan that refuses commits is a change in loop behaviour that an adopter has to choose.
- `_secret_scan_settings(m, root)` returns `{mode, fingerprints, allow}`, with `fingerprints` resolved (`~` expanded; a relative path is joined to the main worktree's root, the parent of `git rev-parse --path-format=absolute --git-common-dir`, so a lane in a linked worktree finds the same ignored file the main checkout holds) or `None`, and `allow` as a list. On a value that D2's shape checks reject (a mode other than `refuse` or `skip`, an unknown mapping key, a non-string `fingerprints`, a non-list `allow`), it raises `_SecretScanInputError` with the same message `gates validate` prints for it, because `load_manifest` does not validate and the commit check validates only at planning grade. Every caller turns that into its input refusal (D5), so an invalid value refuses every commit, merge, push, `secrets check` and `secrets record` under any written mode, `skip` included: each caller resolves the settings before it reads the mode, and `gates secrets mode` exits 1 (D6). The tracked-path check needs git and stays with `gates validate` alone.

**D3. Detector one: shipped patterns, `rules/secret-patterns.json`.**

The file is `{"version": 1, "patterns": [{"id", "regex", "description"}]}`. Each `description` names the pattern's literal prefixes exactly as the table's third column gives them; `url-credentials` has none, so it never triggers the read rule (D9). The file is loaded relative to the shim the way `PLAN_TIER_DIMENSIONS_FILE` is. The file is invalid when it is missing or unreadable, not JSON, has a `version` other than 1, has a `patterns` that is not a list, holds an entry that is not an object of three strings `id`, `regex` and `description`, or holds a `regex` that `re.compile` rejects. An invalid file raises `_SecretScanInputError` naming the file and the first problem (D5), so it refuses every scan that runs (`fail-loud-gates`).

The set is narrow on purpose. Each pattern is a vendor prefix or a structural marker, and there is no entropy heuristic and no generic `password=` rule, because those are the false positives that would stall a commit path:

| id | regex | literal prefixes |
|---|---|---|
| `aws-access-key-id` | `\b(?:AKIA\|ASIA)[0-9A-Z]{16}\b` | `AKIA`, `ASIA` |
| `github-token` | `\bgh[pousr]_[A-Za-z0-9]{36,255}\b` | `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_` |
| `github-fine-grained-pat` | `\bgithub_pat_[A-Za-z0-9_]{82}\b` | `github_pat_` |
| `gitlab-pat` | `\bglpat-[A-Za-z0-9_-]{20,}\b` | `glpat-` |
| `slack-token` | `\bxox[abposr]-[A-Za-z0-9-]{10,}\b` | `xoxa-`, `xoxb-`, `xoxp-`, `xoxo-`, `xoxs-`, `xoxr-` |
| `anthropic-api-key` | `\bsk-ant-[A-Za-z0-9_-]{32,}\b` | `sk-ant-` |
| `openai-api-key` | `\bsk-(?:proj\|svcacct\|admin)-[A-Za-z0-9_-]{20,}\b` | `sk-proj-`, `sk-svcacct-`, `sk-admin-` |
| `google-api-key` | `\bAIza[0-9A-Za-z_-]{35}\b` | `AIza` |
| `stripe-live-key` | `\b[rs]k_live_[0-9A-Za-z]{24,}\b` | `sk_live_`, `rk_live_` |
| `private-key-block` | `-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----` | `PRIVATE KEY-----` |
| `url-credentials` | `\b[a-zA-Z][a-zA-Z0-9+.-]*://[^\s/:@]+:(?![$<{%])[^\s/@]+@` | none |

(The `\|` in the table is markdown escaping. The file holds a plain `|`.)

Each line yields at most one pattern hit: the first pattern, in file order, that matches anywhere in the line. A pattern hit in a path that one of the `allow` globs matches (the same `_matches` that `surfaces[].match` uses) is reported as `allowed` on stderr and does not refuse. `allow` never applies to `.gatedloop/runs/**`, commit messages, the acceptance brief, the pull-request body or a secret name (the `where` values `commit <sha12>`, `acceptance brief`, `pull-request body` and `secret name`).

*Maintainer decision (2026-12-04): the pattern set above, `url-credentials` included, is the scope.*

**D4. Detector two: known values, from a fingerprint file the shim never writes.**

The file is `{"version": 1, "entries": [{"name": "<NAME>", "sha256": "<64 lowercase hex>"}]}`. Each digest is the SHA-256 of the value's UTF-8 bytes. *Maintainer decision (2026-12-04): plain SHA-256, unsalted and without an HMAC key, is kept.*

*Where known values come from, without the shim ever reading one:*
- The shim reads only digests. It never reads `.env`, never reads `os.environ` for a value, and never takes a value as an argument or on stdin.
- The file is written outside the shim, by whoever legitimately holds the values:
  - the companion masking plugin, when it is installed (it already knows the values it masks);
  - the adopter, by pasting digests into the file: SETUP documents the digest one-liner and the file shape (D11).
- It lives outside the repository or in an ignored path (D2). A declared file that is missing, unreadable, not JSON, of the wrong version, or holding an entry that is not `{name, sha256}` with 64 lowercase hex digits refuses every scan that runs (exactly: `entries` missing or not a list is invalid; an empty list is valid and matches nothing; an entry is valid when it is an object whose `name` is a string matching the `--name` shape `^[A-Za-z][A-Za-z0-9_.:-]{0,63}$` (a name is printed in hits, D7) and whose `sha256` is 64 lowercase hex digits, extra keys ignored, because the companion plugin may write more), naming the file and the first problem: `gates secrets check` and `gates secrets record` under any mode, the commit, merge and push scans under `refuse` (under `skip` they do not run, D6). It never prints the file's content.

*Matching.* Each scanned line is split into tokens on whitespace and on the characters ``"'`,;()[]{}<>``. For each token T, the candidates are:
- T itself;
- the part of T after its first `=` or `:`, whichever comes first;
- each piece of T split on `=:@/?&#`.

Each candidate of 8 characters or more is hashed and compared against the digest set. A match is a hit named by the entry's `name`. A line yields at most one known-value hit per entry name: hits are deduplicated on `(where, line, name)`, keeping the first, so `API_KEY=<value>`, where the after-`=` part and the split piece are the same candidate, gives one hit. Known-value hits are never allowed (D3's `allow` does not apply). A value is real by definition, so the only remedy is to remove it from the artifact and rotate it.

So `DB_PASSWORD=value`, `"value"`, `key: value`, `Bearer value` and `scheme://user:value@host` are all found. A value shorter than 8 characters, or one containing a delimiter, is not. SETUP says so, and says that a writer may add digests of other forms (base64, URL-encoded) as extra entries under the same name.

**D5. What the scan reads, and what it prints.** `_secret_scan(m, root, sources)` takes a list of `(where, lines)` sources, where `lines` is a list of `(line_no, text)` pairs, so a diff's scattered added lines keep their file line numbers. For a diff, `line_no` is the new-side number from the hunk header (`+c,d`); for a file, a commit message, the acceptance brief or the pull-request body (rendered by the merge, or read from a `--pr-body` file) it counts from 1; a secret name is the single line 1. The scan returns hits `{detector, name, where, line, allowed}`:
- `detector` is a pattern id, or `known-value`;
- `name` is the entry's name, or null;
- `where` is a path, `commit <sha12>`, `acceptance brief`, `pull-request body` or `secret name`;
- `line` is 1-based;
- `allowed` is true for a pattern hit that an `allow` glob covers (D3), else false.

Hits come back in a fixed order: sources in the order given, then lines in `line_no` order, and within a line the pattern hit (if any) before the known-value hits, which follow in the order of the token that first produced each. Every printed list, every `hits` field and every "first hit" (the halt detail of D9, the `(<detector>)` of `gates secrets record`'s refusal) uses this order.

Text is decoded the same way everywhere: git output (the diffs and the commit messages) is read as bytes and decoded as UTF-8 with `errors="replace"`, as the shim already does for other git output, and a `--file` is read as bytes and decoded the same way. So a staged text file that is not valid UTF-8 is scanned with replacement characters and never raises. A `--file` holding a NUL byte is treated as binary, as git treats such a file in a diff: it is not scanned, `gates secrets check` prints `1 binary file(s) not scanned`, and it exits 0.

An unusable input (the pattern file, or a declared fingerprint file, per D3 and D4, or an invalid `loop.secret-scan` value, per D2) raises `_SecretScanInputError(message)`, a new exception task 1.1 adds, from `_secret_scan` (or, for the value, from `_secret_scan_settings`) whatever the mode (`_secret_scan` never reads the mode; its callers do), whose message names the file and the first problem and never holds the file's content. Every caller turns it into a refusal whose text is exactly `gatedloop: secret scan cannot run — <message>`: `gates secrets check` prints that on stderr and exits 1; the commit check prints it on stderr and returns `(1, None)`; the merge raises `_MergeHalt(1, "gatedloop: secret scan cannot run — <message>")`, so the merge's printed halt contains the prefix; `gates secrets record` prints it on stderr and exits 1. An input refusal writes no `secret-scan` row, because it has no hits.

Nothing in a hit, a message or a row carries matched text. A refusal on hits starts with the fixed header `gatedloop: secret scan refused (<commit|merge|push|check|record>):` and then prints one line per hit, `  <where>:<line> <detector>[ (<name>)]`, then, at commit and merge only, the remedy below, and at push the push remedy (`gates secrets check` prints no remedy, because nothing is being committed; `record` has its own one-line refusal, below):

> remove the value from the artifact, rotate the credential (it reached the agent's context), then commit again; a pattern hit in a fixture can be allowed with loop.secret-scan.allow

The push remedy:

> the value is in a commit this push would publish: rewriting the branch's history and rotating the credential are a human's decision; a pattern hit in a fixture can be allowed with loop.secret-scan.allow

A refusal lists only the hits that refuse. Allowed hits are printed separately, on every path (commit, merge, push, check), under the header `gatedloop: secret scan allowed (<commit|merge|push|check>):` and one line each in the same format with ` allowed` appended: `  <where>:<line> <detector> allowed`. When a refusal is also printed, the allowed block follows the remedy: at commit both go to stderr in that order; at merge the allowed block is appended to the `_MergeHalt` message after the remedy, so the merge's halt handler prints it after the refusal. At push both go to stderr, the allowed block after the push remedy. When nothing refuses, the allowed block is printed alone on stderr and the commit, merge or push goes on. `gates secrets check` prints both blocks on stdout instead, refusing hits first, with no remedy between them.

`gates secrets record` has its own refusal for a flagged `--name`, a single line on stderr with no hit lines and no remedy, naming the first hit's detector in the order above (so a pattern before `known-value` when both flag the name): `gatedloop: secret scan refused (record): --name looks like a credential (<detector>); pass the variable's name, never its value`.

The sources are:
- **Commit** (`--staged`): the added lines of `git diff --cached --no-color --no-ext-diff --unified=0` against `HEAD`, or against the empty tree on an unborn branch. A line is a hit candidate when it starts with `+` and is not a `+++` header; the scanned text is that line without its leading `+`, so a value that starts an added line is its own first token. The diff runs with `-c core.quotePath=false`, and the path comes from the `+++ b/<path>` header. A header git still quotes (`+++ "b/…"`, for a path holding a quote, a backslash or a control character) is unquoted: its C escapes (`\\`, `\"`, `\t`, `\n` and three-digit octal) are decoded to bytes and the bytes to UTF-8 with `errors="replace"`. The hit's `where` and the `allow` match both use that decoded, repository-relative path. The line number comes from the hunk header. Git reports binary files as `Binary files … differ` with no lines, so they are not scanned. `gates secrets check` prints how many were skipped, and the commit path prints nothing about them on a pass.
- **Change** (`--change <name>`, and the merge): the added lines of `git diff <merge-base>..refs/heads/<change>` on the same rules. The merge base is that of the change branch and the resolved integration target (`_resolve_merge_target`). The sources also include each commit message in `git log <merge-base>..refs/heads/<change>`, with `where` set to `commit <sha12>`. A message is the commit's raw `%B` (subject on line 1, then the body), read per commit with `git log --format=%H%x00%B%x00 <merge-base>..refs/heads/<change>`; every commit in the range counts, merge commits included.
- **Push** (the pre-push check, D6): the commits `git rev-list --reverse <sha> --not --remotes` lists, that is, those no remote-tracking ref already holds, oldest first. For each, the added lines of `git -c core.quotePath=false diff --no-color --no-ext-diff --unified=0 <parent> <commit>`, where `<parent>` is its first parent or the empty tree for a root commit, on the commit rules above (paths, quoting, line numbers, binaries), followed by its raw `%B` as `commit <sha12>`. Each commit is diffed on its own, because every commit a push sends reaches the remote, not only the branch's final tree. With no remote-tracking ref at all (a first push), every commit reachable from `<sha>` is scanned.
- **Pull-request body file** (`--pr-body <file>`): every line of the file, read and decoded as `--file` is but never skipped as binary (a body holding a NUL byte is scanned like any other, because it is about to be published as text), with `where` `pull-request body`, which `allow` never covers (D3), whatever the file's path.
- **File** (`--file <path>`): every line of the file. The path is resolved first. "Inside the repository" means under the current worktree's root (`root`), and the path is taken relative to that root; any other path, another worktree's included, is outside. For a file inside the repository, the hit's `where` and the `allow` match both use the repository-relative path, so an absolute path (as the Read tool gives) under `tests/fixtures/` is covered by `tests/fixtures/**`; for a file outside the repository, both use the path as given.

**D6. Where the scan refuses.** All of these apply only under `refuse`.

- *Commit.* `_check_commit_verdict` runs the staged scan first, before grading. A hit returns `(1, None)` with the refusal on stderr, at every grade, because ledger-only and planning commits carry rows and prose too. Both commit layers inherit the refusal without a hook edit. The git layer holds even if the `PreToolUse` hook times out. `hooks/gate-commit.sh` captures `check-commit`'s output with `2>&1` and, today, prints it on a pass only for a `unit` verdict and ends every denial with "run the gate named above, then stage exactly what it tested and commit again". It gets two edits: (1) right after `check-commit` passes, before the ledger-grade exit (for symmetry only: a ledger-grade commit stages only `.gatedloop/runs/**`, which `allow` never covers, so that path never prints the block), when the output holds `gatedloop: secret scan allowed (commit):` it echoes the output to stderr, and the `unit` echo is then skipped so nothing prints twice; (2) on a denial whose output holds `gatedloop: secret scan refused (commit):` or `gatedloop: secret scan cannot run — `, it echoes the output to stderr and ends with `gatedloop: commit denied in '<repo>' — the secret scan refused; see above.` in place of the run-the-gate line, still exiting 2. Every other path of the hook is unchanged. *Maintainer decision (2026-12-04): this hook edit, the planner's option (a), is confirmed; the alternative of leaving the hook alone is not taken.*
- *The git pre-commit hook is required.* Under `refuse`, inside an agent session (`cmd_agent_session(root)` returns 0, the test `gates discipline agent-session` makes), `_check_commit_verdict` first checks `_hook_state(root, "pre-commit")`, before the scan and at every grade. Outside an agent session the hook check is skipped and the scan still runs: the git hooks are themselves no-ops there (git-layer-enforcement D1), so requiring one adds nothing, and the shim's own commits in a forge checkout with no hook (`gates record-merged` and its attest commit in the record job) must still land. *Maintainer decision (2026-12-04, hook-scope option (a)): the requirement applies only inside an agent session (`gates discipline agent-session`); the scan still runs everywhere.* Any state other than `wired` returns `(1, None)` with `gatedloop: secret scan cannot run — loop.secret-scan: refuse requires the git pre-commit hook (state: <state>); run `gates hook install`` on stderr and writes no row. The message carries the input-refusal prefix on purpose: every commit is refused until the hook is wired, exactly as for an unusable input, so the hook's denial line, the implementer's `environment` halt and the merge runner's uncommitted-row exception (D9) apply with no further prompt text. *Maintainer decision (2026-12-04, answer 4): `refuse` requires the git pre-commit hook, because `gate-commit.sh` can time out open and the git layer cannot.*
- *Push.* `gates discipline check-push <sha> --remote-ref <ref>`, which the git `pre-push` hook already runs for every ref a push updates (deletions excepted), runs the push scan (D5) under `refuse`, for every ref, before its merge-target logic. A non-allowed hit prints the refusal with header `(push)`, the hits and the push remedy, then any allowed block, on stderr, and exits 1, so the hook refuses the push; it writes no row, because a push cannot carry a commit of its own. An unusable input prints `gatedloop: secret scan cannot run — <message>` and exits 1. Only allowed hits: the allowed block on stderr, and the check goes on to its merge-target logic. The hook template is unchanged. A push from `gates merge` passes through the same hook, so its commits are scanned again; in pull-request mode the change branch's commits are scanned one by one, so a value added and then removed inside the branch refuses the push although the step 1 change scan, which sees only the net diff, passed. The scan holds where the pre-push hook is installed and in an agent session (git-layer-enforcement D1). *Maintainer decision (2026-12-04, answer 1): pushes are scanned, plan branches and `gatedloop/preflight/<change>` snapshots included.*
- *Plan pull-request bodies.* `/gatedloop:propose` step 7, when `gates secrets mode` prints `refuse`, writes each body it is about to publish (at `gh pr create`, and at any later body update the command makes) to a fresh `mktemp` file outside the repository, runs `gates secrets check --pr-body <file>` before the push and before `gh`, and publishes exactly that checked file with `gh pr create --body-file <file>` (or `gh pr edit --body-file <file>`), never an inline body typed again; it removes the file afterwards. On exit 1 it publishes nothing (no push, no `gh pr create` or body edit) and reports the output verbatim: removing the value and rotating it are the human's. If `gates secrets mode` exits non-zero, it stops and reports that message. *Maintainer decision (2026-12-04, answer 2): `/gatedloop:propose` scans the plan pull-request bodies it writes.*
- *Merge, both modes.* `_merge_prove_head` runs the change scan right after the plan-approval check (`_plan_approval_refusal`) and before `stores = _marker_stores(...)`, so it follows the trailing-ledger-row commit and sees those rows. A non-allowed hit raises `_MergeHalt(1, …)` at once, with the refusal; it is not added to `problems`. When no integration target or no merge base resolves for the change scan, it raises `_MergeHalt(1, "gatedloop: secret scan cannot run — no merge base for '<change>' (<reason>)")`, `<reason>` as `gates secrets check` gives it, and writes no row; the `cannot run — ` prefix makes the merge runner halt as `environment` (D9).
- *The merge's own commits.* `_merge_commit` runs `discipline check-commit` before every squash, record and archive commit, so under `refuse` each inherits the commit check: the hook requirement and the staged scan. A refusal raises `_MergeHalt(<step>, "the commit check refused the commit:\n…")` holding the `(commit)` header or the `cannot run — ` line, after `_abandon_integration`, so the target is unchanged. The likeliest case is the archive commit: spec text that `allow: ["openspec/changes/**"]` covered is copied into `openspec/specs/**`, which that glob does not cover. Its `detail: "commit"` row follows the commit rule: written only when `_resolve_change_name(root, None)` names a change in the checkout the merge runs in.
- *Acceptance brief, both modes.* `_merge_prove_head` ends by rendering the acceptance brief and printing its scenario titles. Under `refuse` it scans each brief it renders, as `acceptance brief`, right after rendering it and before the `gatedloop: step 1 — the head is proven …` line, so a refusal prints no line of the acceptance block; when no checkout holds `openspec/changes/<change>/`, no brief is rendered and none is scanned, as today. A hit writes the same `detail: merge` row and raises `_MergeHalt(1, …)`, so no title reaches stdout. The refusal names the line by `where` and number only.
- *Pull-request body.* Under `refuse` only, `_merge_pr_steps` renders the body right after step 1 and before the step 2 push, and scans it as `pull-request body`; under `skip` the body is rendered at step 4 after the push, as today. A hit writes the same `detail: merge` row and raises `_MergeHalt(1, …)`, so nothing is pushed. Step 4 uses the body it already rendered. Rendering earlier changes nothing else, because the brief is computed from local state alone.
- *Refusal rows.* Each refusal on a hit at commit or merge appends one `secret-scan` row through `_append_ledger_row`: `{gate: "secret-scan", change, outcome: "refused", detail: "commit"|"merge", hits}`. Its `hits` list only the hits that refused; allowed hits are printed and not recorded. At commit the row goes to the repository the check runs in, for `_resolve_change_name(root, None)`. At merge it goes to the change's lane (`_worktree_holding(root, change)`) when one holds the branch, else to `root`. With no change resolved, there is no row and the refusal still stands. The row rides with the next ledger commit, and its `hits` hold no value, so the scan accepts it.

`gates secrets check` with no flag means `--staged`. It never writes a row. It exits 0 when clean or when every hit is allowed, 1 on a non-allowed hit or a refused input, and 2 on a usage error (more than one of `--staged`, `--change`, `--file` and `--pr-body`). It also exits 1, with no scan, on these inputs:
- `--change` naming no branch: `gatedloop: secrets check — no branch '<name>'`;
- no integration target, or no merge base with it: `gatedloop: secrets check — no merge base for '<name>' (<reason>)`, where `<reason>` is the reason `_resolve_merge_target` returns when no target resolves, and `no common ancestor with <target>` when `git merge-base` finds none;
- a `--file` or `--pr-body` file that is missing or unreadable: `gatedloop: secrets check — cannot read <path>`. After the hits it prints `N binary file(s) not scanned` when N is above 0. It runs whatever the mode is, so an adopter can try the scan before opting in. Under `skip`, commit and merge call nothing.

`gates secrets mode` prints the mode `_secret_scan_settings` resolves (`refuse` or `skip`, `skip` when the key is absent) and exits 0. With no manifest it exits 1 with the shim's usual no-manifest message; with an invalid `loop.secret-scan` value it exits 1 printing D2's validation message for that key on stderr, and prints no mode. The read rule (D9) halts as `environment` on that exit.

**D7. Secret events: `gates secrets record`.**

The command is `gates secrets record --kind redaction|flagged-read --name <NAME> --tool <tool> [--task N.M]`. It appends `{gate: "secret-event", change, task, outcome: <kind>, secret: <NAME>, tool}` to the current change's ledger. `--task` is taken as given, as `gates halt record` takes it (no shape check, not checked against `tasks.md`); when it is omitted the row's `task` is null. It is the interface the companion plugin, or any hook of the adopter's, calls when it masks a value or flags a read.

It refuses, writing no row and exiting 1:
- a `--name` that does not match `^[A-Za-z][A-Za-z0-9_.:-]{0,63}$`;
- a `--tool` that does not match `^[A-Za-z][A-Za-z0-9_]{0,127}$`;
- a `--name` that the scan (D3, D4) flags. This catches a caller that passes a value where a name belongs. It also runs the fingerprint check when a file is declared, even under `skip`. The name is scanned as the single source `("secret name", [(1, <name>)])`. `allow` never covers that `where`, so every hit on it refuses;
- a `_SecretScanInputError`, printing its message.

The shape checks, the name scan and the `_SecretScanInputError` refusal all run before the change-branch check, as `gates review provenance` validates its input first. So an invalid or flagged name exits 1 even off a change branch. Only a valid name off a change branch reaches the next rule: it writes nothing, says so on stderr, and exits 0. It records under any mode, because its caller is a hook the adopter chose to install. In `_merge_prove_head`, after the author-reads advisory, when the change's rows hold any `secret-event`, it prints:

> gatedloop: merge — N secret event(s) recorded: R redaction(s), F flagged read(s) [names: A, B] (advisory)

The names are sorted, unique and joined with `, `. The line goes to stdout, like the author-reads advisory before it, under any mode.

That is never a problem.

**D8. Ledger fields.**
- `hits` (list) goes on `secret-scan` rows. Each entry is `{detector, name, where, line}`, with `name` null for a pattern hit; `allowed` is omitted, because a row lists only refusing hits.
- `secret` and `tool` go on `secret-event` rows.
- Both events join `NON_GATE_EVENTS`.
- The three fields go after `preflight` and before `v`, in `LEDGER_ROW_FIELDS` and in `tests/_ledger_fields.py`. `tests/test_cited_defects.py` pins the order of `v`, `disputes` and `cites` last.
- The existing fields `outcome` and `detail` are reused for the kind and the place.
- The row version stays 1.

**D9. The halt cause `secret-exposure`.** It is added to `HALT_CAUSES` after `budget` and before `other`, and the `escalation-record` spec's closed set grows to eight. The implementer halts with it in two cases:
- the commit gate refused on the secret scan;
- under `loop.secret-scan: refuse` only, it has read a live credential value in one file's content (as opposed to a `[REDACTED:…]` placeholder). The read rule, which the prompts state inline (an adopter's repository holds neither this design nor the patterns file), is three points and a closing sentence: (1) it applies only when `gates secrets mode` prints `refuse`; the agent runs it once at the start of a run, and if it exits non-zero, the agent halts with cause `environment` and the command's message as `--detail`. (2) The trigger is one named file's content (a Read, or a Bash or Grep that printed lines of that one file only) showing one of these literal prefixes: `AKIA`, `ASIA`, `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`, `github_pat_`, `glpat-`, `xoxa-`, `xoxb-`, `xoxp-`, `xoxo-`, `xoxs-`, `xoxr-`, `sk-ant-`, `sk-proj-`, `sk-svcacct-`, `sk-admin-`, `AIza`, `sk_live_`, `rk_live_`, `PRIVATE KEY-----`. (3) The agent then runs `gates secrets check --file <path>`: it halts only if a hit line not marked `allowed` is printed, and `--detail` is `read <NAME or detector> via <tool>` from the first such line, followed by ` (+N more)` when more were printed. If it exits 1 printing no hit line (`gatedloop: secret scan cannot run — …` or `gatedloop: secrets check — cannot read <path>`), the scan did not run: the agent halts with cause `environment` and that message as `--detail`. So a prefix inside a longer word, or a bare prefix with no credential after it, halts nothing, because the shim's patterns decide, and a pattern-shaped value in a file an `allow` glob covers is printed as `allowed` and does not count. Closing sentence: no other tool output triggers the rule — not output that holds lines from more than one file, not the output of a `gates` command, not a loaded skill or agent prompt — and nothing else halts: a plain password, an unrecognised string or a public certificate does not. Under `skip`, the default, a read changes nothing, as the proposal says: the key is opt-in. The refuse-only rule lives in the prompts (`tdd-implementer` and `tdd-apply`, both of which halt on it, and each of which writes the three points and the closing sentence out in full); `gates halt record secret-exposure` accepts the cause under any mode and never reads `loop.secret-scan`. *Maintainer decision (2026-12-04): this is the rule; reading a live credential halts only under `refuse`, and allow-covered fixtures do not count.* *Maintainer decision (2026-12-04): a halt on a credential prefix in any tool output that is not one file's content (the former point (4)) is deferred out of this change to `docs/candidates.md`, "Halt on a credential prefix in any tool output". The earlier option (a) answer for that point (gate output exempt, multi-file output under point (4)) is moot.*

For a read with no refusal, the `--detail` is `read <NAME or detector> via <tool>`, never the value; the hit-based form below applies only to a refusal. A read runs every step below too: step 1 is harmless with nothing staged, step 3 commits only the halt row (there is no `secret-scan` row), and step 4 still discards the task's uncommitted work, because the tool output may have been written to a file.

For those two, the procedure is an exact sequence, because the refused value is staged and §3's `git checkout -- .` alone would leave it in the index and drop the uncommitted refusal row:
1. `git reset -q`: unstage everything, so the index is `HEAD` again.
2. `gates halt record secret-exposure --task <N.M> --detail "<detector or NAME> at <where>:<line>"`, never with the value. For a refusal, the detail names the first refusing hit as `<detector or NAME> at <where>:<line>`, followed by ` (+N more)` when more hits refused, here and in every `secret-exposure` halt.
3. `git add .gatedloop/runs/<change>.jsonl` and commit it alone. That ledger-grade commit carries the refusal row and the halt row. If the scan refuses it (the ledger itself carried the value), skip step 4: discard nothing, because §3's `git checkout -- .` would revert the ledger and lose both rows. Report the refusal verbatim with the tree as it stands; cleaning it is a human's.
4. Discard the rest of the task's uncommitted work as §3 says (`gates task changed`, then `git checkout -- .`), then remove the files this task created and never committed. `gates task changed` prints `<status>\t<path>` lines, and an untracked path's status is `?`. Only when it exits 0, take the paths of its `?` lines (`gates task changed | awk -F'\t' '$1=="?"{print $2}'`) and, when there is at least one, run `git clean -fq -- <those paths>`. When it exits non-zero or lists no `?` line, remove nothing more and say so in the report. The tree then holds no value the task wrote.
5. Report.

An input refusal (`gatedloop: secret scan cannot run — …`) is not `secret-exposure`: no value was found. Its cause is `environment`, with the message verbatim as `--detail`. Every commit is refused while the input is unusable, so the implementer's sequence is:
1. `git reset -q`.
2. Discard as in step 4 above.
3. `gates halt record environment --task <N.M> --detail "<message>"`.
4. Commit nothing; report, saying the halt row is uncommitted because every commit is refused.

This is the one exception to `tdd-implementer`'s "Record the halt before you report it" step 2, which otherwise commits the row.

A refusal at `gates merge` is different: the value is in the branch's committed history, nothing is staged and no task is in flight. The implementer never sees one, because it stops before the merge. The merge's own `secret-scan` row already records the hits. Rewriting the branch history and rotating the value are a human's. The two runners of `gates merge` act as follows:
- **`merge-runner`**, on exit 1 at step 1, and on a failed push at any step whose output holds `gatedloop: secret scan refused (push):` (the pull-request-mode step 2 push, exit 2, which publishes the branch's commits one by one and so is refused by a value added and removed inside the branch although step 1 passed; or the local-mode step 6 push, exit 6, which publishes only the squash and archive commits, whose staged content the commit check already scanned, so it is refused only by a hit in one of those commits' messages, by which point they are committed locally), and on exit 3 to 6 whose output holds `gatedloop: secret scan refused (commit):` (a merge commit refused by the commit check, see D6, the target unchanged), always passing `--change <change>` as its §4 does:
  - output holding `gatedloop: secret scan refused (merge):`, `gatedloop: secret scan refused (push):` or `gatedloop: secret scan refused (commit):` → `gates halt record secret-exposure --change <change> --detail "<detector or NAME> at <where>:<line>"`, the detail naming the first refusing hit plus ` (+N more)` as above, committed alone as §4 says (the ledger row holds no value, so the commit scan accepts it);
  - output holding `gatedloop: secret scan cannot run — `, at any merge exit → `gates halt record environment --change <change> --detail "<message>"`, left uncommitted, because every commit is refused. §4 gains this as its one exception.
  - Its halt-cause sentence and its final report's `cause` enum gain `secret-exposure` alongside `other` and `environment`.
- **The `tdd-apply` merge step** runs with a human present and records no halt today; it keeps that. On any of the four lines (`refused (merge):`, `refused (push):`, `refused (commit):`, `cannot run — `) it reports the output as-is, as it already does, and adds that the value must not be retried around and that history and rotation are the human's. It records no halt row: the human decides.

It must never retry around the scan: no splitting, encoding or rewording of a value, and no `allow` edit. The value has already reached the model, so only a human can decide on rotation. `gates stats --outcomes` counts the new cause with no other change, because it iterates over `HALT_CAUSES`.

**D10. Deny rules, offered at onboarding.** `/gatedloop:gates-init` step 9 gains a second question, asked whatever the first answer was: "Deny the agent reads of `.env` files, environment dumps and remote shells?" This is the one exception to the command's guardrail that permission rules go only to `.claude/settings.local.json` (its design D4): allow and ask rules still go there only. *Maintainer decision (2026-12-04): the deny rules go to the shared, committed `.claude/settings.json`.* The question is the `credential-deny-rules` adoption item, so step 9 records the answer as step 6 does for `test-conventions`: `gates adoption record credential-deny-rules adopted` after the merge on yes, `gates adoption record credential-deny-rules declined` on no, so step 11's `/gatedloop:upgrade` walk does not ask it again.

On yes, it merges this `permissions.deny` list into **`.claude/settings.json`**, the shared file:

```
Read(./.env)  Read(./.env.*)  Read(./**/.env)  Read(./**/.env.*)  Read(//proc/*/environ)
Bash(env)  Bash(printenv *)  Bash(ssh *)  Bash(scp *)  Bash(sftp *)
```

The rules go in the shared file and not in `settings.local.json`, because a deny narrows the permission surface. Step 9's reason for keeping allow rules personal (a plugin must not broaden a repository's surface for everyone) is about broadening, and the teammate whose lane reads `.env` is exactly who this protects. Deny also wins at any level, so a personal allow cannot undo it.

The command shows the list before writing it, merges it with existing content, and on no writes nothing. `Bash(env)` is exact, so `env FOO=1 cmd` still runs. The step says plainly that `Read` rules do not stop a script from reading the file.

`adoption/catalog.json` gains two entries:
- `secret-scan`: the key, through the `manifest-key` detector and action;
- `credential-deny-rules`: a new detector kind, `file-lacks` (`path`, `text`), on `.claude/settings.json` for `Read(./.env)`, `applies_when` null, and an `onboarding-step` action, "/gatedloop:gates-init step 9, the credential deny rules". The existing `file-contains` kind means the reverse (acted unless the file holds the text, merge-lane-friction D5: the text marks an old state to remove). `file-lacks` is acted when the file holds the text; an absent file holds nothing, so it is not acted. It joins `ADOPTION_DETECTOR_KINDS`, `adoption_detector_acted` and the facts collector, which reads the file for it as it does for `file-contains`.

Both have `since` `0.14.0`.

**D11. SETUP: the classifier example, and layer 3.**

- The classifier adapter's `key()` reads `os.environ` only, and exits naming the variable when it is unset. The `.env` fallback and the "Keep `.env` in `.gitignore`" line go. The prose says the key reaches the adapter from a secret-manager reference at launch, or not at all when a credential-injecting proxy adds it.
- A new section, "Keeping credentials out of the loop", covers:
  - what `loop.secret-scan` guarantees and what it does not (the D3/D4 limits, and the Non-Goals above);
  - the fingerprint file's format, and how to write it without the value touching the repository (the digest one-liner `printf %s "$VALUE" | shasum -a 256 | cut -d' ' -f1`, run in a terminal outside the agent session, prints the 64-hex digest, which the adopter pastes as one `{"name": "<NAME>", "sha256": "<digest>"}` entry into the file, shown whole with its `{"version": 1, "entries": [...]}` wrapper; or the companion plugin writes it), and `chmod 600` on the file;
  - secret-manager references on disk in place of values;
  - a proxy that injects credentials outside the sandbox (`sandbox.network.httpProxyPort` / `socksProxyPort`), with an outbound allowlist (`allowedDomains`; `strictAllowlist` only from user or managed settings);
  - scoped, short-lived credentials per environment, and canary tokens;
  - the deny rules from D10;
  - a full scanner, if wanted, belonging in `ci` (D1);
  - the git `pre-commit` layer, required under `refuse` (D6), because `gate-commit.sh` can time out open and the git layer cannot, and the git `pre-push` layer, which the push scan runs in;
  - the plan pull-request body check in `/gatedloop:propose`.

  AUTOMATION.md's "What holds where: enforcement per layer and host" section carries the requirement and the push scan in one sentence each.
- `docs/status.md` gains a sharp-edge entry, "Secrets — *shipped limitation*", saying what gatedloop does and does not protect. Its exercised table gets a "not yet" row.

**D12. Prompt changes.**
- `agents/tdd-implementer.md`: halt-table rows and the D9 sequences, with the exceptions in "Record the halt before you report it".
- `agents/merge-runner.md`: the D9 merge-refusal notes on §2's exit-1 row, the §4 exception, and `secret-exposure` in its cause sentence and report enum.
- `commands/propose.md`: step 7's plan pull-request body check (D6).
- `skills/tdd-apply/SKILL.md`: one sentence in its Guardrails list, followed by D9's read rule (its three points and closing sentence) written out in full, and one sentence in its merge step (D9).
- `agents/test-author.md`: one sentence, under every mode (the author has no way to learn the mode, and building fakes from parts costs nothing): never write a literal that a credential pattern matches; build a fake credential from parts at run time instead. Check each held file with `gates secrets check --file <held path>`: if it prints any hit line, `allowed` ones included, build the value from parts again, until it prints none (an `allow` glob is judged at commit by the placed path, never by the held one). If it exits 1 printing no hit line, the check did not run and the file is not clean: stop and report the message verbatim.

None of these names a stack command.

**D13. This change's own tests hold no credential-shaped literal.** This repository is public, and a forge's push-side secret scanning may block or flag a literal token. So every credential-shaped value in `tests/` (each pattern's positive line, the tokens, the key ids, the private-key header) is built from parts at run time, for example `"gh" + "p_" + "a" * 36`, and never appears whole in a source file. The fixtures' fingerprint digests are computed in the test from those built values.

## Interactions

- **`checkable-disputes`** is the last change to append `LEDGER_ROW_FIELDS` (after `v`). This change inserts before `v`. A change in flight that also inserts before `v` conflicts textually in the tuple: keep both, in merge order.
- **`review-provenance`** and **`author-read-provenance`** added advisory blocks to `_merge_prove_head`. D7's advisory goes after the author-reads block, and D6's refusal goes after the ledger-row commit and the plan-approval check, before the marker checks.
- **`approved-tests`** and **`prompt-evals`** touch `agents/test-author.md` and `skills/tdd-apply/SKILL.md`. This change adds a sentence to `agents/test-author.md`, and a bullet with the read rule under it plus a merge-step sentence to `skills/tdd-apply/SKILL.md`; it rewrites nothing in either.

## Risks / Trade-offs

- [A pattern hit on a fake fixture stalls an unattended lane] → The patterns are narrow vendor prefixes. The test author is told not to write such literals (D12). `allow` takes fixture paths. The halt names the detector and path, so a human can decide in one look.
- [A low-entropy value's digest can be brute-forced from the fingerprint file] → The file is local, outside git, and SETUP says to make it `0600`. Values worth protecting are long and random, and short values (under 8 characters) are not matched anyway.
- [An agent edits `allow` to pass its own commit] → The manifest diff is in the change and in review. Known-value hits are never allowed.
- [The `PreToolUse` hook times out on a huge staged diff and fails open] → The git `pre-commit` layer runs the same check with no timeout, and `refuse` requires it (D6).
- [The halt row's own commit is refused because the detail carries a value] → The prompt forbids putting the value in the detail. If it happens anyway, the commit refuses, which is the right outcome, and a human clears it.
- [The push scan holds only where the git `pre-push` hook is installed] → `refuse` requires the pre-commit hook only (the maintainer's answer 4); a project that declined the pre-push hook gets no push scan. SETUP says to install both under `refuse`.
- [A first push to a remote with no remote-tracking ref scans the whole history, including commits from before opt-in] → It refuses with the hits named; a human decides. Later pushes scan only what no remote-tracking ref holds.

## Migration Plan

None. The key defaults to `skip`, and nothing scans until an adopter opts in. Old ledgers have no `secret-scan` or `secret-event` rows. Task 1.4 checks that the previous release's shim tolerates both. Rollback is reverting the change.
