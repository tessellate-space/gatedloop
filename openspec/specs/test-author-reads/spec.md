# test-author-reads Specification

## Purpose
TBD - created by archiving change author-read-provenance. Update Purpose after archive.

## Requirements

### Requirement: Recording the test author's reads is opt-in

The test author's reads SHALL be recorded only when the manifest sets `loop.author-reads: record`. When the key is absent or `skip`, nothing SHALL be written: no scratch log and no ledger row. `gates validate` SHALL accept `record` and `skip` and reject any other value, naming both.

#### Scenario: Off in the manifest, nothing started
- **WHEN** the repository has a manifest (`.gates.yaml`, `.gates.yml` or `.gates.json`), none of them mentions `author-reads`, and the test-author subagent calls `Read`
- **THEN** the hook exits 0 without starting Python

#### Scenario: The shell cannot settle it
- **WHEN** the test-author payload's `cwd` is missing, is not a git repository, or names no manifest
- **THEN** the hook falls through to the shim, which decides

#### Scenario: Off by default
- **WHEN** a manifest without `loop.author-reads` is in effect and the test-author subagent calls `Read`
- **THEN** no scratch log and no `author-reads` row is written, and the hook exits 0

#### Scenario: Invalid value
- **WHEN** a manifest sets `loop.author-reads: strict`
- **THEN** `gates validate` exits 1, naming `record` and `skip`

### Requirement: Only the test author's tool calls are recorded

The hook SHALL act only on a payload whose `agent_type` is `test-author` or `gatedloop:test-author`. Every other agent and the main session SHALL pass untouched, with no row and no log. The hook SHALL never block a tool call or a stop: it SHALL always exit 0 and report any recording failure on stderr.

#### Scenario: Another agent reads
- **WHEN** `loop.author-reads: record` is set and a `tdd-implementer` payload for `Read` reaches the hook
- **THEN** nothing is written and the hook exits 0

#### Scenario: Plugin-scoped agent type
- **WHEN** `loop.author-reads: record` is set and a `gatedloop:test-author` payload for `Read` reaches the hook
- **THEN** the call is logged

#### Scenario: Recording fails
- **WHEN** the scratch log cannot be written
- **THEN** the hook exits 0 with the failure on stderr, and the tool call proceeds

### Requirement: One read record per author dispatch, in the change's ledger

While the author runs, each `Read`, `Grep`, `Glob` and `Bash` call SHALL be appended to a scratch log for that agent in the ignored state directory. The log SHALL be closed into one `author-reads` ledger row when the author runs `gates tests handoff` (with or without `--dry-run`) and again when the subagent stops, each close covering the calls since the previous one. A close with nothing logged SHALL write no row. `author-reads` SHALL never count as a gate run in `gates stats`.

#### Scenario: Preflight author on a plan branch
- **WHEN** a test author on `plan/<change>` calls `gates tests brief <change> --preflight`, reads two files and runs `gates tests handoff <change> --dry-run`
- **THEN** one `author-reads` row with `preflight: true` and both reads is appended to `<change>`'s ledger

#### Scenario: Stop after handoff
- **WHEN** a preflight author on `plan/<change>` reads one more file after its `--dry-run` handoff and then stops
- **THEN** a second row in `<change>`'s ledger, with `preflight: true`, holds only that read

#### Scenario: Nothing read since the last close
- **WHEN** the subagent stops with no call logged since its handoff closed the log
- **THEN** no row is written

### Requirement: The record names its change

A row's change SHALL come from the author's own `gates tests brief <change>` call, so a preflight author on a `plan/*` branch is recorded in that change's ledger. When no brief call names a change, the current branch's change SHALL be used. When neither yields a change, the log SHALL be discarded with a stderr note and no row written.

#### Scenario: No change can be named
- **WHEN** the author never called `gates tests brief` and the branch is not a change branch
- **THEN** no row is written, the log is removed, and stderr says why

### Requirement: The record names its dispatch

A row SHALL carry the agent id, `preflight` (whether its brief call had `--preflight`), the task named by `--task` on its handoff when there is one, and the classified reads. A row closed when the subagent stops SHALL also carry the stop payload's transcript path; a row closed by a handoff SHALL carry none.

#### Scenario: Re-dispatch for one task
- **WHEN** an author calls `gates tests brief <change>` and later `gates tests handoff <change> --task 2.1`
- **THEN** the row's task is `2.1` and `preflight` is false

#### Scenario: Transcript on a stop close
- **WHEN** an author reads a file after its handoff and then stops, and the stop payload names `agent_transcript_path`
- **THEN** the stop-close row's `transcript` is that path, and the handoff-close row's `transcript` is null

### Requirement: Reads inside the brief are `brief`

A recorded path SHALL be `brief` when it is one of the change's own artifacts under `openspec/changes/<change>/`, the project's rules-doc, the built-in rules file wherever the plugin is installed, a shared fixture or helper the brief lists, a path declared under `rewrites:`, a test path in the change's handed-off tests, or a path in the change's holding area or preflight store.

#### Scenario: Reading the design
- **WHEN** the author reads `openspec/changes/<change>/design.md`
- **THEN** that read is `brief`

#### Scenario: Reading the built-in rules from an installed plugin
- **WHEN** the author reads the built-in rules file by its absolute path in a plugin installed outside the repository
- **THEN** that read is `brief`, not `other`

#### Scenario: Reading a placed test to defend it
- **WHEN** the author reads a test path that the change's tests handoff placed and no task declares under `rewrites:`
- **THEN** that read is `brief`, not `test`

