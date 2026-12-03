# Spec Delta

## Purpose

Keep credentials out of everything the loop commits and publishes: an opt-in scan of staged changes, a change's merge and its pull-request body, a record of secret events reported by other tools, and credential deny rules offered at onboarding.

## ADDED Requirements

### Requirement: The secret scan is opt-in

The secret scan SHALL refuse anything only when the manifest sets `loop.secret-scan` to `refuse`, as a scalar or as the `mode` of a mapping with the optional keys `fingerprints` (a path) and `allow` (a list of path globs). When the key is absent or `skip`, no commit or merge SHALL run the scan.

#### Scenario: Off by default
- **WHEN** a manifest without `loop.secret-scan` is in effect and the staged diff adds a line holding an AWS access key id
- **THEN** `gates discipline check-commit` grades the commit exactly as before, and prints nothing about secrets

### Requirement: The scan's settings are validated

`gates validate` SHALL reject a `loop.secret-scan` mode other than `refuse` or `skip` (naming both), a mapping key other than `mode`, `fingerprints` and `allow` (naming the three), a non-string `fingerprints`, a non-list `allow`, and a `fingerprints` path inside the repository that git does not ignore.

#### Scenario: Invalid mode
- **WHEN** a manifest sets `loop.secret-scan: on`
- **THEN** `gates validate` exits 1, naming `refuse` and `skip`

#### Scenario: Fingerprint file tracked by git
- **WHEN** `loop.secret-scan.fingerprints` names a path inside the repository that `git check-ignore` does not ignore
- **THEN** `gates validate` exits 1 naming the path and saying it must be ignored or outside the repository

### Requirement: The scan never handles or reveals a value

The shim SHALL never read `.env`, never read a value from its environment, and never accept a value as an argument or on stdin for the scan. Its known values SHALL come only from SHA-256 digests in a fingerprint file written by something else. No refusal message, `gates secrets check` output or ledger row SHALL contain the text a detector matched; a hit SHALL be reported as its detector, its location and, for a known value, the entry's name.

#### Scenario: A refusal names the hit, not the value
- **WHEN** the staged diff adds `token = "ghp_` followed by 36 alphanumerics `"` to `src/config.py` at line 12 under `refuse`
- **THEN** the commit is refused, stderr contains `src/config.py:12 github-token`, and neither stderr nor the `secret-scan` row contains the 40-character token

#### Scenario: A known value is named by its entry
- **WHEN** the fingerprint file holds `{name: "DB_PASSWORD", sha256: <digest of the value>}` and the staged diff adds `DB_PASSWORD=<the value>` in `deploy/app.env`
- **THEN** the commit is refused naming `deploy/app.env:<line> known-value (DB_PASSWORD)`, and the value appears in no output or row

### Requirement: Shipped patterns detect narrow credential shapes

The scan SHALL apply the shipped pattern set (`rules/secret-patterns.json`) to every scanned line, reporting at most one pattern hit per line: the first pattern in file order that matches. A pattern hit in a path matched by a `loop.secret-scan.allow` glob SHALL be reported as allowed and SHALL NOT refuse; `allow` SHALL never apply to `.gatedloop/runs/**`, commit messages, the acceptance brief, the pull-request body or a secret name.

#### Scenario: The pattern file is unusable
- **WHEN** `rules/secret-patterns.json` is missing or unparseable under `refuse`
- **THEN** every scan refuses with `gatedloop: secret scan cannot run — ` naming the file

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

A declared fingerprint file that is missing, unreadable, not JSON, of another version, or holding a malformed entry SHALL refuse every scan under `refuse`, naming the file and the problem and printing none of its content.

#### Scenario: Declared file missing
- **WHEN** `fingerprints` names a file that does not exist under `refuse`
- **THEN** every commit is refused naming the file, until the file exists or the key is changed

### Requirement: Commits are scanned at every grade

