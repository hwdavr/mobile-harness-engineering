# Note Export

**Capability ID**: `note-export`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Save and share notes in portable formats.

## Requirements

### Requirement: FR-001 Choose export format
The app SHALL choose export format as described below.

#### Scenario: AC-001 Choose export format
- **WHEN** the user opens the export screen
- **THEN** Markdown and PDF are available and Markdown is selected initially.

### Requirement: FR-002 Save through the Android document picker
The app SHALL save through the Android document picker as described below.

#### Scenario: AC-002 Save through the Android document picker
- **WHEN** the user chooses an export format and destination
- **THEN** the export is written to the selected destination.

### Requirement: FR-003 Package charts in Markdown
The app SHALL package charts in Markdown as described below.

#### Scenario: AC-003 Package charts in Markdown
- **WHEN** a note with a chart is exported to Markdown
- **THEN** the export is a ZIP with relative PNG references where renderable and a table fallback.

### Requirement: FR-004 Render printable chart output
The app SHALL render printable chart output as described below.

#### Scenario: AC-004 Render printable chart output
- **WHEN** a note with charts is exported to PDF
- **THEN** charts are rendered in the PDF or represented by fallback data when rendering is unavailable.

### Requirement: FR-005 Preserve formulas across export formats
The app SHALL preserve formulas across export formats as described below.

#### Scenario: AC-005 Preserve formulas across export formats
- **WHEN** a note with inline formulas is exported
- **THEN** Markdown preserves formula source and PDF uses the rendered representation.

### Requirement: FR-006 Report export exceptions
The app SHALL report export exceptions as described below.

#### Scenario: AC-006 Report export exceptions
- **WHEN** writing the export throws an error
- **THEN** the export screen exposes an error instead of reporting success.