### Requirement: Named source paths are `interface`

A non-test path the brief names for a task (from its task line, or else from `design.md`) SHALL be `interface`, and a `Read` of it SHALL record its line range from `offset`/`limit`.

#### Scenario: Reading a named source file
- **WHEN** the author calls `Read` with `offset: 10, limit: 31` on a source path a task line names
- **THEN** that read is `interface`, with the range 10-40 recorded

### Requirement: Classes are tested in order

A read SHALL take the first class that matches, in this order: `list` (by tool), `brief`, `interface`, `test`, `other`.

#### Scenario: A held test file
- **WHEN** the author reads a held `.authored` file in the change's holding area under a `tests/` directory
- **THEN** that read is `brief`, not `test`

### Requirement: Reads outside the brief and listings are classified apart

An existing test path that no earlier class matches (not declared under `rewrites:`, not in the change's handed-off tests, not in its holding area or preflight store) SHALL be `test`. A `Glob` call, or a `Grep` whose output mode is not `content`, SHALL be `list`, since it reveals names, not contents. Any other path SHALL be `other`, including one outside the repository and a non-`gates` `Bash` command whose arguments name no path. `test` and `other` SHALL be the reads outside the brief.

#### Scenario: Reading an undeclared test
- **WHEN** the author reads an existing test file that no task declares under `rewrites:` and the change's handoff did not place
- **THEN** that read is `test`, outside the brief

#### Scenario: Searching the whole repository
- **WHEN** the author runs `Grep` with `output_mode: content` and no path
- **THEN** that read is `other`, outside the brief

### Requirement: Each tool's call names the paths it read

A `Read` SHALL name its file path. A relative path SHALL be resolved against the call's working directory. A `Grep` in `content` mode SHALL name its search path, the repository root when none is given. A `Bash` command SHALL name each argument that is an existing path, or its program when none is. A `gates` invocation SHALL not be recorded as a read. A `Bash` command that cannot be split SHALL be one `other` read carrying its first word, and SHALL neither name a change nor close the log.

#### Scenario: A gates call
- **WHEN** the author runs `./bin/gates tests show <change>`
- **THEN** no read is recorded for it

#### Scenario: A shell read
- **WHEN** the author runs `cat src/x.py` through `Bash`
- **THEN** a `Bash` read of `src/x.py` is recorded, classified like any other path

#### Scenario: A command that cannot be split
- **WHEN** the author runs `cat "unterminated` through `Bash`
- **THEN** one `other` read carrying `cat` is recorded, and the call neither names a change nor closes the log

### Requirement: Reads are shown with the change's tests

`gates tests show <change>` SHALL print, for each real-run `author-reads` row, its counts by class and each path read outside the brief with its tool. `gates tests show <change> --preflight` SHALL print the same for preflight rows, even when the preflight store is empty. `--json` SHALL carry the real-run rows, and `--preflight --json` the preflight rows.

#### Scenario: Show with an outside read
- **WHEN** a change's real-run row holds one `test` read of `tests/test_x.py`
- **THEN** `gates tests show <change>` names `tests/test_x.py` as read outside the brief, and exits 0

#### Scenario: Reads without a handoff
- **WHEN** a change has a real-run `author-reads` row and no `tests-handoff` row
- **THEN** `gates tests show <change>` prints "no handoff recorded" and then the reads summary

#### Scenario: Preflight reads
- **WHEN** a change has a preflight `author-reads` row and an empty preflight store
- **THEN** `gates tests show <change> --preflight` prints that row's reads summary, and `gates tests show <change>` does not

#### Scenario: Reads in JSON
- **WHEN** a change has one real-run and one preflight `author-reads` row
- **THEN** `gates tests show <change> --json` carries only the real-run row under `author_reads`, and `--preflight --json` carries only the preflight row

### Requirement: A missing record is never clean, and no read is refused

Under `loop.author-reads: record`, a tests handoff with no `author-reads` row SHALL be reported as not recorded, never as clean. No command SHALL refuse anything because of a read.

#### Scenario: Handoff without a record
- **WHEN** `loop.author-reads: record` is set and a change has a `tests-handoff` row but no `author-reads` row
- **THEN** `gates tests show <change>` says the author's reads were not recorded

### Requirement: The merge reports reads outside the brief

`gates merge` step 1 SHALL print one advisory line naming the number of real-run reads outside the brief when it is above zero, and SHALL not refuse the merge for it.

#### Scenario: Merge advisory
- **WHEN** a change being merged has `author-reads` rows with three reads outside the brief
- **THEN** merge step 1 prints one advisory line naming 3, and the merge is not refused for it

#### Scenario: A repeated outside path
- **WHEN** one outside path appears in a change's handoff-close row and again in its stop-close row
- **THEN** it counts twice, once per row

#### Scenario: Preflight reads are not counted at merge
- **WHEN** a change's only reads outside the brief are in preflight `author-reads` rows
- **THEN** merge step 1 prints no author-reads advisory line

### Requirement: Upgrading offers the key

`/gatedloop:upgrade` SHALL offer `loop.author-reads` as an adoption item introduced in 0.14.0, detected by whether the manifest sets the key.

#### Scenario: An undecided install
- **WHEN** with the plugin at 0.14.0, a project whose manifest does not set `loop.author-reads` has recorded no decision for it
- **THEN** `gates adoption status` lists `author-reads` as undecided
