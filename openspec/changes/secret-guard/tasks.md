# Tasks

## 1. The scan, in the shim

- [ ] 1.1 In `bin/gates`, add `secret-scan` to `LOOP_KEYS` and validate it as design D2 says: a scalar `refuse` or `skip`, or a mapping whose keys are `mode` (`refuse` or `skip`, default `skip`), `fingerprints` (a string) and `allow` (a list of strings). Reject a `fingerprints` path that lies inside the repository and is not ignored, naming the path: the resolved path is inside when it lies under the main worktree's root or the current worktree's root, and is checked with `git -C <that root> check-ignore -q <path relative to that root>` (design D2). Add `_SecretScanInputError(message)`, an exception carrying its message (design D5). Add `_secret_scan_settings(m, root)`, which returns `{mode, fingerprints, allow}`: `fingerprints` resolved (`~` expanded, a relative path joined to the main worktree's root, the parent of `git rev-parse --path-format=absolute --git-common-dir`, design D2) or `None`, and `allow` defaulting to `[]`; on a value the shape checks reject it raises `_SecretScanInputError` with `gates validate`'s message for it (design D2). Add the key to `schema/gates.schema.json`. Verify in a new `tests/test_secret_scan_key.py`, with PyYAML and with `_mini_yaml` forced, that `gates validate` accepts the scalar and mapping forms. It rejects each of the following, naming what the spec's "The scan's settings are validated" requirement names: `secret-scan: on`, an unknown mapping key, a non-list `allow`, and a tracked `fingerprints` path. It accepts an ignored one. `_secret_scan_settings` returns `skip` for an absent key, raises `_SecretScanInputError` for `secret-scan: on` and for a string `allow`, and, run from a linked worktree, resolves a relative `fingerprints` path to the main checkout's file; `gates validate` run in a linked worktree accepts an ignored relative `fingerprints` path held by the main checkout [oracle: unit]
- [ ] 1.2 Add `rules/secret-patterns.json` with the eleven patterns of design D3, in that order, as `{"version": 1, "patterns": [{"id", "regex", "description"}]}`, each `description` naming exactly the literal prefixes of design D3's third column (none for `url-credentials`). In `bin/gates`, add `SECRET_PATTERNS_FILE` (shim-relative, like `PLAN_TIER_DIMENSIONS_FILE`) and `_secret_scan(m, root, sources)`, which takes `(where, lines)` sources, `lines` being `(line_no, text)` pairs (design D5: new-side hunk numbers for a diff, from 1 otherwise), and returns hits `{detector, name, where, line, allowed}` by design D3–D5:
  - at most one pattern hit per line, the first pattern in file order;
  - known-value hits from the fingerprint file, on the D4 candidates of 8 or more characters, never allowed, at most one per `(where, line, name)` (design D4);
  - hits in the design D5 order: sources as given, then line number, and within a line the pattern hit before the known-value hits, in token order;
  - `allow` globs, matched with `_matches`, applying only to pattern hits, and never to a `where` under `.gatedloop/runs/`, to `commit <sha12>`, to `acceptance brief`, to `pull-request body` or to `secret name`, even under `allow: ["**"]` (tested for each).

  A pattern file that is invalid by design D3's list (missing or unreadable, not JSON, `version` other than 1, `patterns` not a list, an entry not `{id, regex, description}` strings, or a `regex` that `re.compile` rejects), or a declared fingerprint file that is missing, unreadable, not JSON, of another version, or holding a malformed entry, raises `_SecretScanInputError` (task 1.1) naming the file and the first problem, never its content (design D5). Verify in a new `tests/test_secret_scan_detectors.py`:
  - one positive and one negative line per pattern;
  - the `url-credentials` placeholder case (`${DB_PASSWORD}`);
  - first-pattern-wins on a line matching two;
  - the known-value scenarios from the spec (`export API_KEY=…`, the URL, `"…"` in quotes, `key: …`), and a 7-character value not matched;
  - `export API_KEY=<value>` giving exactly one `known-value` hit;
  - the order: a source with a known value on line 2 and a pattern on line 1, and a line holding both, returned pattern-first;
  - an allowed pattern hit (`allowed: true`), and an allowed path never covering a known value or a `.gatedloop/runs/` path;
  - a pattern file, through a patched `SECRET_PATTERNS_FILE`, with a `regex` that does not compile, raising `_SecretScanInputError` naming the file;
  - each fingerprint-file error, with the test asserting that the error text does not contain a planted value from the file;
  - `json.dumps` of every returned hit not containing the matched text.

  Every credential-shaped value in this task's tests, and in tasks 1.3 to 1.6, is built from parts at run time and never written whole in a source file (design D13).

  [oracle: unit]
- [ ] 1.3 In `bin/gates`, add `gates secrets mode`, which prints `refuse` or `skip` (the resolved `loop.secret-scan` mode, `skip` when absent) and exits 0, and exits 1 with no mode printed on an invalid `loop.secret-scan` value, with D2's validation message on stderr (design D6). Add `gates secrets check [--staged | --change <name> | --file <path> | --pr-body <file>]` (design D5, D6), defaulting to `--staged`:
  - `--staged` builds its sources from the added lines, each without its leading `+`, of `git -c core.quotePath=false diff --cached --no-color --no-ext-diff --unified=0` against `HEAD`, or against the empty tree on an unborn branch, with each path from the `+++ b/` header, unquoted and decoded as design D5 says when git still quotes it, and each line number from the hunk header.
  - `--change` builds them from `git diff <merge-base>..refs/heads/<change>` on the same rules, with the merge base taken against `_resolve_merge_target`, plus each commit message in `git log <merge-base>..refs/heads/<change>` as `commit <sha12>`: the raw `%B` (subject on line 1), read per commit with `git log --format=%H%x00%B%x00`, merge commits included (design D5).
  - `--pr-body` reads the file as `--file` does, with every hit's `where` `pull-request body`, which `allow` never covers (design D5).
  - Git output (diffs and commit messages) is read as bytes and decoded as UTF-8 with `errors="replace"` (design D5); the existing `_git` helper decodes strictly, so the scan does not use it for these reads.
  - `--file` reads the file as bytes and decodes it the same way; a file holding a NUL byte is not scanned and counts as one binary file (design D5). It resolves the path; a file is inside the repository when it lies under the current worktree's root (`root`), and any other path, another worktree's included, is outside (design D5); for a file inside the repository, the hit's `where` and the `allow` match both use the repository-relative path, and for a file outside it, the path as given (design D5).

  It prints on stdout the refusing hits under the D5 header `gatedloop: secret scan refused (check):`, one line each as `  <where>:<line> <detector>[ (<name>)]`, with no D5 remedy (design D5), then the allowed hits under `gatedloop: secret scan allowed (check):` as `  <where>:<line> <detector> allowed` (design D5), then `N binary file(s) not scanned` when N > 0. It writes no row. It exits 0 when clean or when every hit is allowed, 1 on a non-allowed hit or on `_SecretScanInputError` (printing `gatedloop: secret scan cannot run — <its message>` on stderr), and 2 when more than one of `--staged`, `--change`, `--file` and `--pr-body` is given, whatever `loop.secret-scan` says. It exits 1 without scanning, with the design D6 message, when `--change` names no branch, when no integration target or merge base resolves, and when the `--file` or `--pr-body` file is missing or unreadable. Register it in argparse. In the same task, add `gates secrets check` and `gates secrets mode` to SETUP.md's "`gates` command reference" section and `gates secrets` to the `gates` shim row of README.md's components table, so `scripts/release docs` (pinned by `tests/test_plan_preflight_show.py`) stays green. Then regenerate `tests/contract.json` (`python3 tests/test_contract.py --write`) and `tests/parser-structure.json` (`python3 tests/test_parser_characterization.py --write`).

  Verify in a new `tests/test_secrets_check.py`:
  - `gates secrets mode` printing `skip` for the absent key, `refuse` for the scalar and for the mapping form, and exiting 1 with no mode printed for `secret-scan: on`;
  - `gates secrets check` under `skip` with a declared, missing fingerprint file exiting 1 with `gatedloop: secret scan cannot run — ` (design D4);
  - no flag behaving as `--staged`, on a staged GitHub token naming the right path and line;
  - a refusing hit and an allowed hit together: stdout holds the refused block, then the allowed block, and no line of the D5 remedy;
  - only allowed hits exiting 0;
  - an unborn branch;
  - a staged binary file printing `1 binary file(s) not scanned`;
  - `--change` finding a token in a commit message and in a file added two commits back;
  - `--file` under `skip` (the spec's "Checking a file before publishing it");
  - an absolute `--file` path to a file under `tests/fixtures/`, with `allow: ["tests/fixtures/**"]`, reporting the hit as `allowed` under its repository-relative path and exiting 0 (the spec's "An absolute path to an allowed fixture");
  - run in a linked worktree, an absolute `--file` path under that worktree's `tests/fixtures/` reported under its path relative to that worktree, and an absolute path into the main checkout reported as given;
  - a staged file whose path is non-ASCII (`é.txt`) and one whose path holds a double quote, each holding a GitHub token, reported under the decoded path, and the quoted one covered by an `allow` glob written with the decoded path;
  - a fingerprinted value that starts an added line (`--staged`), found as a `known-value` hit;
  - a `--file` holding a NUL byte printing `1 binary file(s) not scanned` and exiting 0;
  - a staged text file that is not valid UTF-8 and holds a GitHub token, reported by `--staged` with its path and line, with no traceback;
  - exit 2 on `--staged --file x`;
  - an invalid `loop.secret-scan` value (`secret-scan: on`, a string `allow`): `--staged` and `--file` each exit 1 with `gatedloop: secret scan cannot run — ` and D2's message on stderr (design D2);
  - exit 1 with the D6 message for `--change nosuch` and for a missing `--file`;
  - the spec's "A body file is never allowed": `--pr-body` on a file holding a built GitHub token under `allow: ["**"]` exits 1 naming `pull-request body:<line> github-token`;
  - `--change` on a branch with no common ancestor with the target: exit 1 with `gatedloop: secrets check — no merge base for '<name>' (no common ancestor with <target>)`, nothing scanned;
  - no ledger row written.

  [oracle: unit]
- [ ] 1.4 In `bin/gates`'s `_check_commit_verdict` (and in `hooks/gate-commit.sh`, below), under `refuse` only, first refuse while `_hook_state(root, "pre-commit")` is not `wired`, returning `(1, None)` with `gatedloop: secret scan cannot run — loop.secret-scan: refuse requires the git pre-commit hook (state: <state>); run `gates hook install`` on stderr and no row (design D6); then run the staged scan before grading (design D6). On any hit that is not allowed, print the D5 header `gatedloop: secret scan refused (commit):`, the hits and the D5 remedy to stderr and return `(1, None)`, whatever the grade. On `_SecretScanInputError`, print `gatedloop: secret scan cannot run — <its message>` and return `(1, None)`, writing no row. The tests assert both headers. Print allowed hits on stderr in the D5 allowed block (`gatedloop: secret scan allowed (commit):`, then `  <where>:<line> <detector> allowed` lines), after the remedy when a refusal is printed, and alone otherwise, going on when nothing refuses; the refusal itself lists only refusing hits. On a refusal on a hit, append `{gate: "secret-scan", change, outcome: "refused", detail: "commit", hits}`, with `hits` holding only the non-allowed hits, each as design D8's `{detector, name, where, line}`, through `_append_ledger_row` when `_resolve_change_name(root, None)` names a change. Add `secret-scan` and `secret-event` to `NON_GATE_EVENTS`. Add `hits`, `secret` and `tool` to `LEDGER_ROW_FIELDS` after `preflight` and before `v`, and the same three to `LEDGER_FIELDS` in `tests/_ledger_fields.py` (design D8). Regenerate `tests/contract.json` (`python3 tests/test_contract.py --write`); its `ledger_fields` gains the three fields.

  In `hooks/gate-commit.sh`, make design D6's two edits: on a pass, echo the output to stderr when it holds `gatedloop: secret scan allowed (commit):` (placed before the ledger-grade exit for symmetry only: a ledger-grade commit stages only `.gatedloop/runs/**`, which `allow` never covers, so that path never prints the block; skipping the `unit` echo in that case); on a denial whose output holds `gatedloop: secret scan refused (commit):` or `gatedloop: secret scan cannot run — `, end with `gatedloop: commit denied in '<repo>' — the secret scan refused; see above.` instead of the run-the-gate line, exiting 2.

  Verify in a new `tests/test_secret_scan_commit.py`:
  - the spec's "Off by default" case (same verdict token, no secret output);
  - the spec's "The git pre-commit hook is required": under `refuse` with no git hook installed, a planning-grade and a marker-grade commit each refused with the `cannot run` message naming state `absent` and `gates hook install`, no row written; every other `refuse` test in this file installs the hook first (`gates hook install`), so its outcome is the scan's;
  - a marker-grade, a planning-grade and a ledger-grade commit each refused under `refuse`;
  - an allowed fixture hit not refused;
  - a staged text file that is not valid UTF-8 and holds a GitHub token, refused with the D5 header and no traceback;
  - a declared, missing fingerprint file refusing, with no row written;
  - an invalid `loop.secret-scan` value (`secret-scan: on`, a string `allow`): a marker-grade and a ledger-grade commit each refused with `gatedloop: secret scan cannot run — `, no row written (design D2);
  - the refusal row's `hits` naming the detector, path and line, with the row containing no matched text;
  - no row off a change branch;
  - through `hooks/gate-commit.sh` with a hook payload, the commit denied (exit 2), its stderr ending with the secret-scan denial line and not holding "run the gate named above";
  - through `hooks/gate-commit.sh`, a planning-grade and a marker-grade commit (with a green `ci` marker on the staged tree) with only an allowed hit passing (exit 0) with the allowed block on stderr;
  - through the installed git `pre-commit` hook in an agent session (`CLAUDECODE` set), a `git commit` run as a subprocess refused.

  Then check that the previous release's shim (`git show v0.13.0:bin/gates`) runs `gates stats`, `gates stats --outcomes` and `gates tests show` on a ledger holding a `secret-scan` row and a `secret-event` row without error, and record the result in the commit message. If it errors, HALT `weak-spec` quoting the error [oracle: unit rewrites: tests/_ledger_fields.py]
- [ ] 1.5 In `bin/gates`'s `_merge_prove_head`, under `refuse`, run the change scan of task 1.3's `--change` sources right after `_plan_approval_refusal` and before `stores = _marker_stores(...)` (design D6). On a non-allowed hit, append a `secret-scan` row with `detail: "merge"` and only the non-allowed hits (each as design D8's `{detector, name, where, line}`), to the lane holding the branch (`_worktree_holding(root, change)`) or else to `root`, and raise `_MergeHalt(1, …)` at once whose message starts with the D5 header `gatedloop: secret scan refused (merge):`, then the hits and the D5 remedy; never add it to `problems`. Every merge refusal on hits in this task uses that header, and the tests assert it. On `_SecretScanInputError`, raise `_MergeHalt(1, "gatedloop: secret scan cannot run — <its message>")` with no row. When no integration target or no merge base resolves for the scan, raise `_MergeHalt(1, "gatedloop: secret scan cannot run — no merge base for '<change>' (<reason>)")` with no row (design D6). On a refusal, append the D5 allowed block (`gatedloop: secret scan allowed (merge):` and its lines) to the `_MergeHalt` message after the remedy; with no refusal, print it alone on stderr. At the end of `_merge_prove_head`, under `refuse`, scan each acceptance brief it renders as `acceptance brief` right after rendering it and before the `gatedloop: step 1 — the head is proven …` line, so a refusal prints no line of step 1's acceptance block; on a hit write the same `detail: "merge"` row and raise `_MergeHalt(1, …)`, printing no title. In `_merge_pr_steps`, under `refuse` only, render the acceptance brief, or the fallback body, right after step 1 and before the step 2 push, scan it as `pull-request body`, and on a hit write the same `detail: "merge"` row and raise `_MergeHalt(1, …)`; pass the already-rendered body to step 4. Under `skip`, leave the render at step 4, after the push, as today (design D6). Verify in a new `tests/test_merge_secret_scan.py`:
  - local mode: a token in a file the change adds stops at step 1, with the target unchanged;
  - local mode: a token in a commit message stops at step 1, naming `commit <sha12>`;
  - pull-request mode, with a stubbed `gh` and a bare remote: an AWS access key id planted in a `#### Scenario:` title of the change's spec (which `_render_acceptance_brief` renders; the fixture holds the change branch in a lane worktree, so step 1 renders a brief), with the fixture manifest declaring `allow: ["openspec/changes/**"]` so the change scan reports that line as allowed and passes, stops at step 1 naming `acceptance brief` (which `allow` never covers), with no push to the remote, no `gh` call, a `detail: merge` row, and the key absent from the merge's stdout and stderr;
  - under `skip`, in pull-request mode, `_merge_pr_steps` renders the pull-request body only after the step 2 push (today's order): with `_render_acceptance_brief` and the push recorded in call order, every `_render_acceptance_brief` call made after step 1 returns comes after the push, and none falls between step 1 and the push;
  - the pull-request body scan, in-process: with `_render_acceptance_brief` patched to return a clean brief on step 1's calls and one holding a built key on `_merge_pr_steps`' call, the merge stops naming `pull-request body` before the step 2 push, with `_open_or_update_pr` never called and the key absent from stdout and stderr;
  - a clean change under `refuse` merging exactly as under `skip`;
  - the `secret-scan` row written with `detail: merge`;
  - local mode: a built AWS access key id in a `#### Scenario:` title, with `allow: ["openspec/changes/**"]` and the change branch held in a lane worktree (so step 1 renders a brief), stops at step 1 naming `acceptance brief`, with no `the head is proven` line, no scenario title and no key in stdout or stderr, a `detail: merge` row, and the target branch unchanged;
  - a refusal with an allowed hit too: the merge output shows the allowed block after the remedy;
  - no checkout holding `openspec/changes/<change>/` (no lane, merged from a main checkout without it): no brief is rendered or scanned, and step 1 prints the existing "not in this checkout" line;
  - a declared fingerprint file that is missing: exit 1 at step 1, the merge output containing `gatedloop: secret scan cannot run — `, and no row;
  - an invalid `loop.secret-scan` value (`secret-scan: on`, a string `allow`): exit 1 at step 1 with `gatedloop: secret scan cannot run — `, no row, the target unchanged (design D2);
  - under `refuse`, a change branch with no common ancestor with the target: exit 1 at step 1 with `gatedloop: secret scan cannot run — no merge base for '<change>' (no common ancestor with <target>)`, no row (design D6);
  - local mode with `allow: ["openspec/changes/**"]` and a built key in the change's `design.md` (not in a scenario title): the merge passes step 1 and integrates, and its stderr holds `gatedloop: secret scan allowed (merge):` (the spec's "An allowed hit lets the merge go on");
  - in the allowed pull-request fixture, the merge's stderr holding `gatedloop: secret scan allowed (merge):`.

  [oracle: unit]
- [ ] 1.6 In `bin/gates`, add `gates secrets record --kind redaction|flagged-read --name <NAME> --tool <tool> [--task N.M]` (design D7). It appends `{gate: "secret-event", change, task, outcome: <kind>, secret, tool}` to the current change's ledger under any mode. It refuses with exit 1 and no row:
  - a name not matching `^[A-Za-z][A-Za-z0-9_.:-]{0,63}$`;
  - a tool not matching `^[A-Za-z][A-Za-z0-9_]{0,127}$`;
  - a name that `_secret_scan` flags (patterns, and the fingerprint file when one is declared), scanned as the single source `("secret name", [(1, <name>)])`, which `allow` never covers, so any hit refuses, printing exactly `gatedloop: secret scan refused (record): --name looks like a credential (<detector>); pass the variable's name, never its value` on stderr, with no hit lines and no remedy (design D5);
  - a `_SecretScanInputError`, printing `gatedloop: secret scan cannot run — <its message>` on stderr.

  These refusals run before the change-branch check (design D7). With a valid name off a change branch it writes nothing, says so on stderr and exits 0. In `_merge_prove_head`, after the author-reads advisory, print `gatedloop: merge — N secret event(s) recorded: R redaction(s), F flagged read(s) [names: <names>] (advisory)`, the names sorted, unique and joined with `, `, on stdout like the author-reads advisory, under any mode, when the change's rows hold any `secret-event`, and never add a problem. Register it in argparse, add `gates secrets record` to SETUP.md's "`gates` command reference" section, then regenerate `tests/contract.json` and `tests/parser-structure.json`. Verify in a new `tests/test_secrets_record.py`:
  - the spec's scenarios "A redaction recorded", "Reported at merge" and "A value passed as the name";
  - each invalid `--name` and `--tool` shape;
  - a name matching a fingerprint digest refused;
  - a name that both a pattern and a fingerprint digest flag, refused naming the pattern id (the first hit, design D5);
  - a pattern-shaped name refused under `allow: ["**"]`;
  - off a change branch: no row, exit 0;
  - with no `--task`: the row's `task` is null (design D7);
  - an AWS-key-shaped `--name` off a change branch: exit 1, no row;
  - an invalid `loop.secret-scan` value (`secret-scan: on`, a string `allow`): exit 1 with `gatedloop: secret scan cannot run — `, no row (design D2);
  - no advisory line with zero events.

  [oracle: unit]
- [ ] 1.7 In `bin/gates`, add `secret-exposure` to `HALT_CAUSES` after `budget` and before `other` (design D9). Update the `CAUSES` tuple in `tests/test_outcomes.py` to match, and regenerate `tests/parser-structure.json` (`python3 tests/test_parser_characterization.py --write`), whose `gates halt record` help text lists the causes. Verify in a new `tests/test_halt_secret_exposure.py` that `gates halt record secret-exposure --task 1.1 --detail "github-token at src/x.py:3"` writes a halt row with that cause, that `gates stats --outcomes` counts it under `secret-exposure`, that under `loop.secret-scan: refuse` `gates halt record secret-exposure --task 1.1 --detail "read DB_PASSWORD via Bash"` writes the row with that cause and detail and no `secret-scan` row, that the same command under `skip` writes the same row (the shim does not check the mode, design D9), and that an unknown cause's refusal lists `secret-exposure` among the accepted set [oracle: unit rewrites: tests/test_outcomes.py]
- [ ] 1.8 In `bin/gates`'s `_check_push`, under `refuse` only, run the push scan of design D5 for every non-deletion ref, before the merge-target logic (design D6): on a non-allowed hit print `gatedloop: secret scan refused (push):`, the hits and the D5 push remedy, then any allowed block, on stderr, and return 1 with no row; on `_SecretScanInputError` print `gatedloop: secret scan cannot run — <its message>` and return 1; with only allowed hits print the allowed block on stderr and go on. Leave `templates/git-hooks/pre-push` unchanged. Verify in a new `tests/test_secret_scan_push.py`, with a bare remote and built credentials:
  - the spec's "A plan branch commit carrying a token" through the installed git `pre-push` hook in an agent session (`CLAUDECODE` set): `git push` exits non-zero, stderr holds the header, the path, the line and `github-token` and not the token, and the remote ref is unchanged;
  - the spec's "A value added and removed inside the pushed commits", naming the first commit's path and line;
  - the spec's "A preflight snapshot is scanned", on a `gatedloop/preflight/<change>` branch made by `gates plan save` holding a held test with a built AWS access key id;
  - the spec's "Commits already on a remote are not rescanned";
  - a commit message holding a token refused naming `commit <sha12>`;
  - an allowed fixture hit passing, with the allowed block on stderr;
  - a deletion passing;
  - a declared, missing fingerprint file refusing with `gatedloop: secret scan cannot run — `;
  - an invalid `loop.secret-scan` value (`secret-scan: on`, a string `allow`): `_check_push` returns 1 with `gatedloop: secret scan cannot run — ` (design D2);
  - the spec's "Pushes under skip are untouched": `_check_push` under `skip` gives the same exit and output as without the key, for a branch and for the merge target [oracle: unit]

## 2. Adoption

- [ ] 2.1 Add two `adoption/catalog.json` entries, both with `since` `0.14.0` (design D10).
  - `secret-scan`:
    - a `what` naming the commit, merge and push refusals, the git pre-commit hook it requires, the fingerprint file and the `secret-scan` row;
    - the question "Refuse commits and merges that carry a recognisable credential?";
    - options: declined ("Leave `loop.secret-scan` unset: the default, `skip`, applies and nothing is scanned (Recommended)"), adopted `refuse` ("Refuse them: `secret-scan: refuse`"), and adopted `skip` ("Set it explicitly to `skip`: nothing is scanned");
    - `detector` and `action` both `{"kind": "manifest-key", "key": "loop.secret-scan"}`, `applies_when` null.
  - `credential-deny-rules`:
    - a `what` naming the deny list and that it narrows, never broadens;
    - the question "Deny the agent reads of `.env` files, environment dumps and remote shells?";
    - options: adopted ("Add the deny rules through onboarding (Recommended)") and declined ("No deny rules: leave `.claude/settings.json` as it is");
    - `detector` `{"kind": "file-lacks", "path": ".claude/settings.json", "text": "Read(./.env)"}`, `applies_when` null;
    - `action` `{"kind": "onboarding-step", "step": "/gatedloop:gates-init step 9, the credential deny rules"}`.

  In `bin/gates`, add the detector kind `file-lacks` (`path`, `text`) to `ADOPTION_DETECTOR_KINDS`, to `adoption_detector_acted` (acted when the file holds the text; an absent file is not acted) and to the facts collector, which reads the file for it as for `file-contains` (design D10). Verify in a new `tests/test_adoption_secret_guard.py` that `file-lacks` is not acted for an absent file or one without the text and is acted for one holding it, that it pins both entries' ids, since, option values and kinds, and that `gates adoption status` lists both as undecided with the plugin at 0.14.0 (patching `_installed_plugin_version`, as `tests/test_adoption_author_reads.py` does) for a fixture project with neither the key nor the rule [oracle: unit]

## 3. Prompts

- [ ] 3.1 Edit three prompts and one agent for design D9 and D12, so that they meet the spec requirement "The loop's agents halt on secret exposure and never retry around the scan" and each of its scenarios. Verify by re-reading against `stack-agnostic-prompts` and the convention review.
  - `agents/tdd-implementer.md`:
    - a halt-table row: "the commit gate refused on the secret scan (`gatedloop: secret scan refused (commit):`), or you read a live credential under the read rule" → `secret-exposure`, with the read rule written out inline right after the table, with no pointer to design.md or to the patterns file: design D9's three points and closing sentence verbatim (`gates secrets mode` prints `refuse`, checked once at the start of a run, a non-zero exit halting as `environment` with its message; the trigger: one named file's content showing one of the listed prefixes; the `gates secrets check --file <path>` step with its `--detail` and ` (+N more)`, and its exit 1 with no hit line halting as `environment` with the message; the closing sentence that no other tool output triggers the rule and nothing else halts) → `secret-exposure` (design D9; under `skip` a read changes nothing); and a row: "the secret scan cannot run (`gatedloop: secret scan cannot run — …`)" → `environment`;
    - in §5, the `secret-exposure` sequence of D9's five steps: `git reset -q`; `gates halt record secret-exposure --task <N.M> --detail "<detector or NAME> at <where>:<line>"` without the value, naming the first refusing hit as `<detector or NAME> at <where>:<line>`, followed by ` (+N more)` when more hits refused (design D9); for a read with no refusal, `--detail "read <NAME or detector> via <tool>"` instead, every step still run, the commit carrying only the halt row; `git add .gatedloop/runs/<change>.jsonl` and commit it alone (if the scan refuses it, commit nothing more, skip the discard, and report the refusal verbatim with the tree as it stands); otherwise discard the rest of the task's uncommitted work as §3 says, then, only when `gates task changed` exits 0, `git clean -fq --` the paths of its `?` lines (`gates task changed | awk -F'\t' '$1=="?"{print $2}'`), running nothing when there are none and saying so in the report; report;
    - in §5, the input-refusal sequence: `git reset -q`; discard as above; `gates halt record environment --task <N.M> --detail "<message>"`; commit nothing; report that the halt row is uncommitted because every commit is refused;
    - in "Record the halt before you report it", its lead-in ("before emitting a `HALTED` report, and after discarding partial work (§3)"): add "except the `secret-exposure` sequence in §5, which records and commits the row before discarding";
    - in the same section, step 2: add "except after `gatedloop: secret scan cannot run — `, when every commit is refused: leave the row uncommitted and say so in the report (§5)";
    - in §5: never split, encode or reword a value, and never edit `loop.secret-scan.allow`, to pass the scan.
  - `skills/tdd-apply/SKILL.md`, as a new bullet in its Guardrails list right after the "A busy lock is the one exit 75 to retry" bullet, this sentence: "On `gatedloop: secret scan refused (commit):`, on `gatedloop: secret scan cannot run — …`, or on reading a live credential under the read rule below, follow the matching sequence in `${CLAUDE_PLUGIN_ROOT}/agents/tdd-implementer.md` §5 (cause `secret-exposure` or `environment`); never split, encode or reword a value, or edit `loop.secret-scan.allow`, to pass the scan." Right after that bullet, a sub-list headed "The read rule:" carrying design D9's three points and closing sentence verbatim, the same text the tdd-implementer read rule carries, with no pointer to design.md or to the patterns file. In its merge step, after "report it as-is" in both modes, this sentence: "If the output holds `gatedloop: secret scan refused (merge):`, `gatedloop: secret scan refused (push):` or `gatedloop: secret scan cannot run — `, do not re-run or work around it: rewriting the branch history and rotating the value are the human's decision." No halt row is recorded there (design D9).
  - `agents/merge-runner.md`:
    - a note on these §2 rows: the exit-1 row in both tables, the pull-request table's exit-2 row (the step 2 push) and the local table's exit-6 row (which covers the step 6 push), taking precedence over the cause `other` the exit-2 and exit-6 rows give: output holding `gatedloop: secret scan refused (merge):` or `gatedloop: secret scan refused (push):` → HALT with cause `secret-exposure`, `--detail "<detector or NAME> at <where>:<line>"` naming the first refusing hit as `<detector or NAME> at <where>:<line>`, followed by ` (+N more)` when more hits refused; output holding `gatedloop: secret scan cannot run — ` → HALT with cause `environment`, `--detail "<the message>"`; never rewrite history or edit `allow`;
    - in §4, after "commit that ledger row alone": "except after `gatedloop: secret scan cannot run — `, when every commit is refused: leave the row uncommitted and say so in the report";
    - §4's cause sentence becomes "`<cause>` is `other`, `environment` or `secret-exposure`, as above", and the final report's `cause` enum becomes `null | "other" | "environment" | "secret-exposure"`.
  - `agents/test-author.md`, one sentence (design D12), under every mode: never write a literal that a credential pattern matches; build a fake credential from parts at run time instead. Check each held file with `gates secrets check --file <held path>`: if it prints any hit line, `allowed` ones included, build the value from parts again, until it prints none (an `allow` glob is judged at commit by the placed path, never by the held one). If it exits 1 printing no hit line, the check did not run and the file is not clean: stop and report the message verbatim.

  [oracle: none]
- [ ] 3.2 In `commands/gates-init.md` step 9, add the design D10 credential deny-rules question, and change the step's heading from "Offer permission scaffolding (opt-in, personal)" to "Offer permission scaffolding (opt-in)", since the new question writes the shared `.claude/settings.json`. In the command's Guardrails list, replace the bullet "Never write permission rules without an explicit yes, and never write them to `.claude/settings.json` — only `.claude/settings.local.json`, which is personal and gitignored (design D4)." with "Never write permission rules without an explicit yes. Never write allow or ask rules to `.claude/settings.json`, only to `.claude/settings.local.json`, which is personal and gitignored (design D4); the credential deny rules, on an explicit yes, are the one exception and go to `.claude/settings.json` (secret-guard design D10)." Ask it with AskUserQuestion whatever the first answer was. On yes, show the list, merge it into `.claude/settings.json`'s `permissions.deny`, keeping every existing rule and adding none twice, and say that `Read` rules do not stop a script from reading the file, then run `gates adoption record credential-deny-rules adopted`. On no, write no settings file and run `gates adoption record credential-deny-rules declined` (design D10). Give the reason it goes in the shared file. Verify by re-reading against the spec's "Onboarding offers credential deny rules" and the convention review [oracle: none]

- [ ] 3.3 In `commands/propose.md` step 7, before the push, add design D6's plan pull-request body check: when `gates secrets mode` prints `refuse`, write the body about to be published to a file and run `gates secrets check --pr-body <file>`, for the `gh pr create` body and for any later body update the command makes (the status-block update when a later loop ends green); on exit 1 push nothing, open or edit no pull request and report the output verbatim, saying that removing and rotating the value are the human's; if `gates secrets mode` exits non-zero, stop and report its message. Also say that a push refused with `gatedloop: secret scan refused (push):` is reported verbatim and never retried around. Verify by re-reading against the spec's "Propose stops on a credential in its body" and the convention review [oracle: none]

## 4. Docs

- [ ] 4.1 In SETUP.md:
  - Fix the classifier adapter example (design D11): `key()` reads `os.environ` only and exits naming the variable. Remove the `.env` fallback, the "from the environment, else a gitignored .env" comment and the "Keep `.env` in `.gitignore`" sentence. Change the lead-in so it says the key arrives from a secret-manager reference at launch, or not at all behind a credential-injecting proxy.
  - Add a "Keeping credentials out of the loop" section covering every item design D11 lists:
    - `loop.secret-scan` and its three keys;
    - the pattern ids;
    - the fingerprint file's format, shown whole, and the outside-the-session digest one-liner `printf %s "$VALUE" | shasum -a 256 | cut -d' ' -f1`, whose output the adopter pastes as an entry's `sha256` (design D11);
    - `chmod 600` on the fingerprint file;
    - the matching rules and their limits;
    - `gates secrets check` and `gates secrets record`;
    - the `secret-scan` and `secret-event` rows;
    - the `secret-exposure` halt;
    - the deny rules;
    - secret-manager references;
    - a credential-injecting proxy with `sandbox.network.httpProxyPort`/`socksProxyPort` and `allowedDomains` (noting that `strictAllowlist` works only from user or managed settings);
    - short-lived credentials and canary tokens;
    - a full scanner belonging in `ci`;
    - the git `pre-commit` hook, required under `refuse`, and the git `pre-push` hook, which runs the push scan (install both with `gates hook install`);
    - the plan pull-request body check in `/gatedloop:propose`.
  - Add `secret-exposure` to the halt-cause list in "What still stops it, on purpose".

  In README.md, add a paragraph beside the `loop.review` paragraph naming the opt-in scan, where it refuses (commit, merge, push and the plan pull-request body), the git pre-commit hook it requires, and the new halt cause (the `gates secrets` command reference entries and the README shim-row mention land in tasks 1.3 and 1.6). In AUTOMATION.md's "What holds where: enforcement per layer and host" section, add the commit-check refusal, the merge step 1 refusal, and these two sentences: "Under `loop.secret-scan: refuse`, the git `pre-commit` layer is required: the commit check refuses every commit until it is installed, because `gate-commit.sh` can time out open and the git layer cannot." and "The git `pre-push` layer scans every commit a push would publish that no remote-tracking ref holds." (design D11). The README's "How tests flow" section and its loop diagram are unchanged: the scan adds no step to how tests flow. Verify `python3 scripts/release docs` reports no gap [oracle: none]
- [ ] 4.2 In `docs/status.md`:
  - Add an exercised-table row for the secret scan (`loop.secret-scan`, `gates secrets`) as "not yet", covered by the `unittest` suite only.
  - Add a sharp edge, "Secrets — *shipped limitation*", saying in plain words what is and is not protected:
    - recognisable credentials are kept out of commits, merges, pushes and pull-request bodies;
    - masking the model's context and flagging reads belong to a separate plugin;
    - telemetry is not covered;
    - a split or encoded value passes;
    - a credential used without being seen is not caught;
    - pushes are scanned only through the git `pre-push` hook in an agent session;
    - only a value that is never inside the sandbox is safe. [oracle: none]
