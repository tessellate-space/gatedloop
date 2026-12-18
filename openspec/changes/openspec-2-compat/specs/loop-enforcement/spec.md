## ADDED Requirements

### Requirement: An archive by directory move is guarded like `openspec archive`

The archive hook SHALL treat a shell move of a change directory into the archive
(`mv` or `git mv` of `openspec/changes/<name>` into `openspec/changes/archive/`, however
the destination is spelled)
as an archive of `<name>`, and SHALL apply the same merge-before-archive check it
applies to `openspec archive <name>`, in the repository that holds the change. A
command that does not have that shape SHALL NOT be treated as an archive.

#### Scenario: The upstream archive skill moves an unmerged change

- **WHEN** an agent runs `mv openspec/changes/add-x openspec/changes/archive/2026-12-16-add-x` for a change not yet merged to the merge target
- **THEN** the hook denies it, naming the change and the merge it is missing

#### Scenario: The move follows the merge

- **WHEN** the same move runs for a change already merged to the merge target
- **THEN** the hook allows it

#### Scenario: A move through git

- **WHEN** an agent runs `git mv openspec/changes/add-x openspec/changes/archive/2026-12-16-add-x` for an unmerged change
- **THEN** the hook denies it

#### Scenario: An absolute path from another directory

- **WHEN** the move names the change by an absolute path inside another repository
- **THEN** the check runs in the repository that holds the change

#### Scenario: A move that is not an archive

- **WHEN** an agent runs `mv openspec/changes/add-x/notes.md openspec/changes/add-x/old-notes.md` or moves any path that is not a change directory into `changes/archive/`
- **THEN** the hook does not treat it as an archive

#### Scenario: The date is built by command substitution

- **WHEN** an agent runs `mv openspec/changes/add-x openspec/changes/archive/$(date +%Y-%m-%d)-add-x`, or the same with backticks, unquoted, for an unmerged change
- **THEN** the hook treats it as an archive of `add-x` and denies it

#### Scenario: The destination is the archive directory

- **WHEN** an agent runs `mv openspec/changes/add-x openspec/changes/archive/` or `mv openspec/changes/add-x openspec/changes/archive`
- **THEN** the hook treats it as an archive of `add-x`

#### Scenario: The move runs from inside the changes directory

- **WHEN** an agent runs `cd openspec/changes && mv add-x archive/2026-12-16-add-x`
- **THEN** the hook treats it as an archive of `add-x`

#### Scenario: The destination is given with `-t`

- **WHEN** an agent runs `mv -t openspec/changes/archive openspec/changes/add-x`
- **THEN** the hook treats it as an archive of `add-x`

#### Scenario: A change is moved out of the archive, or renamed inside it

- **WHEN** an agent runs `mv openspec/changes/archive/2026-12-16-add-x openspec/changes/add-x` or `mv openspec/changes/archive/2026-12-16-add-x openspec/changes/archive/2026-12-17-add-x`
- **THEN** the hook does not treat it as an archive
