# Folders and Collections

**Capability ID**: `folders-and-collections`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Organize notes into folders and collections.

## Requirements

### Requirement: FR-001 Browse the folder tree
The app SHALL browse the folder tree as described below.

#### Scenario: AC-001 Browse the folder tree
- **WHEN** the user opens a folder collection
- **THEN** direct child folders and notes are listed.

### Requirement: FR-002 Search owned and shared items
The app SHALL search owned and shared items as described below.

#### Scenario: AC-002 Search owned and shared items
- **WHEN** the user searches from Folders
- **THEN** matching owned and shared items are included.

### Requirement: FR-003 Create and rename folders
The app SHALL create and rename folders as described below.

#### Scenario: AC-003 Create and rename folders
- **WHEN** the user submits a folder name in the selected parent
- **THEN** the folder appears there with its saved name.

### Requirement: FR-004 Move folders safely
The app SHALL move folders safely as described below.

#### Scenario: AC-004 Move folders safely
- **WHEN** the user opens the destination picker for a folder
- **THEN** that folder and its descendants are excluded.

### Requirement: FR-005 Archive a folder subtree
The app SHALL archive a folder subtree as described below.

#### Scenario: AC-005 Archive a folder subtree
- **WHEN** the user deletes a folder
- **THEN** the folder, descendant folders and contained notes are removed from the active tree.

### Requirement: FR-006 Browse Favorites and Archive
The app SHALL browse Favorites and Archive as described below.

#### Scenario: AC-006 Browse Favorites and Archive
- **WHEN** the user opens either collection
- **THEN** Favorites shows favorite folders and notes, and Archive shows archived folders and notes.

### Requirement: FR-007 Save a folder description
The app SHALL save a folder description as described below.

#### Scenario: AC-007 Save a folder description
- **WHEN** the user edits and saves a folder description
- **THEN** surrounding whitespace is trimmed and the description is saved, or a save error is shown if the update fails.

### Requirement: FR-008 Suggest an existing folder
The app SHALL suggest an existing folder as described below.

#### Scenario: AC-008 Suggest an existing folder
- **WHEN** an eligible note has a matching folder or a categorization result
- **THEN** the suggestion refers to an existing folder and requires a user decision.
