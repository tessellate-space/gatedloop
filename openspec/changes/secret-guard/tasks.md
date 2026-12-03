# Tasks

## 1. The scan, in the shim

- [ ] 1.1 In `bin/gates`, add `secret-scan` to `LOOP_KEYS` and validate it as design D2 says: a scalar `refuse` or `skip`, or a mapping whose keys are `mode` (`refuse` or `skip`, default `skip`), `fingerprints` (a string) and `allow` (a list of strings). Reject a `fingerprints` path that lies inside the repository and is not ignored (`git check-ignore -q`), naming the path. Add `_secret_scan_settings(m, root)`, which returns `{mode, fingerprints, allow}`: `fingerprints` resolved (`~` expanded, a relative path joined to the repository root) or `None`, and `allow` defaulting to `[]`. Add the key to `schema/gates.schema.json`. Verify in a new `tests/test_secret_scan_key.py`, with PyYAML and with `_mini_yaml` forced, that `gates validate` accepts the scalar and mapping forms. It rejects each of the following, naming what the spec's "The secret scan is opt-in" requirement names: `secret-scan: on`, an unknown mapping key, a non-list `allow`, and a tracked `fingerprints` path. It accepts an ignored one. `_secret_scan_settings` returns `skip` for an absent key [oracle: unit]
- [ ] 1.2 Add `rules/secret-patterns.json` with the eleven patterns of design D3, in that order, as `{"version": 1, "patterns": [{"id", "regex", "description"}]}`. In `bin/gates`, add `SECRET_PATTERNS_FILE` (shim-relative, like `PLAN_TIER_DIMENSIONS_FILE`) and `_secret_scan(m, root, sources)`, which takes `(where, text)` pairs and returns hits `{detector, name, where, line, allowed}` by design D3–D5:
  - at most one pattern hit per line, the first pattern in file order;
  - known-value hits from the fingerprint file, on the D4 candidates of 8 or more characters, never allowed;
  - `allow` globs, matched with `_matches`, applying only to pattern hits, and never to a `where` under `.gatedloop/runs/`, to `commit <sha12>`, to `acceptance brief`, to `pull-request body` or to `secret name`, even under `allow: ["**"]` (tested for each).

  An unreadable or invalid pattern file, or a declared fingerprint file that is missing, unreadable, not JSON, of another version, or holding a malformed entry, raises a new `_SecretScanInputError(message)` naming the file and the first problem, never its content (design D5). Verify in a new `tests/test_secret_scan_detectors.py`:
  - one positive and one negative line per pattern;
  - the `url-credentials` placeholder case (`${DB_PASSWORD}`);
  - first-pattern-wins on a line matching two;
  - the known-value scenarios from the spec (`export API_KEY=…`, the URL, `"…"` in quotes, `key: …`), and a 7-character value not matched;
  - an allowed pattern hit (`allowed: true`), and an allowed path never covering a known value or a `.gatedloop/runs/` path;
  - each fingerprint-file error, with the test asserting that the error text does not contain a planted value from the file;
  - every hit, rendered as text, not containing the matched text.

  Every credential-shaped value in this task's tests, and in tasks 1.3 to 1.6, is built from parts at run time and never written whole in a source file (design D13).

  [oracle: unit]
