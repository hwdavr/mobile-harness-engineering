# Charts

**Capability ID**: `charts`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Visualize note data as charts.

## Requirements

### Requirement: FR-001 Create or convert a chart
The app SHALL create or convert a chart as described below.

#### Scenario: AC-001 Create or convert a chart
- **WHEN** the user inserts a bar, line or pie chart or converts a focused table
- **THEN** the note shows the chosen chart type with an editable data source.

### Requirement: FR-002 Edit chart data and title
The app SHALL edit chart data and title as described below.

#### Scenario: AC-002 Edit chart data and title
- **WHEN** the user changes cells or the chart title
- **THEN** the chart reflects the edits and retains them on reopen.

### Requirement: FR-003 Manage data rows and columns
The app SHALL manage data rows and columns as described below.

#### Scenario: AC-003 Manage data rows and columns
- **WHEN** the user inserts, clears or deletes a chart row or column
- **THEN** the data table updates within the chart without modifying other blocks.

### Requirement: FR-004 Protect required chart dimensions
The app SHALL protect required chart dimensions as described below.

#### Scenario: AC-004 Protect required chart dimensions
- **WHEN** the user tries to delete the category column, last data column or final row
- **THEN** the requested deletion is rejected.

### Requirement: FR-005 Recover the selected series
The app SHALL recover the selected series as described below.

#### Scenario: AC-005 Recover the selected series
- **WHEN** the selected data column is removed when another is available
- **THEN** the first remaining data column becomes selected.

### Requirement: FR-006 Inspect a data point
The app SHALL inspect a data point as described below.

#### Scenario: AC-006 Inspect a data point
- **WHEN** the user selects a rendered bar, point or slice
- **THEN** the chart displays a dismissible callout.

### Requirement: FR-007 Recover from empty or invalid input
The app SHALL recover from empty or invalid input as described below.

#### Scenario: AC-007 Recover from empty or invalid input
- **WHEN** there are no renderable values
- **THEN** the chart presents its empty or recovery state and keeps Data accessible.

### Requirement: FR-008 Inspect in read-only notes
The app SHALL inspect in read-only notes as described below.

#### Scenario: AC-008 Inspect in read-only notes
- **WHEN** a read-only note contains a chart
- **THEN** Chart, Data and Options can be inspected while edits are unavailable.
