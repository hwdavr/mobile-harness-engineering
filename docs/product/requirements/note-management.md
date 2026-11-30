# Note Management

**Capability ID**: `note-management`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Capture and organize individual notes.

## Requirements

### Requirement: FR-001 Create and reopen notes
The app SHALL create and reopen notes as described below.

#### Scenario: AC-001 Create and reopen notes
- **WHEN** an editable note is created and given a title or body
- **THEN** the saved title and body appear when it is reopened.

### Requirement: FR-002 Filter Home notes
The app SHALL filter Home notes as described below.

#### Scenario: AC-002 Filter Home notes
- **WHEN** All Notes, Shared, Favorites or a folder is selected
- **THEN** All Notes includes active and shared notes, Shared includes shared notes, Favorites includes favorited active notes, and a folder shows active notes assigned to it.

### Requirement: FR-003 Search note titles and bodies
The app SHALL search note titles and bodies as described below.

#### Scenario: AC-003 Search note titles and bodies
- **WHEN** a search term matches either a title or note content
- **THEN** the matching note is included in the results.

### Requirement: FR-004 Rename and favorite a note
The app SHALL rename and favorite a note as described below.

#### Scenario: AC-004 Rename and favorite a note
- **WHEN** the user renames an editable note or toggles its favorite state
- **THEN** the note displays the new title or favorite state.

### Requirement: FR-005 Move a note
The app SHALL move a note as described below.

#### Scenario: AC-005 Move a note
- **WHEN** the user selects a destination folder or the root
- **THEN** the note belongs to the selected destination.

### Requirement: FR-006 Remove notes from active lists
The app SHALL remove notes from active lists as described below.

#### Scenario: AC-006 Remove notes from active lists
- **WHEN** an editable note is deleted while offline
- **THEN** the note is marked deleted locally and its associated voice recordings are cleaned up.

### Requirement: FR-007 Preserve notes after server rejection
The app SHALL preserve notes after server rejection as described below.

#### Scenario: AC-007 Preserve notes after server rejection
- **WHEN** a delete request is rejected by the server
- **THEN** the app retains the local note instead of treating rejection as an offline deletion.
