## ADDED Requirements

### Requirement: The suite pins the ledger row's field set in one place

The test suite SHALL hold the full set of ledger row fields as a single literal, separate from the shim's own definition of the row, and every test that checks a row's full key set SHALL compare against that one literal. Adding a ledger row field SHALL require editing that one literal and no other test's copy of the field set. A test SHALL still keep the assertions only it makes, such as the relative order of particular fields.

#### Scenario: A new field is added

- **WHEN** a change adds one field to the ledger row in the shim
- **THEN** every test that checks a row's full key set fails until the one shared literal names the field, and no other test file needs the field added to a copy

#### Scenario: The shim's field set is not the pin

- **WHEN** the shim's tuple of row fields gains or loses a field and the shared literal is not updated
- **THEN** the row-shape tests fail, because the literal is written out and not derived from the shim

#### Scenario: An order-specific pin remains

- **WHEN** the shim's tuple is reordered so that its last three fields are no longer `v`, `disputes`, `cites`
- **THEN** the test that pins that ordering fails, though the shared set is unchanged
