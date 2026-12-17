## ADDED Requirements

### Requirement: The off-branch held-test refusal holds for any path

`gates tests check`, on a branch that resolves to no active change, SHALL refuse a staged path under `.gatedloop/authored/` whatever characters the path holds, including those git quotes in its default output (non-ASCII bytes, `"`, a backslash, a control character), and SHALL name the path as it is stored, unquoted.

#### Scenario: A non-ASCII held test on a plan branch
- **WHEN** on `plan/x`, with `core.quotePath` true, `.gatedloop/authored/x/1.1/tests/tést_widget.py.authored` is staged
- **THEN** `gates tests check` exits 1 naming `.gatedloop/authored/x/1.1/tests/tést_widget.py.authored`, and both the tool hook and the git-layer `pre-commit` hook deny the commit

#### Scenario: A held test whose name holds a double quote
- **WHEN** on `plan/x`, `.gatedloop/authored/x/1.1/tests/test_"q".py.authored` is staged
- **THEN** `gates tests check` exits 1 naming that path
