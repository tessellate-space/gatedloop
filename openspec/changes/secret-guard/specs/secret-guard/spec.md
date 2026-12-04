# Spec Delta

## Purpose

Keep credentials out of everything the loop commits and publishes: an opt-in scan of staged changes, a change's merge and its pull-request body, a record of secret events reported by other tools, and credential deny rules offered at onboarding.

## ADDED Requirements

### Requirement: The secret scan is opt-in

The secret scan SHALL refuse anything only when the manifest sets `loop.secret-scan` to `refuse`, as a scalar or as the `mode` of a mapping with the optional keys `fingerprints` (a path) and `allow` (a list of path globs). When the key is absent or `skip`, no commit or merge SHALL run the scan. An invalid value SHALL refuse every commit, merge, push and scan whatever its written mode, `skip` included.

#### Scenario: Off by default
- **WHEN** a manifest without `loop.secret-scan` is in effect and the staged diff adds a line holding an AWS access key id
- **THEN** `gates discipline check-commit` grades the commit exactly as before, and prints nothing about secrets

### Requirement: The scan's settings are validated

`gates validate` SHALL reject a `loop.secret-scan` mode other than `refuse` or `skip` (naming both), a mapping key other than `mode`, `fingerprints` and `allow` (naming the three), a non-string `fingerprints`, a non-list `allow`, and a `fingerprints` path inside the repository that git does not ignore.

#### Scenario: Invalid mode
- **WHEN** a manifest sets `loop.secret-scan: on`
- **THEN** `gates validate` exits 1, naming `refuse` and `skip`

#### Scenario: A relative fingerprint path from a lane
- **WHEN** `fingerprints` is a relative path to an ignored file in the main checkout, and the scan or `gates validate` runs in a linked worktree
- **THEN** the path resolves to the main checkout's file and is accepted

#### Scenario: Fingerprint file tracked by git
- **WHEN** `loop.secret-scan.fingerprints` names a path inside the repository that `git check-ignore` does not ignore
- **THEN** `gates validate` exits 1 naming the path and saying it must be ignored or outside the repository

#### Scenario: An invalid value refuses every scan
- **WHEN** a manifest sets `loop.secret-scan: on`, or an `allow` that is not a list, and an agent commits, merges or pushes, or runs `gates secrets check` or `gates secrets record`
- **THEN** each is refused with `gatedloop: secret scan cannot run — ` and the validation message, and no row is written

### Requirement: The scan never handles or reveals a value

The shim SHALL never read `.env`, never read a value from its environment, and never accept a value as an argument or on stdin for the scan. Its known values SHALL come only from SHA-256 digests in a fingerprint file written by something else. No refusal message, `gates secrets check` output or ledger row SHALL contain the text a detector matched; a hit SHALL be reported as its detector, its location and, for a known value, the entry's name.

#### Scenario: A refusal names the hit, not the value
- **WHEN** the staged diff adds `token = "ghp_` followed by 36 alphanumerics `"` to `src/config.py` at line 12 under `refuse`
- **THEN** the commit is refused, stderr contains `src/config.py:12 github-token`, and neither stderr nor the `secret-scan` row contains the 40-character token

#### Scenario: A known value is named by its entry
- **WHEN** the fingerprint file holds `{name: "DB_PASSWORD", sha256: <digest of the value>}` and the staged diff adds `DB_PASSWORD=<the value>` in `deploy/app.env`
- **THEN** the commit is refused naming `deploy/app.env:<line> known-value (DB_PASSWORD)`, and the value appears in no output or row

### Requirement: An unusable pattern file refuses every scan

An unusable pattern file SHALL refuse every scan that runs: `gates secrets check` and `gates secrets record` under any mode, the commit, merge and push scans under `refuse`.

#### Scenario: The pattern file is unusable
- **WHEN** `rules/secret-patterns.json` is missing or unparseable
- **THEN** every scan that runs (`gates secrets check` and `gates secrets record` under any mode, commit, merge and push under `refuse`) refuses with `gatedloop: secret scan cannot run — ` naming the file

