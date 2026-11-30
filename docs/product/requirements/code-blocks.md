# Code Blocks

**Capability ID**: `code-blocks`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Include readable code snippets in notes.

## Requirements

### Requirement: FR-001 Edit code in a dedicated block
The app SHALL edit code in a dedicated block as described below.

#### Scenario: AC-001 Edit code in a dedicated block
- **WHEN** the user chooses Code from Advanced blocks and enters a snippet
- **THEN** the snippet and language are retained with the note.

### Requirement: FR-002 Select syntax highlighting
The app SHALL select syntax highlighting as described below.

#### Scenario: AC-002 Select syntax highlighting
- **WHEN** the user chooses a supported language
- **THEN** the card displays that language with line numbers and language-specific highlighting where supported.

### Requirement: FR-003 Recover an unknown stored language
The app SHALL recover an unknown stored language as described below.

#### Scenario: AC-003 Recover an unknown stored language
- **WHEN** a previously saved code block declares an unknown language
- **THEN** the card uses Plain Text.

### Requirement: FR-004 Copy a snippet
The app SHALL copy a snippet as described below.

#### Scenario: AC-004 Copy a snippet
- **WHEN** the user taps Copy, including in a read-only note
- **THEN** the snippet is copied and the card shows feedback.

### Requirement: FR-005 Delete an editable code block
The app SHALL delete an editable code block as described below.

#### Scenario: AC-005 Delete an editable code block
- **WHEN** the user deletes the block
- **THEN** it is removed from the document and stays removed after save.
