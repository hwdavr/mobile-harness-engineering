# Home Tab

**Capability ID**: `home-tab`
**Updated**: 2026-11-30

> Reconstructed from the current Android implementation. Runtime verification has not been rerun for this specification.

## User goal

Find, open and create notes from Home.

## Requirements

### Requirement: FR-001 Display notes on Home
The app SHALL show note cards for the selected Home filter.

#### Scenario: AC-001 Initial list
- **WHEN** the user opens Home
- **THEN** All Notes is selected and active and shared notes appear as cards with a title and preview.

#### Scenario: AC-002 Open a note
- **WHEN** the user selects a note card
- **THEN** the note opens in the editor.

#### Scenario: AC-003 Loading and empty states
- **WHEN** the initial synchronization is in progress
- **THEN** Home shows a loading indicator.
- **AND** after loading, an empty list shows an empty state.

### Requirement: FR-002 Filter notes
The app SHALL offer All Notes, Favorites, Shared and available folder filters.

#### Scenario: AC-004 Select a filter
- **WHEN** the user selects Shared, Favorites or a folder
- **THEN** Home displays the matching notes according to [Note Management FR-002](note-management.md).

### Requirement: FR-003 Search displayed notes
The app SHALL filter the selected Home list by title or displayed preview, ignoring case.

#### Scenario: AC-005 Matching search
- **WHEN** the user enters a search query matching a displayed note's title or preview
- **THEN** the matching note remains in the list.

#### Scenario: AC-006 No search matches
- **WHEN** the search finds no notes
- **THEN** Home displays the search empty state.

### Requirement: FR-004 Create a note
The app SHALL offer text-note and recording entry points from Home.

#### Scenario: AC-007 Create text note
- **WHEN** the user opens the create menu and selects a text note
- **THEN** the note editor opens for a new note.

#### Scenario: AC-008 Record note
- **WHEN** the user selects the recording action
- **THEN** the app starts the Home recording flow described in [Voice Notes FR-001](voice-notes.md).

### Requirement: FR-005 Refresh Home
The app SHALL let the user refresh the Home list.

#### Scenario: AC-009 Pull to refresh
- **WHEN** the user pulls to refresh
- **THEN** Home shows refresh progress while synchronizing folders and notes.

### Requirement: FR-006 Manage accessible notes
The app SHALL provide available quick actions for a note and respect its access permissions.

#### Scenario: AC-010 Delete confirmation
- **WHEN** the user chooses to delete an editable note
- **THEN** the app asks for confirmation before deleting it.

#### Scenario: AC-011 Read-only note
- **WHEN** the user opens actions for a read-only shared note
- **THEN** mutation actions are omitted as described in [Note Sharing FR-005](note-sharing.md).
