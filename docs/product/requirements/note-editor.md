# Note Editor

**Capability ID**: `note-editor`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Compose and revise rich notes.

## Requirements

### Requirement: FR-001 Format a selection
The app SHALL format a selection as described below.

#### Scenario: AC-001 Format a selection
- **WHEN** the user applies bold, italic, underline, strikethrough or inline code to selected text
- **THEN** the selected range toggles the chosen mark.

### Requirement: FR-002 Set formatting for new typing
The app SHALL set formatting for new typing as described below.

#### Scenario: AC-002 Set formatting for new typing
- **WHEN** a mark is toggled at a collapsed cursor
- **THEN** newly typed text receives the active mark.

### Requirement: FR-003 Reset selection to Body
The app SHALL reset selection to Body as described below.

#### Scenario: AC-003 Reset selection to Body
- **WHEN** Body is selected over marked text
- **THEN** marks are removed within the selection and surrounding text keeps its formatting.

### Requirement: FR-004 Continue text formatting across a newline
The app SHALL continue text formatting across a newline as described below.

#### Scenario: AC-004 Continue text formatting across a newline
- **WHEN** Enter splits a formatted text block
- **THEN** the new line preserves the block style and active typing marks.

### Requirement: FR-005 Insert and edit formulas
The app SHALL insert and edit formulas as described below.

#### Scenario: AC-005 Insert and edit formulas
- **WHEN** a valid formula is inserted or an existing formula is reopened
- **THEN** the editor shows the rendered formula and exposes its source for editing.

### Requirement: FR-006 Choose internal link targets
The app SHALL choose internal link targets as described below.

#### Scenario: AC-006 Choose internal link targets
- **WHEN** the link picker opens
- **THEN** the current note is excluded and candidates can be searched.

### Requirement: FR-007 Preserve the link label
The app SHALL preserve the link label as described below.

#### Scenario: AC-007 Preserve the link label
- **WHEN** a target is selected with text selected
- **THEN** the existing selected text becomes the label.

### Requirement: FR-008 Insert a label at the cursor
The app SHALL insert a label at the cursor as described below.

#### Scenario: AC-008 Insert a label at the cursor
- **WHEN** a target is selected with no text range
- **THEN** the target note title is inserted as the link label.

### Requirement: FR-009 Undo and redo edits
The app SHALL undo and redo edits as described below.

#### Scenario: AC-009 Undo and redo edits
- **WHEN** an editable note has an available history step
- **THEN** toolbar actions or Ctrl+Z, Ctrl+Shift+Z and Ctrl+Y reverse or restore edits as applicable.

### Requirement: FR-010 Start fresh history after reopening
The app SHALL start fresh history after reopening as described below.

#### Scenario: AC-010 Start fresh history after reopening
- **WHEN** an edit is undone and the note is saved and reopened
- **THEN** the saved content reflects the undo and the reopened editor starts fresh history.

### Requirement: FR-011 Guard read-only formatting
The app SHALL guard read-only formatting as described below.

#### Scenario: AC-011 Guard read-only formatting
- **WHEN** a read-only note is opened
- **THEN** formatting and history controls cannot modify it.