### Requirement: Shipped patterns detect narrow credential shapes

The scan SHALL apply the shipped pattern set (`rules/secret-patterns.json`) to every scanned line, reporting at most one pattern hit per line: the first pattern in file order that matches. A pattern hit in a path matched by a `loop.secret-scan.allow` glob SHALL be reported as allowed and SHALL NOT refuse; `allow` SHALL never apply to `.gatedloop/runs/**`, commit messages, the acceptance brief, the pull-request body or a secret name.

#### Scenario: A private key block
- **WHEN** the staged diff adds a line `-----BEGIN OPENSSH PRIVATE KEY-----` under `refuse`
- **THEN** the commit is refused with detector `private-key-block`

#### Scenario: Credentials in a URL, but not a placeholder
- **WHEN** the staged diff adds `postgres://app:s3cretpass@db/x` on one line and `postgres://app:${DB_PASSWORD}@db/x` on another
- **THEN** the first line is a `url-credentials` hit and the second is not

#### Scenario: An allowed fixture path
- **WHEN** `allow: ["tests/fixtures/**"]` is declared and the staged diff adds an AWS access key id in `tests/fixtures/creds.txt` and nothing else matches
- **THEN** the commit is not refused on the scan, and stderr reports the hit as allowed

#### Scenario: Allow never covers the ledger
- **WHEN** `allow: ["**"]` is declared and the staged diff adds a ledger row in `.gatedloop/runs/<change>.jsonl` holding an AWS access key id
- **THEN** the commit is refused

### Requirement: Known values match as whole tokens from a fingerprint file

