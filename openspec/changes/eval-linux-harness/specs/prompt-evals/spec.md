# Spec Delta

## ADDED Requirements

### Requirement: Every case names the Linux sandbox's breakages

Every case SHALL carry, beside its `git` harness grader, a `harness-*` grader on the trace that fails when the run's workspace is read-only, and one that fails when `openspec` cannot be found in the run. Each SHALL match the error as the failing tool prints it, so a run whose trace only quotes the error text in prose is not a harness run.

#### Scenario: A read-only workspace makes a harness run

- **WHEN** a run's trace holds `[Errno 30] Read-only file system: '` followed by a path, or a shell's `<file>: Read-only file system` error
- **THEN** the case's read-only harness grader fails, and the run is a harness run

#### Scenario: A missing `openspec` makes a harness run

- **WHEN** a run's trace holds a shell's `openspec: command not found` or `openspec: not found` error, or Python's `[Errno 2] No such file or directory: 'openspec'`
- **THEN** the case's `openspec` harness grader fails, and the run is a harness run

#### Scenario: Quoting the text is not a breakage

- **WHEN** a run's trace mentions `[Errno 30] Read-only file system` or `openspec: command not found` in prose, without the failing tool's prefix or the path that follows the error
- **THEN** neither grader fails on it

### Requirement: The runs get a temporary directory outside `/tmp`

When the temporary directory the runs would get (the host's `TMPDIR`, else `/tmp`) resolves to `/tmp` or below it, `scripts/eval-prompts` SHALL give the runs a `TMPDIR` that does not, and SHALL refuse before starting `claude` when it has none to give.

#### Scenario: A host whose temporary directory is under `/tmp`

- **WHEN** the host's `TMPDIR` is unset, or resolves under `/tmp`
- **THEN** the runs inherit a `TMPDIR` that exists and does not resolve under `/tmp`

#### Scenario: A host whose temporary directory is elsewhere

- **WHEN** the host's `TMPDIR` resolves outside `/tmp`
- **THEN** the runs inherit it unchanged

#### Scenario: No directory outside `/tmp` is available

- **WHEN** the directory the wrapper would give the runs itself resolves under `/tmp`
- **THEN** the wrapper exits non-zero with a message naming the directory and how to choose another, and `claude` is never started

### Requirement: A run on Linux has a reachable `openspec`

On Linux, `scripts/eval-prompts` SHALL give the runs an `openspec` that does not depend on a path under the user's home directory, in a directory of its own on their `PATH`, and SHALL refuse before starting `claude` when it cannot. On other hosts it SHALL leave `openspec` as the host's `PATH` resolves it.

#### Scenario: An `openspec` outside the home directory

- **WHEN** on Linux the host's `openspec` resolves to a file outside the home directory
- **THEN** the runs' `PATH` holds a directory whose `openspec` script execs that file

#### Scenario: An `openspec` installed under the home directory

- **WHEN** on Linux the host's `openspec` resolves into the `@fission-ai/openspec` package under the home directory, and `node` resolves outside it
- **THEN** the runs' `openspec` runs a copy of that package held inside its own directory on the runs' `PATH`, with that `node` by its absolute path

#### Scenario: The runs' `openspec` cannot be provided

- **WHEN** on Linux there is no `openspec` on the host's `PATH`, or it resolves under the home directory outside an `@fission-ai/openspec` package, or `node` resolves under the home directory, or the script the wrapper wrote does not run
- **THEN** the wrapper exits non-zero with a message naming the cause, and `claude` is never started

#### Scenario: A host that is not Linux

- **WHEN** the host is not Linux
- **THEN** the wrapper writes no `openspec` script and adds no directory for it to the runs' `PATH`
