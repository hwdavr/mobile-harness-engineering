# Web Bookmarks

**Capability ID**: `web-bookmarks`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from implementation; the tracker records this feature as awaiting review.

## User goal

Save a web address in a note and revisit it later.

## Requirements

### Requirement: FR-001 Validate bookmark addresses
The app SHALL accept only absolute HTTP or HTTPS bookmark addresses with a host, no embedded credentials or internal whitespace, and at most 2,048 characters after trimming surrounding whitespace.

#### Scenario: AC-001 Valid address
- **WHEN** the user saves an address with surrounding whitespace
- **THEN** the saved address excludes the surrounding whitespace.

#### Scenario: AC-002 Invalid address
- **WHEN** the address is blank, malformed, missing its host, uses another scheme, contains credentials or internal whitespace, or exceeds the length limit
- **THEN** Save is disabled and the address cannot be saved.

### Requirement: FR-002 Resolve bookmark details
The app SHALL attempt to obtain page details when a new or changed HTTPS address is saved.

#### Scenario: AC-003 Details unavailable
- **WHEN** the address uses HTTP or HTTPS page details cannot be obtained
- **THEN** the bookmark is saved with the address host as its title and an empty description.

#### Scenario: AC-004 Unchanged address
- **WHEN** the user saves an existing bookmark without changing its address
- **THEN** its existing title and description are retained.

### Requirement: FR-003 Place and save bookmarks
The app SHALL insert a new bookmark after the focused block, or at the end of the note when no block is focused, and save the updated note.

#### Scenario: AC-005 Insert bookmark
- **GIVEN** an editable note with a focused block
- **WHEN** the user saves a new bookmark
- **THEN** the bookmark is inserted immediately after that block.

#### Scenario: AC-006 No focused block
- **WHEN** a new bookmark is saved with no focused block
- **THEN** it is appended to the note.

### Requirement: FR-004 Edit existing bookmarks
The app SHALL update an existing bookmark in place when the user saves changes to it.

#### Scenario: AC-007 Edit bookmark
- **GIVEN** an editable note with a saved bookmark
- **WHEN** the user changes its address and saves
- **THEN** the existing bookmark is updated in its current position.

### Requirement: FR-005 Preserve unfinished address input
The app SHALL restore the bookmark address draft when the bookmark editor is recreated.

#### Scenario: AC-008 Recreate editor
- **GIVEN** an unfinished address draft
- **WHEN** the bookmark editor is recreated
- **THEN** the draft remains available for editing.

### Requirement: FR-006 Respect note access
The app SHALL prevent bookmark changes in a read-only note.

#### Scenario: AC-009 Read-only note
- **GIVEN** a read-only note
- **WHEN** a bookmark update is attempted
- **THEN** the note is not changed.

### Requirement: FR-007 Open bookmarks in a browser
The app SHALL offer to open a saved bookmark in an external browser, including from a read-only note.

#### Scenario: AC-010 Open a supported address
- **WHEN** the user chooses Open on a bookmark with a valid address and a compatible browser is available
- **THEN** the browser is launched with the saved address.

#### Scenario: AC-011 Browser unavailable
- **WHEN** the app cannot launch the bookmark address
- **THEN** the editor shows browser-opening feedback.

### Requirement: FR-008 Confirm bookmark deletion
The app SHALL require confirmation before removing a bookmark from an editable note.

#### Scenario: AC-012 Cancel or confirm deletion
- **WHEN** the user selects Delete from the bookmark actions
- **THEN** the editor prompts for confirmation.
- **AND** dismissing the prompt retains the bookmark while confirming removes it.
