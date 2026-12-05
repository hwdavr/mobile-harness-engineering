# Home Tab

**Capability ID**: `home-tab`
**Updated**: 2026-12-05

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

### Requirement: FR-007 Show real recent folders
The Android and iOS apps SHALL show the current account's actual recently updated folders on Home with a visible note count for each folder.

#### Scenario: AC-012 Loading Home content
- **WHEN** Home loads the current account’s folders and notes
- **THEN** it shows one shared loading indicator for both sections.

#### Scenario: AC-013 Display folders
- **WHEN** folders are available for the current account
- **THEN** Home shows their actual names in recently updated order.
- **AND** they are ordered newest first by each folder’s own last-updated time.

#### Scenario: AC-014 No folders
- **WHEN** the current account has no available folders
- **THEN** Home indicates that no folders are available instead of showing sample folders.

#### Scenario: AC-015 Shared Home load failure
- **WHEN** the shared Home content load fails while the user remains signed in
- **THEN** Home shows one failure state with a single Retry for both folders and notes.

#### Scenario: AC-024 Folder note count
- **GIVEN** a displayed folder contains available account notes directly or in subfolders at any depth
- **WHEN** Home displays the folder
- **THEN** its card shows the number of those notes with a correctly pluralized label.
- **AND** each note is counted once in that folder’s total.

#### Scenario: AC-025 Empty folder note count
- **GIVEN** a displayed folder and all its subfolders contain no available account notes
- **WHEN** Home displays the folder
- **THEN** its card shows a zero note count with a correctly pluralized label.

### Requirement: FR-008 Show real note-card previews
The Android and iOS apps SHALL show the current account's available notes as read-only Home card previews.

#### Scenario: AC-016 Shared loading indication
- **WHEN** Home loads the current account’s notes and folders
- **THEN** the same single loading indicator covers both sections.

#### Scenario: AC-017 Display note previews
- **WHEN** notes are available for the current account
- **THEN** Home shows all available account notes under “Notes” as cards with each actual title and a body excerpt.
- **AND** cards do not include folder names or update times.

#### Scenario: AC-018 No notes
- **WHEN** the current account has no available notes
- **THEN** Home shows the note empty state without illustrative note cards.

#### Scenario: AC-019 Retry the shared load
- **GIVEN** the shared Home load has failed and the user remains signed in
- **WHEN** the user selects the single Retry
- **THEN** Home starts a new load for both folders and notes, shows the shared loading indicator, and displays the resulting content, empty states, or shared failure.

#### Scenario: AC-020 Session changes
- **WHEN** the active session ends or changes while Home content is visible or loading
- **THEN** prior-account folder and note previews are no longer displayed and pending prior-account results cannot appear.

#### Scenario: AC-021 Empty note body
- **WHEN** an available note has no body text
- **THEN** its card shows the title without invented preview content.

#### Scenario: AC-022 Blank note title
- **WHEN** an available note has a blank title
- **THEN** its card displays “Untitled note”.

#### Scenario: AC-023 Retain same-session content
- **GIVEN** Home has loaded account content
- **WHEN** the user selects another tab and returns within the same session
- **THEN** the same account’s content remains visible.