- [ ] 1.3 In `bin/gates`, add `gates secrets check [--staged | --change <name> | --file <path>]` (design D5, D6), defaulting to `--staged`:
  - `--staged` builds its sources from the added lines of `git diff --cached --no-color --no-ext-diff --unified=0` against `HEAD`, or against the empty tree on an unborn branch, with each path from the `+++ b/` header and each line number from the hunk header.
  - `--change` builds them from `git diff <merge-base>..refs/heads/<change>` on the same rules, with the merge base taken against `_resolve_merge_target`, plus each commit message in `git log <merge-base>..refs/heads/<change>` as `commit <sha12>`.
  - `--file` uses the file's lines.

  It prints one line per hit as `  <where>:<line> <detector>[ (<name>)]`, with allowed hits suffixed ` allowed`, then `N binary file(s) not scanned` when N > 0. It writes no row. It exits 0 when clean or when every hit is allowed, 1 on a non-allowed hit or on `_SecretScanInputError` (printing its message), and 2 when more than one of `--staged`, `--change` and `--file` is given, whatever `loop.secret-scan` says. It exits 1 without scanning, with the design D6 message, when `--change` names no branch, when no integration target or merge base resolves, and when `--file` is missing or unreadable. Register it in argparse, then regenerate `tests/contract.json` (`python3 tests/test_contract.py --write`) and `tests/parser-structure.json` (`python3 tests/test_parser_characterization.py --write`).

  Verify in a new `tests/test_secrets_check.py`:
  - no flag behaving as `--staged`, on a staged GitHub token naming the right path and line;
  - only allowed hits exiting 0;
  - an unborn branch;
  - a staged binary file printing `1 binary file(s) not scanned`;
  - `--change` finding a token in a commit message and in a file added two commits back;
  - `--file` under `skip` (the spec's "Checking a file before publishing it");
  - exit 2 on `--staged --file x`;
  - exit 1 with the D6 message for `--change nosuch` and for a missing `--file`;
  - no ledger row written.

  [oracle: unit]
- [ ] 1.4 In `bin/gates`'s `_check_commit_verdict`, under `refuse` only, run the staged scan before grading (design D6). On any hit that is not allowed, print the D5 header `gatedloop: secret scan refused (commit):`, the hits and the D5 remedy to stderr and return `(1, None)`, whatever the grade. On `_SecretScanInputError`, print `gatedloop: secret scan cannot run — <its message>` and return `(1, None)`, writing no row. The tests assert both headers. Print allowed hits on stderr and go on. On a refusal on a hit, append `{gate: "secret-scan", change, outcome: "refused", detail: "commit", hits}`, with `hits` holding only the non-allowed hits, through `_append_ledger_row` when `_resolve_change_name(root, None)` names a change. Add `secret-scan` and `secret-event` to `NON_GATE_EVENTS`. Add `hits`, `secret` and `tool` to `LEDGER_ROW_FIELDS` after `preflight` and before `v`, and the same three to `LEDGER_FIELDS` in `tests/_ledger_fields.py` (design D8). Regenerate `tests/contract.json` (`python3 tests/test_contract.py --write`); its `ledger_fields` gains the three fields.

  Verify in a new `tests/test_secret_scan_commit.py`:
  - the spec's "Off by default" case (same verdict token, no secret output);
  - a marker-grade, a planning-grade and a ledger-grade commit each refused under `refuse`;
  - an allowed fixture hit not refused;
  - a declared, missing fingerprint file refusing, with no row written;
  - the refusal row's `hits` naming the detector, path and line, with the row containing no matched text;
  - no row off a change branch;
  - through `hooks/gate-commit.sh` with a hook payload, the commit denied (exit 2);
  - through the installed git `pre-commit` hook in an agent session (`CLAUDECODE` set), a `git commit` run as a subprocess refused.

  Then check that the previous release's shim (`git show v0.13.0:bin/gates`) runs `gates stats`, `gates stats --outcomes` and `gates tests show` on a ledger holding a `secret-scan` row and a `secret-event` row without error, and record the result in the commit message. If it errors, HALT `weak-spec` quoting the error [oracle: unit rewrites: tests/_ledger_fields.py]
- [ ] 1.5 In `bin/gates`'s `_merge_prove_head`, under `refuse`, run the change scan of task 1.3's `--change` sources right after `_plan_approval_refusal` and before `stores = _marker_stores(...)` (design D6). On a non-allowed hit, append a `secret-scan` row with `detail: "merge"` and only the non-allowed hits, to the lane holding the branch (`_worktree_holding(root, change)`) or else to `root`, and raise `_MergeHalt(1, …)` at once whose message starts with the D5 header `gatedloop: secret scan refused (merge):`, then the hits and the D5 remedy; never add it to `problems`. Every merge refusal on hits in this task uses that header, and the tests assert it. On `_SecretScanInputError`, raise `_MergeHalt(1, <its message>)` with no row. At the end of `_merge_prove_head`, under `refuse`, scan each acceptance brief it renders as `acceptance brief` before printing any line of it; on a hit write the same `detail: "merge"` row and raise `_MergeHalt(1, …)`, printing no title. In `_merge_pr_steps`, render the acceptance brief, or the fallback body, right after step 1 and before the step 2 push, scan it as `pull-request body` under `refuse`, and on a hit write the same `detail: "merge"` row and raise `_MergeHalt(1, …)`. Pass the already-rendered body to step 4. Verify in a new `tests/test_merge_secret_scan.py`:
  - local mode: a token in a file the change adds stops at step 1, with the target unchanged;
  - local mode: a token in a commit message stops at step 1, naming `commit <sha12>`;
  - pull-request mode, with a stubbed `gh` and a bare remote: an AWS access key id planted in a `#### Scenario:` title of the change's spec (which `_render_acceptance_brief` renders), with the fixture manifest declaring `allow: ["openspec/changes/**"]` so the change scan reports that line as allowed and passes, stops at step 1 naming `acceptance brief` (which `allow` never covers), with no push to the remote, no `gh` call, a `detail: merge` row, and the key absent from the merge's stdout and stderr;
  - the pull-request body scan, in-process: with `_render_acceptance_brief` patched to return a clean brief on step 1's calls and one holding a built key on `_merge_pr_steps`' call, the merge stops naming `pull-request body` before the step 2 push, with `_open_or_update_pr` never called and the key absent from stdout and stderr;
  - a clean change under `refuse` merging exactly as under `skip`;
  - the `secret-scan` row written with `detail: merge`.

  [oracle: unit]
- [ ] 1.6 In `bin/gates`, add `gates secrets record --kind redaction|flagged-read --name <NAME> --tool <tool> [--task N.M]` (design D7). It appends `{gate: "secret-event", change, task, outcome: <kind>, secret, tool}` to the current change's ledger under any mode. It refuses with exit 1 and no row:
  - a name not matching `^[A-Za-z][A-Za-z0-9_.:-]{0,63}$`;
  - a tool not matching `^[A-Za-z][A-Za-z0-9_]{0,127}$`;
  - a name that `_secret_scan` flags (patterns, and the fingerprint file when one is declared), scanned as the single source `("secret name", <name>)`, which `allow` never covers, so any hit refuses, with a message that does not repeat the name;
  - a `_SecretScanInputError`, printing its message.

  Off a change branch it writes nothing, says so on stderr and exits 0. In `_merge_prove_head`, after the author-reads advisory, print `gatedloop: merge — N secret event(s) recorded: R redaction(s), F flagged read(s) [names: <sorted unique names, comma-separated>] (advisory)` when the change's rows hold any `secret-event`, and never add a problem. Register it in argparse, then regenerate `tests/contract.json` and `tests/parser-structure.json`. Verify in a new `tests/test_secrets_record.py`:
  - the spec's three scenarios;
  - each invalid `--name` and `--tool` shape;
  - a name matching a fingerprint digest refused;
  - a pattern-shaped name refused under `allow: ["**"]`;
  - off a change branch: no row, exit 0;
  - no advisory line with zero events.

  [oracle: unit]
- [ ] 1.7 In `bin/gates`, add `secret-exposure` to `HALT_CAUSES` after `budget` and before `other` (design D9). Update the `CAUSES` tuple in `tests/test_outcomes.py` to match, and regenerate `tests/parser-structure.json` (`python3 tests/test_parser_characterization.py --write`), whose `gates halt record` help text lists the causes. Verify in a new `tests/test_halt_secret_exposure.py` that `gates halt record secret-exposure --task 1.1 --detail "github-token at src/x.py:3"` writes a halt row with that cause, that `gates stats --outcomes` counts it under `secret-exposure`, and that an unknown cause's refusal lists `secret-exposure` among the accepted set [oracle: unit rewrites: tests/test_outcomes.py]

## 2. Adoption

- [ ] 2.1 Add two `adoption/catalog.json` entries, both with `since` `0.14.0` (design D10).
  - `secret-scan`:
    - a `what` naming the commit and merge refusals, the fingerprint file and the `secret-scan` row;
    - the question "Refuse commits and merges that carry a recognisable credential?";
    - options: declined ("Leave `loop.secret-scan` unset: the default, `skip`, applies and nothing is scanned (Recommended)"), adopted `refuse`, and adopted `skip`;
    - `detector` and `action` both `{"kind": "manifest-key", "key": "loop.secret-scan"}`, `applies_when` null.
  - `credential-deny-rules`:
    - a `what` naming the deny list and that it narrows, never broadens;
    - the question "Deny the agent reads of `.env` files, environment dumps and remote shells?";
    - options: adopted ("Add the deny rules through onboarding (Recommended)") and declined;
    - `detector` `{"kind": "file-lacks", "path": ".claude/settings.json", "text": "Read(./.env)"}`, `applies_when` null;
    - `action` `{"kind": "onboarding-step", "step": "/gatedloop:gates-init step 9, the credential deny rules"}`.

  In `bin/gates`, add the detector kind `file-lacks` (`path`, `text`) to `ADOPTION_DETECTOR_KINDS`, to `adoption_detector_acted` (acted when the file holds the text; an absent file is not acted) and to the facts collector, which reads the file for it as for `file-contains` (design D10). Verify in a new `tests/test_adoption_secret_guard.py` that `file-lacks` is not acted for an absent file or one without the text and is acted for one holding it, that it pins both entries' ids, since, option values and kinds, and that `gates adoption status` lists both as undecided with the plugin at 0.14.0 (patching `_installed_plugin_version`, as `tests/test_adoption_author_reads.py` does) for a fixture project with neither the key nor the rule [oracle: unit]

## 3. Prompts

- [ ] 3.1 In `agents/tdd-implementer.md`, add a halt-table row: "the commit gate refused on the secret scan, or you read a live credential value (not a `[REDACTED:…]` placeholder)" → `secret-exposure`. In §5, add the design D9 rule as its five-step sequence: `git reset -q`; `gates halt record secret-exposure --task <N.M> --detail "<detector or NAME> at <where>"` without the value; `git add .gatedloop/runs/<change>.jsonl` and commit it alone (if the scan refuses it, commit nothing more, skip the discard, and report the refusal verbatim with the tree as it stands); otherwise discard the rest of the task's uncommitted work as §3 says, then, only when `gates task changed` exits 0, `git clean -fq --` the paths of its `?` lines (`gates task changed | awk -F'\t' '$1=="?"{print $2}'`), running nothing when there are none and saying so in the report; report. Key the row on the header `gatedloop: secret scan refused (commit):` (design D5). Add the D9 input-refusal rule: on `gatedloop: secret scan cannot run — …`, cause `environment` with the message as `--detail`, the row left uncommitted because every commit is refused. Never split, encode or reword a value, and never edit `loop.secret-scan.allow`, to pass the scan. In `skills/tdd-apply/SKILL.md`, where it lists halts, add this sentence: "On `gatedloop: secret scan refused (commit):`, follow the `secret-exposure` sequence in `agents/tdd-implementer.md` §5; on `gatedloop: secret scan cannot run — …`, halt with cause `environment` and the message as `--detail`, leaving the row uncommitted; never split, encode or reword a value, or edit `loop.secret-scan.allow`, to pass the scan." For a merge refusal (design D9), add one sentence to `skills/tdd-apply/SKILL.md`'s merge step and one row note to `agents/merge-runner.md`'s §2 exit-1 row: when the step 1 output holds `gatedloop: secret scan refused (merge):`, record `gates halt record secret-exposure --detail "<detector or NAME> at <where>"` with no `--task` instead of cause `other`, report the refusal verbatim and stop; never rewrite history or edit `allow`. In both places also: when the step 1 output holds `gatedloop: secret scan cannot run — `, record `gates halt record environment --detail "<the message>"` with no `--task`, leave that row uncommitted (every commit is refused), report the message verbatim and stop. In `agents/merge-runner.md`, extend the halt-cause sentence ("`<cause>` is `other` or `environment`") to `other`, `environment` or `secret-exposure`, and the final report's `cause` enum to `null | "other" | "environment" | "secret-exposure"`. In `agents/test-author.md`, add one sentence (design D12): under `loop.secret-scan: refuse`, never write a literal that a credential pattern matches; build a fake credential from parts, or use a path the project's `allow` covers. `gates secrets check --file <path>` says whether a held file would be refused. Verify by re-reading against `stack-agnostic-prompts` and the convention review [oracle: none]
- [ ] 3.2 In `commands/gates-init.md` step 9, add the design D10 credential deny-rules question. Ask it with AskUserQuestion whatever the first answer was. On yes, show the list, merge it into `.claude/settings.json`'s `permissions.deny`, keeping every existing rule and adding none twice, and say that `Read` rules do not stop a script from reading the file. On no, write nothing. Give the reason it goes in the shared file. Verify by re-reading against the spec's "Onboarding offers credential deny rules" and the convention review [oracle: none]

## 4. Docs

- [ ] 4.1 In SETUP.md:
  - Fix the classifier adapter example (design D11): `key()` reads `os.environ` only and exits naming the variable. Remove the `.env` fallback, the "from the environment, else a gitignored .env" comment and the "Keep `.env` in `.gitignore`" sentence. Change the lead-in so it says the key arrives from a secret-manager reference at launch, or not at all behind a credential-injecting proxy.
  - Add a "Keeping credentials out of the loop" section covering every item design D11 lists:
    - `loop.secret-scan` and its three keys;
    - the pattern ids;
    - the fingerprint file's format, and the outside-the-session one-liner;
    - the matching rules and their limits;
    - `gates secrets check` and `gates secrets record`;
    - the `secret-scan` and `secret-event` rows;
    - the `secret-exposure` halt;
    - the deny rules;
    - secret-manager references;
    - a credential-injecting proxy with `sandbox.network.httpProxyPort`/`socksProxyPort` and `allowedDomains` (noting that `strictAllowlist` works only from user or managed settings);
    - short-lived credentials and canary tokens;
    - a full scanner belonging in `ci`.
  - Add `secret-exposure` to the halt-cause list in "What still stops it, on purpose".

  In README.md, add a paragraph beside the `loop.review` paragraph naming the opt-in scan, where it refuses and the new halt cause, and add `gates secrets` to the command list. In AUTOMATION.md, add the commit-check refusal and the merge step 1 refusal to the enforcement description. Note that `gate-commit.sh` can time out open while the git `pre-commit` layer cannot, so `refuse` wants the git layer installed. Verify `python3 scripts/release docs` reports no gap [oracle: none]
- [ ] 4.2 In `docs/status.md`:
  - Add an exercised-table row for the secret scan (`loop.secret-scan`, `gates secrets`) as "not yet", covered by the `unittest` suite only.
  - Add a sharp edge, "Secrets — *shipped limitation*", saying in plain words what is and is not protected:
    - recognisable credentials are kept out of commits, merges and the pull-request body;
    - masking the model's context and flagging reads belong to a separate plugin;
    - telemetry is not covered;
    - a split or encoded value passes;
    - a credential used without being seen is not caught;
    - pushes outside `gates merge` are not scanned;
    - only a value that is never inside the sandbox is safe.

  In `docs/candidates.md`, add "Scan every push and the preflight snapshot for secrets", with the design's Non-Goals as the reason for waiting [oracle: none]
