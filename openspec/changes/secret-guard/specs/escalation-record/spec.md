## MODIFIED Requirements

### Requirement: Escalation causes are a closed set held in one place

The shim SHALL define exactly one closed set of escalation causes:
`missing-oracle` (no declared gate could decide the question), `weak-spec` (the spec
is ambiguous, contradictory or underspecified), `oracle-conflict` (two gates or
reviewers disagree about the same tree), `stalled` (the attempt cap was reached),
`environment` (a declared precondition failed — the gate exited 75), `budget` (the
change's token budget was reached), `secret-exposure` (the secret scan refused a
commit or merge, or the agent read a live credential), and `other` (anything else,
which MUST carry free-text detail). Every writer and reader of a cause SHALL resolve
it against that one definition. Extending the set SHALL be a spec change to this
capability, never a prompt-only edit.

#### Scenario: A cause outside the set is refused

- **WHEN** a halt is recorded with a cause that is not one of the eight
- **THEN** nothing is written, the command exits non-zero, and the message names the
  cause given and lists the accepted set

#### Scenario: `other` without detail is refused

- **WHEN** a halt is recorded with cause `other` and no detail text
- **THEN** nothing is written, the command exits non-zero, and the message says that
  `other` requires detail

#### Scenario: A budget halt is accepted

- **WHEN** a halt is recorded with cause `budget` after `gates run` refused on the token budget
- **THEN** the halt row is written with cause `budget`

#### Scenario: A secret-exposure halt is accepted and counted

- **WHEN** a halt is recorded with cause `secret-exposure` after the commit gate refused on the secret scan
- **THEN** the halt row is written with cause `secret-exposure`, and `gates stats --outcomes` counts it under that cause

#### Scenario: A read of a live credential is a secret-exposure halt

- **WHEN** under `loop.secret-scan: refuse` a halt is recorded with cause `secret-exposure` and detail `read DB_PASSWORD via Bash`, with no secret scan having refused
- **THEN** the halt row is written with that cause and detail, and no `secret-scan` row accompanies it
