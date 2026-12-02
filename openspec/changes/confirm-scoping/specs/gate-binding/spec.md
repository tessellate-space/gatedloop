## ADDED Requirements

### Requirement: A surface may bind a scoped `confirm`, selected err-full over the merged diff

A surface MAY declare a `confirm` override when `confirm` is globally declared. When `gates merge` runs `confirm`, it SHALL select over the merged diff, without the loop's state under `.gatedloop/` or the change's own `tasks.md`, by the rule scoped `ci` uses under `loop.ci-scope: single`. Every other case, and an unreadable diff, SHALL run the global `confirm`. `ci` and `unit` selection SHALL NOT change.

#### Scenario: A single-surface merge runs the surface's confirm

- **WHEN** a change's merged diff touches only files of one non-catch-all surface that declares a `confirm` override, plus the change's ledger and its own `tasks.md`
- **THEN** `gates merge` step 5 runs that surface's `confirm` command instead of the global one

#### Scenario: A docs-only merge runs a light confirm

- **WHEN** the adopter declares a non-catch-all `docs` surface with a `confirm` override, and a change's merged diff touches only files that surface matches
- **THEN** step 5 runs the `docs` surface's `confirm` command

#### Scenario: A multi-surface merge runs the global confirm

- **WHEN** the merged diff touches files of two non-catch-all surfaces, each of which declares a `confirm` override
- **THEN** step 5 runs the global `confirm`

#### Scenario: An unmatched path runs the global confirm

- **WHEN** the merged diff touches one file of a surface with a `confirm` override and one path that only a catch-all surface, or no surface, matches
- **THEN** step 5 runs the global `confirm`, and its output names the unmatched path

#### Scenario: The merged diff cannot be read

- **WHEN** step 5 cannot read the merged diff
- **THEN** the global `confirm` runs, its output says `confirm[full] — the merged diff could not be read`, and its row records scope `full`

#### Scenario: No override declared

- **WHEN** no surface declares a `confirm` override
- **THEN** step 5 runs the global `confirm` command, as before this change

#### Scenario: A manual run without a changed set

- **WHEN** `gates run confirm` is invoked without `--changed`
- **THEN** the global `confirm` runs, whatever the surfaces declare

#### Scenario: A manual run with a changed set

- **WHEN** `gates run confirm --changed <paths>` is invoked, and the paths select one non-catch-all surface that declares a `confirm` override
- **THEN** that surface's `confirm` command runs

#### Scenario: ci is not scoped by a confirm override

- **WHEN** a surface declares only a `confirm` override and the staged diff touches only that surface
- **THEN** `gates run ci` runs the global `ci`

### Requirement: A confirm override is refused where it could never run

`gates validate` SHALL fail, naming the surface, when a surface declares a `confirm` override and no global `confirm` is declared, and when a catch-all surface (one whose pattern matches every path) declares a `confirm` override. It SHALL continue to refuse a per-surface override of any gate other than `ci`, `unit` and `confirm`.

#### Scenario: A confirm override with no global confirm

- **WHEN** a surface declares a `confirm` override and the manifest declares no global `confirm`
- **THEN** `gates validate` exits non-zero, and its message names the surface and `confirm`

#### Scenario: A confirm override on a catch-all surface

- **WHEN** a surface matching `**` declares a `confirm` override
- **THEN** `gates validate` exits non-zero, and its message names the surface and says the override could never be selected

#### Scenario: A valid confirm override

- **WHEN** a non-catch-all surface declares a `confirm` override and a global `confirm` is declared
- **THEN** `gates validate` passes

#### Scenario: Another gate's override is still refused

- **WHEN** a surface declares a `verify` override
- **THEN** `gates validate` exits non-zero, and its message names `verify`

### Requirement: The confirm run names the scope it ran

`gates run confirm` SHALL print the scope it selected and why, in the form `ci` and `unit` use. Its ledger row SHALL record that scope: the surface's name, or `full` for the global command. Step 5's success and failure messages SHALL name the scope. A failure row recorded on the change's branch SHALL carry the same scope.

#### Scenario: A scoped green confirm

- **WHEN** step 5 runs a surface's `confirm` override and it passes
- **THEN** the merge's `confirm` row records the surface's name as its scope, and step 5's message names it

#### Scenario: A full confirm

- **WHEN** step 5 runs the global `confirm`
- **THEN** its row records scope `full`, and the output says why nothing narrower was chosen

#### Scenario: A scoped red confirm

- **WHEN** step 5 runs a surface's `confirm` override and it fails
- **THEN** the merge publishes nothing, and the failure row recorded on the change's branch names the surface as its scope
