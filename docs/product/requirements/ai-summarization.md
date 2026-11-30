# AI Summarization

**Capability ID**: `ai-summarization`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Summarize note content on the device.

## Requirements

### Requirement: FR-001 Skip short content
The app SHALL skip short content as described below.

#### Scenario: AC-001 Skip short content
- **WHEN** the app evaluates a note with fewer than 400 characters of normalized text
- **THEN** it skips on-device summary generation.

### Requirement: FR-002 Summarize bounded input
The app SHALL summarize bounded input as described below.

#### Scenario: AC-002 Summarize bounded input
- **WHEN** the app generates a summary for an eligible long note
- **THEN** the summary uses at most the first 12,000 normalized characters.

### Requirement: FR-003 Present model availability
The app SHALL present model availability as described below.

#### Scenario: AC-003 Present model availability
- **WHEN** the model needs downloading, is downloading, or is unavailable
- **THEN** the app exposes the applicable download or unavailable state.

### Requirement: FR-004 Present a completed summary
The app SHALL present a completed summary as described below.

#### Scenario: AC-004 Present a completed summary
- **WHEN** the model returns a summary
- **THEN** the editor displays it in the summary panel.
