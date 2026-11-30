# Mermaid Diagrams

**Capability ID**: `mermaid-diagrams`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Write and inspect diagrams in notes.

## Requirements

### Requirement: FR-001 Insert Mermaid blocks
The app SHALL insert Mermaid blocks as described below.

#### Scenario: AC-001 Insert Mermaid blocks
- **WHEN** the user chooses Mermaid from Advanced blocks
- **THEN** an editable diagram block is inserted in the note.

### Requirement: FR-002 Choose a source template
The app SHALL choose a source template as described below.

#### Scenario: AC-002 Choose a source template
- **WHEN** the user chooses Flowchart, Sequence, Class or State
- **THEN** the corresponding starter source is placed in the editor.

### Requirement: FR-003 Render diagram source
The app SHALL render diagram source as described below.

#### Scenario: AC-003 Render diagram source
- **WHEN** the user switches from source editing to chart view
- **THEN** valid source renders locally and invalid source displays an error.

### Requirement: FR-004 Inspect a diagram at scale
The app SHALL inspect a diagram at scale as described below.

#### Scenario: AC-004 Inspect a diagram at scale
- **WHEN** the user opens the fullscreen viewer
- **THEN** the viewer provides zoom and fit controls.

### Requirement: FR-005 Reuse diagram content
The app SHALL reuse diagram content as described below.

#### Scenario: AC-005 Reuse diagram content
- **WHEN** the user chooses copy or SVG sharing in the viewer
- **THEN** the source can be copied or the diagram shared as SVG.

### Requirement: FR-006 Protect read-only diagrams
The app SHALL protect read-only diagrams as described below.

#### Scenario: AC-006 Protect read-only diagrams
- **WHEN** a read-only note contains a diagram
- **THEN** the viewer remains available and source edits are disabled.