Under `refuse`, `gates discipline check-commit` SHALL scan the lines the staged diff adds, before grading the commit, and SHALL refuse on any non-allowed hit whatever the grade (ledger, planning or marker). Binary files SHALL not be scanned. Each refusal on a hit SHALL append a `secret-scan` row (`outcome: refused`, `detail: commit`, the refusing `hits`) to the change resolved in the repository it ran in, and none when no change resolves.

#### Scenario: A ledger-only commit carrying a credential
- **WHEN** only `.gatedloop/runs/<change>.jsonl` is staged and its added row holds a GitHub token
- **THEN** the commit is refused, although a ledger-grade commit needs no marker

#### Scenario: Both commit layers enforce it
- **WHEN** a commit carrying a hit is made through a subprocess the `PreToolUse` hook does not see, in an agent session with the git-layer hook installed
- **THEN** the git `pre-commit` hook refuses it

#### Scenario: Refusal recorded
- **WHEN** a commit is refused on the scan on a change branch
- **THEN** the change's ledger gains one `secret-scan` row naming each hit's detector, path and line, and no value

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

#### Scenario: A clean change merges as before
- **WHEN** nothing in the change, its messages or its body matches
- **THEN** `gates merge` proceeds exactly as without the scan

### Requirement: The scan can be run by hand

`gates secrets check [--staged | --change <name> | --file <path>]` SHALL run the same scan whatever the mode, defaulting to `--staged`, print each hit as the refusals do and the number of binary files skipped, write no ledger row, and exit 0 when clean, 1 on a hit, a refused input (pattern or fingerprint file), an unknown change or an unreadable file, and 2 on a usage error.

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

#### Scenario: The mode is printed
- **WHEN** `gates secrets mode` runs in a project with no `loop.secret-scan` key
- **THEN** it prints `skip` and exits 0, and prints `refuse` once the key says `refuse`

#### Scenario: Two sources at once
- **WHEN** `gates secrets check --staged --file x` runs
- **THEN** it exits 2

#### Scenario: An unknown change or an unreadable file
- **WHEN** `gates secrets check --change nosuch` or `gates secrets check --file missing.txt` runs
- **THEN** it exits 1 with the message naming the branch or the path, and scans nothing

### Requirement: Secret events reported by other tools are recorded by name

`gates secrets record --kind redaction|flagged-read --name <NAME> --tool <tool> [--task N.M]` SHALL append a `secret-event` row with `outcome` the kind, `secret` the name, `tool` and `task` to the current change's ledger, under any mode. Off a change branch it SHALL write nothing, say so on stderr, and exit 0. `gates merge` step 1 SHALL print an advisory line counting the change's secret events by kind and listing their names, and SHALL never refuse on them.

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

### Requirement: Onboarding offers credential deny rules

`/gatedloop:gates-init` SHALL ask, with the adopter's explicit consent and never silently, whether to deny agent reads of `.env` files, environment dumps and remote shells, and on yes SHALL merge the deny list of the design into `.claude/settings.json`, keeping every existing rule. On no it SHALL write nothing. `/gatedloop:upgrade` SHALL offer the same rules and the `loop.secret-scan` key to an existing project through the adoption catalog.

#### Scenario: Declined
- **WHEN** the adopter answers no to the deny-rules question
- **THEN** no settings file is created or changed by that step

#### Scenario: Accepted
- **WHEN** the adopter answers yes and `.claude/settings.json` already denies `Bash(rm -rf *)`
- **THEN** its `permissions.deny` holds `Bash(rm -rf *)` and each rule of the design's list exactly once, and every other setting is unchanged

#### Scenario: Offered on upgrade
- **WHEN** a project at the plugin's new version has no `Read(./.env)` rule in `.claude/settings.json`, no `loop.secret-scan` key and no recorded decision on either
- **THEN** `gates adoption status` lists both `credential-deny-rules` and `secret-scan` as undecided
