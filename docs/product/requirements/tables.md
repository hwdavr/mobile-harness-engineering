# Tables

**Capability ID**: `tables`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Organize note content in rows and columns.

## Requirements

### Requirement: FR-001 Target the focused table
The app SHALL target the focused table as described below.

#### Scenario: AC-001 Target the focused table
- **WHEN** the user focuses a table cell
- **THEN** row, column and table actions refer to that table and the selected row or column.

### Requirement: FR-002 Edit individual cells
The app SHALL edit individual cells as described below.

#### Scenario: AC-002 Edit individual cells
- **WHEN** the user types in an editable table cell
- **THEN** the value is retained in that cell.

### Requirement: FR-003 Insert rows or columns
The app SHALL insert rows or columns as described below.

#### Scenario: AC-003 Insert rows or columns
- **WHEN** the user chooses above, below, left or right from the applicable options
- **THEN** a blank row or column is inserted on the selected side.

### Requirement: FR-004 Clear rows, columns or tables
The app SHALL clear rows, columns or tables as described below.

#### Scenario: AC-004 Clear rows, columns or tables
- **WHEN** the user selects Clear
- **THEN** the targeted cell contents are emptied and the table shape is retained.

### Requirement: FR-005 Delete rows or columns
The app SHALL delete rows or columns as described below.

#### Scenario: AC-005 Delete rows or columns
- **WHEN** the user removes a row or column
- **THEN** the selected row or column is removed, and removing the last one removes the table.

### Requirement: FR-006 Duplicate a table
The app SHALL duplicate a table as described below.

#### Scenario: AC-006 Duplicate a table
- **WHEN** the user duplicates a table
- **THEN** a separate table with the same contents is created.

### Requirement: FR-007 Control table width
The app SHALL control table width as described below.

#### Scenario: AC-007 Control table width
- **WHEN** the user changes Fit to width
- **THEN** the new width setting is retained when the note reopens.

### Requirement: FR-008 Hide mutation tools in read-only notes
The app SHALL hide mutation tools in read-only notes as described below.

#### Scenario: AC-008 Hide mutation tools in read-only notes
- **WHEN** the user views a table in a read-only note
- **THEN** cells remain readable and mutation handles are unavailable.
