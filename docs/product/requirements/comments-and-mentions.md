# Comments and Mentions

**Capability ID**: `comments-and-mentions`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Discuss note content and refer to related items.

## Requirements

### Requirement: FR-001 Open block discussion
The app SHALL open block discussion as described below.

#### Scenario: AC-001 Open block discussion
- **WHEN** the user taps the editor’s @ action for an active text block
- **THEN** the discussion opens for that block with mention entry ready.

### Requirement: FR-002 Submit nonblank comments
The app SHALL submit nonblank comments as described below.

#### Scenario: AC-002 Submit nonblank comments
- **WHEN** the user sends a comment with surrounding whitespace
- **THEN** the trimmed comment is sent and the composer is cleared; whitespace-only input is ignored.

### Requirement: FR-003 Complete an active mention
The app SHALL complete an active mention as described below.

#### Scenario: AC-003 Complete an active mention
- **WHEN** the user types a mention and chooses a suggestion
- **THEN** the active token is replaced with the chosen date, eligible collaborator or other-note suggestion.

### Requirement: FR-004 Keep comments available during a refresh failure
The app SHALL keep comments available during a refresh failure as described below.

#### Scenario: AC-004 Keep comments available during a refresh failure
- **WHEN** comment refresh cannot reach the service
- **THEN** cached comments remain visible.
