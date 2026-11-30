# Emoji

**Capability ID**: `emoji`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Insert emoji into notes.

## Requirements

### Requirement: FR-001 Search the emoji catalog
The app SHALL search the emoji catalog as described below.

#### Scenario: AC-001 Search the emoji catalog
- **WHEN** the user enters text in emoji search
- **THEN** matching localized names or keywords are shown, with a clearable empty state for no matches.

### Requirement: FR-002 Choose an emoji variant
The app SHALL choose an emoji variant as described below.

#### Scenario: AC-002 Choose an emoji variant
- **WHEN** a skin-tone variant is selected for an eligible item
- **THEN** the exact selected Unicode sequence is inserted.

### Requirement: FR-003 Insert at the cursor or range
The app SHALL insert at the cursor or range as described below.

#### Scenario: AC-003 Insert at the cursor or range
- **WHEN** the user picks an emoji in an editable note
- **THEN** the emoji replaces the selection, is inserted at the cursor, or is placed in a new paragraph when there is no active text target.

### Requirement: FR-004 Retain recent selections
The app SHALL retain recent selections as described below.

#### Scenario: AC-004 Retain recent selections
- **WHEN** a previously used emoji is inserted again
- **THEN** it moves to the front of Recent without a duplicate, with at most 20 retained across app recreation.

### Requirement: FR-005 Disable emoji edits in read-only notes
The app SHALL disable emoji edits in read-only notes as described below.

#### Scenario: AC-005 Disable emoji edits in read-only notes
- **WHEN** the user views a read-only note
- **THEN** the emoji control cannot insert content.