When `fingerprints` is declared, the scan SHALL hash each candidate of 8 or more characters (each token split on whitespace and ``"'`,;()[]{}<>``, the token's part after its first `=` or `:`, and each piece of the token split on `=:@/?&#`) and report a `known-value` hit for a digest in the file. Known-value hits SHALL never be allowed.

#### Scenario: Value after an assignment
- **WHEN** the fingerprint file holds the digest of `Zq81mUa0rT` and the staged diff adds `export API_KEY=Zq81mUa0rT`
- **THEN** the commit is refused with a `known-value` hit

#### Scenario: Value inside a URL
- **WHEN** the fingerprint file holds the digest of `Zq81mUa0rT` and the staged diff adds `https://bot:Zq81mUa0rT@example.com/x`
- **THEN** the commit is refused with a `known-value` hit

#### Scenario: Value in an allowed path
- **WHEN** the same value is added in a path an `allow` glob matches
- **THEN** the commit is still refused

### Requirement: A declared fingerprint file must be usable

A declared fingerprint file that is missing, unreadable, not JSON, of another version, or holding a malformed entry SHALL refuse every scan that runs, naming the file and the problem and printing none of its content: `gates secrets check` and `gates secrets record` under any mode, the commit, merge and push scans under `refuse`.

#### Scenario: Declared file missing
- **WHEN** `fingerprints` names a file that does not exist under `refuse`
- **THEN** every commit is refused naming the file, until the file exists or the key is changed

#### Scenario: Declared file missing at push
- **WHEN** `fingerprints` names a file that does not exist under `refuse` and a branch is pushed
- **THEN** the git pre-push hook refuses the push with `gatedloop: secret scan cannot run — ` naming the file

#### Scenario: Declared file missing under skip
- **WHEN** `fingerprints` names a file that does not exist and the mode is `skip`
- **THEN** `gates secrets check` exits 1 with `gatedloop: secret scan cannot run — ` naming the file, and a commit is not scanned

### Requirement: Commits are scanned at every grade

Under `refuse`, `gates discipline check-commit` SHALL scan the lines the staged diff adds, before grading the commit, and SHALL refuse on any non-allowed hit whatever the grade (ledger, planning or marker). Binary files SHALL not be scanned. Each refusal on a hit SHALL append a `secret-scan` row (`outcome: refused`, `detail: commit`, the refusing `hits`) to the change resolved in the repository it ran in, and none when no change resolves.

#### Scenario: A ledger-only commit carrying a credential
- **WHEN** only `.gatedloop/runs/<change>.jsonl` is staged and its added row holds a GitHub token
- **THEN** the commit is refused, although a ledger-grade commit needs no marker

#### Scenario: Both commit layers enforce it
- **WHEN** a commit carrying a hit is made through a subprocess the `PreToolUse` hook does not see, in an agent session with the git-layer hook installed
- **THEN** the git `pre-commit` hook refuses it

#### Scenario: The tool hook names the scan on a denial
- **WHEN** a commit carrying a hit is made through the Bash tool and `hooks/gate-commit.sh` denies it
- **THEN** it exits 2, its stderr ends with `gatedloop: commit denied in '<repo>' — the secret scan refused; see above.`, and it does not say "run the gate named above"

#### Scenario: The tool hook shows allowed hits on a pass
- **WHEN** a planning-grade commit through the Bash tool carries only a hit an `allow` glob covers
- **THEN** `hooks/gate-commit.sh` lets it through and prints `gatedloop: secret scan allowed (commit):` and the hit on stderr

#### Scenario: Refusal recorded
- **WHEN** a commit is refused on the scan on a change branch
- **THEN** the change's ledger gains one `secret-scan` row naming each hit's detector, path and line, and no value

### Requirement: Under refuse, commits require the git pre-commit hook

Under `refuse`, inside an agent session, `gates discipline check-commit` SHALL refuse every commit while the git `pre-commit` hook is not wired, before scanning, with the input-refusal prefix and no ledger row. Outside an agent session it SHALL skip the hook check and still scan (maintainer decision, 2026-12-04).

#### Scenario: The git pre-commit hook is required
- **WHEN** under `refuse`, in an agent session, a commit is checked in a repository whose git `pre-commit` hook is not installed
- **THEN** it is refused with `gatedloop: secret scan cannot run — ` naming the hook's state and `gates hook install`, at every grade, and no row is written

#### Scenario: Outside an agent session the hook is not required
- **WHEN** under `refuse`, outside an agent session (for example `gates record-merged` in a forge checkout), a commit is checked with no git `pre-commit` hook installed
- **THEN** it is not refused for the hook, and the staged scan still runs

### Requirement: A merge is scanned before anything leaves the machine

Under `refuse`, `gates merge` step 1 SHALL scan the change's added lines against its merge base (ledger rows included), its commit messages, the acceptance brief before printing it and, in pull-request mode, the pull-request body before the push. A hit SHALL halt the merge at step 1 with nothing pushed, integrated or opened, and append a `secret-scan` row with `detail: merge`.

#### Scenario: A commit message carries a token
- **WHEN** a change's commit message holds a Slack token under `refuse`
- **THEN** `gates merge` stops at step 1 naming `commit <sha12>` and `slack-token`, and nothing is pushed

#### Scenario: The acceptance brief carries a credential
- **WHEN** in either integration mode the rendered acceptance brief holds an AWS access key id under `refuse`
- **THEN** `gates merge` stops at step 1 naming `acceptance brief`, prints no scenario title, nothing is pushed or integrated, and in pull-request mode no pull request is opened or edited

#### Scenario: The pull-request body carries a credential
- **WHEN** in pull-request mode the body rendered for the pull request holds a credential under `refuse`
- **THEN** `gates merge` stops naming `pull-request body` before the push, and no pull request is opened or edited

#### Scenario: An allowed hit lets the merge go on
- **WHEN** under `allow: ["openspec/changes/**"]` the change adds a pattern-shaped value under `openspec/changes/` and nothing else matches
- **THEN** `gates merge` goes on past step 1 and prints `gatedloop: secret scan allowed (merge):` and the hit on stderr

#### Scenario: An unusable scan input halts the merge
- **WHEN** `loop.secret-scan` declares a fingerprint file that is missing
- **THEN** `gates merge` exits 1 at step 1 with `gatedloop: secret scan cannot run — ` and writes no `secret-scan` row

#### Scenario: A merge commit is refused by the commit check
- **WHEN** under `refuse`, local mode, `allow` covers `openspec/changes/**` and a change's spec text holds a credential that the archive copies into `openspec/specs/**`
- **THEN** the archive commit is refused with `gatedloop: secret scan refused (commit):` and the target branch is unchanged

#### Scenario: A change with no merge base halts the merge
- **WHEN** under `refuse` the change branch has no common ancestor with the target
- **THEN** `gates merge` exits 1 at step 1 with `gatedloop: secret scan cannot run — no merge base for '<change>' (no common ancestor with <target>)`, writes no row, and leaves the target unchanged

#### Scenario: A clean change merges as before
- **WHEN** nothing in the change, its messages or its body matches
- **THEN** `gates merge` proceeds exactly as without the scan

### Requirement: Pushes are scanned

Under `refuse`, the git `pre-push` hook's check SHALL scan, for every ref a push updates except a deletion, each commit the push would publish that no remote-tracking ref holds (its added lines against its first parent and its message), and SHALL refuse the push on a non-allowed hit, naming each hit without its value and writing no ledger row.

#### Scenario: A plan branch commit carrying a token
- **WHEN** in an agent session with the pre-push hook installed, a push of `plan/<name>` would publish a commit adding a GitHub token
- **THEN** the push is refused with `gatedloop: secret scan refused (push):`, naming the path, line and `github-token`, and nothing is pushed

#### Scenario: A value added and removed inside the pushed commits
- **WHEN** one pushed commit adds a token and a later pushed commit removes it
- **THEN** the push is refused naming the first commit's path and line

#### Scenario: A preflight snapshot is scanned
- **WHEN** a push of `gatedloop/preflight/<change>` would publish a snapshot commit holding an AWS access key id in a held test
- **THEN** the push is refused

#### Scenario: Commits already on a remote are not rescanned
- **WHEN** the pushed branch's only commit holding a token is already held by a remote-tracking ref
- **THEN** the push is not refused on it

#### Scenario: Pushes under skip are untouched
- **WHEN** the mode is `skip`
- **THEN** the pre-push check behaves exactly as without the scan

### Requirement: Plan pull-request bodies are scanned before publishing

`gates secrets check --pr-body <file>` SHALL scan the file as `pull-request body`, which `allow` never covers. Under `refuse`, `/gatedloop:propose` SHALL run it on every pull-request body it is about to publish, before the push, and SHALL publish nothing when it exits non-zero.

#### Scenario: A body file is never allowed
- **WHEN** `gates secrets check --pr-body body.md` runs on a file holding a GitHub token, under `allow: ["**"]`
- **THEN** it exits 1 naming `pull-request body:<line> github-token`

#### Scenario: Propose stops on a credential in its body
- **WHEN** under `refuse` the plan body `/gatedloop:propose` is about to publish holds a credential
- **THEN** it pushes nothing, opens and edits no pull request, and reports the check's output verbatim

#### Scenario: Propose stops when the mode cannot be read
- **WHEN** `gates secrets mode` exits non-zero during `/gatedloop:propose` step 7
- **THEN** it publishes nothing and reports the message

#### Scenario: Propose reports a refused push
- **WHEN** the plan branch push is refused with `gatedloop: secret scan refused (push):`
- **THEN** `/gatedloop:propose` reports the output verbatim, opens no pull request, and does not retry around it

### Requirement: The scan can be run by hand

`gates secrets check [--staged | --change <name> | --file <path> | --pr-body <file>]` SHALL run the same scan whatever the mode, defaulting to `--staged`, print each hit in the refusals' line format, with no remedy, and the number of binary files skipped, write no ledger row, and exit 0 when clean, 1 on a hit, a refused input (pattern or fingerprint file), an unknown change, a change with no merge base against the integration target, or an unreadable file, and 2 on a usage error.

#### Scenario: Checking a file before publishing it
- **WHEN** `gates secrets check --file body.md` runs on a file holding an Anthropic API key, under `skip`
- **THEN** it exits 1 naming `body.md:<line> anthropic-api-key`, and writes no row

#### Scenario: Staged by default, binaries counted
- **WHEN** `gates secrets check` runs with no flag and the index holds one staged binary file and no hit
- **THEN** it scans the staged diff, prints `1 binary file(s) not scanned`, and exits 0

#### Scenario: A change's commit message
- **WHEN** `gates secrets check --change <name>` runs and one of the change's commit messages holds a GitHub token
- **THEN** it exits 1 naming `commit <sha12>` and `github-token`

#### Scenario: Only allowed hits
- **WHEN** every hit is a pattern hit in a path an `allow` glob covers
- **THEN** it prints them marked `allowed` and exits 0

#### Scenario: An absolute path to an allowed fixture
- **WHEN** `gates secrets check --file <absolute path>/tests/fixtures/token.txt` runs on a file holding a GitHub token, with `allow: ["tests/fixtures/**"]`
- **THEN** it prints `tests/fixtures/token.txt:<line> github-token allowed` and exits 0

#### Scenario: A file with a NUL byte is not scanned
- **WHEN** `gates secrets check --file data.bin` runs on a file holding a NUL byte
- **THEN** it prints `1 binary file(s) not scanned` and exits 0

#### Scenario: An invalid-UTF-8 staged file is still scanned
- **WHEN** `gates secrets check` runs and the index holds a text file that is not valid UTF-8 and holds a GitHub token
- **THEN** it exits 1 naming that file's path, its line and `github-token`, with no traceback

#### Scenario: A quoted path is reported and allowed under its decoded name
- **WHEN** `gates secrets check` runs and the index holds a GitHub token in a file whose path git quotes (a non-ASCII name, or one holding a double quote)
- **THEN** the hit names the decoded path, and an `allow` glob written with the decoded path marks it `allowed`

#### Scenario: The mode is printed
- **WHEN** `gates secrets mode` runs in a project with no `loop.secret-scan` key
- **THEN** it prints `skip` and exits 0, and prints `refuse` once the key says `refuse`

#### Scenario: An invalid mode is not printed
- **WHEN** `gates secrets mode` runs with `loop.secret-scan: on`
- **THEN** it exits 1 naming the key's validation error and prints no mode

#### Scenario: Two sources at once
- **WHEN** `gates secrets check --staged --file x` runs
- **THEN** it exits 2

#### Scenario: An unknown change or an unreadable file
- **WHEN** `gates secrets check --change nosuch` or `gates secrets check --file missing.txt` runs
- **THEN** it exits 1 with the message naming the branch or the path, and scans nothing

#### Scenario: A change with no merge base
- **WHEN** `gates secrets check --change <name>` runs on a branch that shares no ancestor with the integration target
- **THEN** it exits 1 with `gatedloop: secrets check — no merge base for '<name>' (no common ancestor with <target>)` and scans nothing

#### Scenario: A file in another worktree is outside
- **WHEN** `gates secrets check --file` runs in a linked worktree on an absolute path under that worktree, and on one into the main checkout
- **THEN** the first is reported relative to that worktree and `allow` applies to it; the second is reported as given

#### Scenario: A body file with a NUL byte is scanned
- **WHEN** `gates secrets check --pr-body` reads a file holding a NUL byte and a credential
- **THEN** it scans the file, exits 1 naming `pull-request body`, and counts no binary file

### Requirement: Secret events reported by other tools are recorded by name

`gates secrets record --kind redaction|flagged-read --name <NAME> --tool <tool> [--task N.M]` SHALL append a `secret-event` row with `outcome` the kind, `secret` the name, `tool` and `task` to the current change's ledger, under any mode. Off a change branch, with a `--name` and `--tool` it would accept, it SHALL write nothing, say so on stderr, and exit 0; a refused name or tool SHALL exit 1 on or off a change branch.

#### Scenario: Secret events are an advisory at merge
- **WHEN** a change's ledger holds `secret-event` rows and `gates merge` runs
- **THEN** step 1 prints an advisory line counting the events by kind and listing their names, and never refuses on them

#### Scenario: A redaction recorded
- **WHEN** a masking hook runs `gates secrets record --kind redaction --name DB_PASSWORD --tool Bash --task 2.1` on a change branch
- **THEN** one `secret-event` row is appended with `outcome: redaction`, `secret: DB_PASSWORD`, `tool: Bash`, `task: 2.1`

#### Scenario: Reported at merge
- **WHEN** a change's ledger holds two redaction rows and one flagged-read row
- **THEN** `gates merge` step 1 prints `3 secret event(s) recorded: 2 redaction(s), 1 flagged read(s)` with the names, and the merge is not refused on them

### Requirement: A secret event never carries a value

`gates secrets record` SHALL refuse, writing nothing and exiting 1, a name not matching `^[A-Za-z][A-Za-z0-9_.:-]{0,63}$`, a tool not matching `^[A-Za-z][A-Za-z0-9_]{0,127}$`, and a name the scan flags.

#### Scenario: A value passed as the name
- **WHEN** `--name` is an AWS access key id
- **THEN** nothing is written, the command exits 1, and the message says the name looks like a credential without repeating it

### Requirement: The loop's agents halt on secret exposure and never retry around the scan

The implementer (`agents/tdd-implementer.md` and `skills/tdd-apply/SKILL.md`), `agents/merge-runner.md` and `agents/test-author.md` SHALL treat the secret scan as the design's D9 and D12 say. They SHALL never split, encode or reword a value, or edit `loop.secret-scan.allow`, to pass the scan.

#### Scenario: The mode cannot be read
- **WHEN** at the start of a run `gates secrets mode` exits 1
- **THEN** the implementer halts with cause `environment` and the command's message as detail

#### Scenario: The halt row's own commit is refused
- **WHEN** after a `secret-exposure` halt row is recorded, the commit of that row alone is refused by the secret scan
- **THEN** the implementer discards nothing and reports the refusal verbatim with the tree as it stands

#### Scenario: A refused commit halts with the row committed and the tree clean
- **WHEN** the implementer's commit is refused with `gatedloop: secret scan refused (commit):`
- **THEN** it records a `secret-exposure` halt naming the first refusing hit without the value, commits that halt row alone, discards the rest of the task's work, and reports with a clean tree

#### Scenario: Other tool output does not trigger the read halt
- **WHEN** under `refuse` a grep across several files, the output of `gates run unit`, or a loaded skill prints a line showing the prefix `AKIA`
- **THEN** the implementer goes on and records no halt (the tool-output prefix halt is deferred, maintainer decision 2026-12-04)

#### Scenario: The same read under skip does not halt
- **WHEN** `gates secrets mode` prints `skip` and the implementer Reads a file whose content shows the prefix `ghp_`
- **THEN** the implementer goes on and records no halt

#### Scenario: A single-file read with a live credential halts
- **WHEN** under `refuse` the implementer Reads `src/settings.py`, whose content shows the prefix `ghp_`, and `gates secrets check --file src/settings.py` prints `src/settings.py:4 github-token`
- **THEN** it halts with cause `secret-exposure` and detail `read github-token via Read`, commits the halt row alone, and reports with a clean tree

#### Scenario: A fixture read under an allow glob does not halt
- **WHEN** under `refuse` the implementer reads a file under `tests/fixtures/` holding a pattern-shaped value, with `allow: ["tests/fixtures/**"]`
- **THEN** `gates secrets check --file <path>` prints the hit only as `allowed`, and the implementer goes on

#### Scenario: A read check that cannot run halts as environment
- **WHEN** under `refuse` the implementer Reads a file whose content shows the prefix `ghp_` and `gates secrets check --file <path>` exits 1 printing `gatedloop: secret scan cannot run — ` and no hit line
- **THEN** it halts with cause `environment` and that message as detail

#### Scenario: The test author never counts an unscanned file as clean
- **WHEN** `gates secrets check --file <held path>` exits 1 printing no hit line
- **THEN** the test author stops and reports the message verbatim

#### Scenario: An unusable scan input halts as environment
- **WHEN** the implementer's commit is refused with `gatedloop: secret scan cannot run — `
- **THEN** it records an `environment` halt, commits nothing, and reports that the halt row is uncommitted

#### Scenario: A merge refusal stops the merge runner
- **WHEN** `gates merge` exits 1 with `gatedloop: secret scan refused (merge):` in its output
- **THEN** `merge-runner` halts with cause `secret-exposure`, rewrites no history, and leaves `allow` unchanged

#### Scenario: A merge commit refusal stops the merge runner
- **WHEN** `gates merge` exits 3 to 6 with `gatedloop: secret scan refused (commit):` (for example at the archive commit)
- **THEN** `merge-runner` halts with cause `secret-exposure`, commits the halt row alone, rewrites no history, and leaves `allow` unchanged

#### Scenario: A push refusal inside the merge stops the merge runner
- **WHEN** `gates merge` passes step 1 but its push is refused with `gatedloop: secret scan refused (push):` (in pull-request mode, for example, because a value was added and removed inside the branch)
- **THEN** `merge-runner` halts with cause `secret-exposure`, not `other`, rewrites no history, and leaves `allow` unchanged

#### Scenario: An unusable scan input stops the merge runner as environment
- **WHEN** `gates merge` exits 1 with `gatedloop: secret scan cannot run — ` in its output
- **THEN** `merge-runner` records an `environment` halt, leaves the row uncommitted, and says so in its report

#### Scenario: A merge refusal under tdd-apply is reported, not recorded
- **WHEN** the `tdd-apply` merge step's `gates merge` output holds `gatedloop: secret scan refused (merge):`
- **THEN** it reports the output as-is, records no halt row, does not re-run or work around it, and leaves rewriting history and rotating the value to the human

#### Scenario: The test author writes no credential literal
- **WHEN** the test author needs a credential-shaped value in a held test
- **THEN** it builds the value from parts at run time, and `gates secrets check --file <held path>` prints no hit line for the file

### Requirement: Onboarding offers credential deny rules

`/gatedloop:gates-init` SHALL ask, with the adopter's explicit consent and never silently, whether to deny agent reads of `.env` files, environment dumps and remote shells, and on yes SHALL merge the deny list of the design into `.claude/settings.json`, keeping every existing rule. On no it SHALL write nothing. `/gatedloop:upgrade` SHALL offer the same rules and the `loop.secret-scan` key to an existing project through the adoption catalog.

#### Scenario: Declined
- **WHEN** the adopter answers no to the deny-rules question
- **THEN** no settings file is created or changed by that step, and `gates adoption status` no longer lists `credential-deny-rules` as undecided

#### Scenario: Accepted
- **WHEN** the adopter answers yes and `.claude/settings.json` already denies `Bash(rm -rf *)`
- **THEN** its `permissions.deny` holds `Bash(rm -rf *)` and each rule of the design's list exactly once, and every other setting is unchanged

#### Scenario: Offered on upgrade
- **WHEN** a project at the plugin's new version has no `Read(./.env)` rule in `.claude/settings.json`, no `loop.secret-scan` key and no recorded decision on either
- **THEN** `gates adoption status` lists both `credential-deny-rules` and `secret-scan` as undecided
