# Home Tab — delta

## ADDED Requirements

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
