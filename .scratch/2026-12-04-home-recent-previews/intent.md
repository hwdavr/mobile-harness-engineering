# home-recent-previews — Home recent folders and note previews

**Author**: requesting user
**Status**: Archived — 2026-12-05
**Input**: "Use [$harness-router](/Users/hwdavr/Projects/2026_NotesTakingApp/mobile-harness-engineering/.agents/skills/harness-router/SKILL.md) to implement the home tab other features, including the actual recent folder and whole note card preview based on the the pencil design \"Tab 1 - Home Notes - options closed\""

## Problem

The signed-in Home shows illustrative folder cards and only note titles, so its previews do not represent the user's actual folders and note content.

## Proposed Outcome

- Show real recent folders and note-card previews for the current account on Home, informed by the named design.

**Success criteria**

- **SC-001**: Both platforms show actual account folders in the agreed recent order and each folder’s actual note count, with no illustrative folder data.
- **SC-002**: Both platforms show actual note-card preview content from the current account; loading, empty, and failure outcomes are distinguishable.

## Affected Users and Systems

- **Users**: Signed-in Android and iOS users viewing Home.
- **Systems**: Home tab, authenticated account data and session.

| Capability | Delta file | Change |
|---|---|---|
| `home-tab` | `specs/home-tab.md` | ADDED FR-007 and FR-008 |

## Constraints

- Both Android and iOS; show one shared loading indicator and one shared failure with a single Retry for both sections.
- Both Android and iOS; use the named Home frame `UX/NotesApp.fig` node `0:4100` as the visual reference.
- Respect current session isolation and existing sign-in recovery. Never display a prior account's content after session change.
- The approved onboarding Home title-only behavior is a prerequisite being superseded; its change remains pending review and archive.

**Out of scope**

- Additional Home actions, note or folder editing, and unrelated tabs.

**Assumptions**

| # | Assumption | Risk if wrong |
|---|---|---|
| A1 | Preview cards remain read-only; existing tab navigation and error retry remain available. | Interaction expectations differ. |

## Open Questions

None.

## Clarifications

### Session 2026-12-04

- Q: Which platforms? → A: Android and iOS.
- Q: What folders and ordering? → A: Real folders ordered by recently updated.
- Q: Are additional Home actions included? → A: No.
- Q: Which notes should the grid show? → A: All account notes under “Notes” (home-tab.md#FR-008).
- Q: What makes a folder recent? → A: Its own last-updated time (home-tab.md#FR-007).
- Q: What fields belong in a note-card preview? → A: Title and body excerpt only (home-tab.md#FR-008).
- Q: How should Home load folders and notes and recover from a failure? → A: They use one shared API load with one shared loading indicator and one Retry, like the existing retry screens (home-tab.md#FR-007 and FR-008).
- User request: “The folder need to display the note counts” (home-tab.md#FR-007).
- Q: Should folder counts include only direct notes or notes in subfolders as well? → A: “In the subfolders also”; include available account notes at any descendant depth, once per folder count (home-tab.md#FR-007).

## Review Checklist

- [x] No open questions remain here, in `design.md`, or in `specs/`.
- [x] The capability table matches the files in `specs/`.
- [x] Success criteria are measurable and technology-agnostic.
- [x] Scope and assumptions are explicit; no implementation details.
