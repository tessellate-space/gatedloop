## ADDED Requirements

### Requirement: Changed-file sets name every path as git stores it

The changed-file sets that select hot surfaces and scope gates (the working set, the change-level set `live-check` selects on, the staged diff that scopes `ci` and the merged diff that scopes `confirm`) SHALL hold each path exactly as git stores it, never in git's quoted form, so a path with non-ASCII bytes, `"`, a backslash or a control character matches the surface globs its plain spelling matches.

#### Scenario: An untracked non-ASCII file makes its surface hot
- **WHEN** a manifest declares surface `src` matching `src/**`, `core.quotePath` is true, and `src/é.py` is untracked
- **THEN** `gates surfaces` lists `src`

#### Scenario: A committed non-ASCII file runs its surface's live-check
- **WHEN** on a branch off `main` with a clean tree, the branch's only commit adds `src/é.py`, and surface `src` declares a `live-check` that exits 3
- **THEN** `gates run live-check` runs that probe and exits 3

#### Scenario: A staged non-ASCII file scopes ci to its surface
- **WHEN** surface `src` declares a scoped `ci`, and `src/é.py` is the only staged path
- **THEN** `gates run ci` runs `ci[src]`, not `ci[full]`

#### Scenario: The merged diff for confirm names the plain path
- **WHEN** a merge's tip is followed by a commit that adds `src/é.py` and a ledger row under `.gatedloop/`
- **THEN** the merged diff `confirm` scopes over is exactly `src/é.py`
