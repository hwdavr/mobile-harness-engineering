# home-recent-previews — Design

**Lane**: sliced

## User Scenarios

### US-1 — See recent folders (Priority: P1)

A signed-in user sees their own recent folders on Home.

**Why this priority**: Replaces misleading illustrative folder content with actual account data.
**Independent Test**: Load an account with differently updated folders and verify the strip, recursive note counts including zero, and its empty and failure outcomes.
**Requirements**: home-tab.md#FR-007

### US-2 — Read note-card previews (Priority: P1)

A signed-in user sees their real notes as previews on Home.

**Why this priority**: Makes existing title-only cards useful as previews.
**Independent Test**: Load notes with distinct content and verify their cards, empty and failure outcomes.
**Requirements**: home-tab.md#FR-008

## Key Entities

- **Folder**: An account folder with a name, an update time, and contained notes.
- **Note**: An account note with a title, body, update time, and optional folder.

## Screen States

| Screen | State ID | Requirement | Acceptance Criteria |
|---|---|---|---|
| Home | loading | FR-007, FR-008 | AC-012, AC-016 |
| Home | populated | FR-007, FR-008 | AC-013, AC-017, AC-024, AC-025 |
| Home | empty-folders | FR-007 | AC-014 |
| Home | empty-notes | FR-008 | AC-018 |
| Home | load-error | FR-007, FR-008 | AC-015, AC-019 |
| Home | note-with-empty-body | FR-008 | AC-021 |

## Product Decisions

| Decision | Chosen | Alternatives considered | Reason |
|---|---|---|---|
| Actions | No additional Home actions | Open or filter from preview cards | User excluded additional Home actions. |
| Notes shown | All account notes under “Notes” | Notes only from the most recent folder | User decision; folder selection is outside scope. |
| Folder recency | Folder’s own last-updated time | Latest change to a descendant | User decision. |
| Folder count | Visible, pluralized count of available account notes in each folder and all its subfolders, including zero; count each note once per folder | Direct notes only | User selected inclusion of notes in subfolders. |
| Card fields | Title and body excerpt | Include folder and update time | User decision. |
| Loading and recovery | One shared Home loading indicator and one failure state with a single Retry for both sections | Separate section loading or error states | User clarified the content shares one API load. |

## Review Checklist

- [x] Each independent story lists its requirements.
- [x] Every UI state the requirements imply is listed under Screen States.
- [x] No implementation details.
