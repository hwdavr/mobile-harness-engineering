# UI Contract — Home recent folders and note previews

**Project design system**: `docs/product/design_system.md`
**Related spec**: `design.md` Screen States and `specs/home-tab.md`
**Reference status**: Approved — requesting user, 2026-12-04; promoted source, lint failure retained

## Research Decisions

- iOS `Views/Sample/HomeScreen.swift` and Android Home implementation show the existing tab shell, illustrative folders and title cards; the approved onboarding contract records corresponding Home states. This change replaces illustrative content.
- Visual reference: `UX/NotesApp.fig` node `0:4100`, 390x844; existing source is preserved.
- No editable inputs on Home; search is a read-only visual preview. No IME coverage applies.
- Design-system exceptions: None approved. Both component registries are empty.
- Product decisions: actual folders ordered by their own update time, each with a localized recursive note count including zero; all account notes; title and body only; cards read-only; no additional actions.

- Unselected navigation text uses textPrimary. Selected Home text is white on the design-system primary background, measuring 5.06:1. Search placeholder and mint-card body use textSecondary, measuring at least 4.94:1 on their respective surfaces.

## Screen States

| Screen | State ID | Design source | Design node ID | Design node role | Design image | Viewport | Required regions | State controls | Reused components | Runtime fixture | Plan stage |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Home | loading | UX/NotesApp.fig | 0:5121 | screen-frame | design/fidelity_home_loading.png | 390x844 | primary-content; state-controls; persistent-controls; system-status-bar; recent-folders; folder-skeletons; shared-loading; tab-navigation | decorative folder shimmer and one centered shared Home previews loading indicator; Home selected; Home, Folders and Settings enabled | None — no registered common components | home_recent_loading | UI-01 |
| Home | populated | UX/NotesApp.fig | 0:5178 | screen-frame | design/fidelity_home_populated.png | 390x844 | primary-content; state-controls; persistent-controls; system-status-bar; recent-folders; notes; tab-navigation | actual folders with recursive note counts and note previews; Home selected; Home, Folders and Settings enabled | None — no registered common components | home_recent_populated | UI-02 |
| Home | empty-folders | UX/NotesApp.fig | 0:5273 | screen-frame | design/fidelity_home_empty_folders.png | 390x844 | primary-content; state-controls; persistent-controls; system-status-bar; recent-folders; notes; tab-navigation | folder empty message and note previews; Home selected; Home, Folders and Settings enabled | None — no registered common components | home_recent_empty_folders | UI-03 |
| Home | empty-notes | UX/NotesApp.fig | 0:5338 | screen-frame | design/fidelity_home_empty_notes.png | 390x844 | primary-content; state-controls; persistent-controls; system-status-bar; recent-folders; notes; tab-navigation | folder previews with zero note counts and note empty message; Home selected; Home, Folders and Settings enabled | None — no registered common components | home_recent_empty_notes | UI-04 |
| Home | load-error | UX/NotesApp.fig | 0:5513 | screen-frame | design/fidelity_home_load_error.png | 390x844 | primary-content; state-controls; persistent-controls; system-status-bar; shared-error; tab-navigation | one shared error and Retry; Home selected; Home, Folders and Settings enabled | None — no registered common components | home_recent_load_error | UI-05 |
| Home | note-with-empty-body | UX/NotesApp.fig | 0:5419 | screen-frame | design/fidelity_home_note_with_empty_body.png | 390x844 | primary-content; state-controls; persistent-controls; system-status-bar; recent-folders; notes; tab-navigation | folder previews with recursive note counts; title-only note card; Home selected; Home, Folders and Settings enabled | None — no registered common components | home_recent_note_with_empty_body | UI-06 |

## System Chrome

- Status bar height: 62 dp, as measured in the existing Home contract.
- Dim scrim states: None.

## State Details

On both platforms, localize copy, expose loading and errors semantically, use stable test identifiers, and keep interactive targets at least 48 × 48. Respect safe areas, support screen readers, RTL, larger type, wrapping and scrolling. One API supplies both folder and note previews. A single Home loading indicator covers both. A failed shared load shows one error and Retry; retry reloads both folders and notes and returns to the shared loading state. Session change removes prior account content immediately and rejects stale results (AC-020). Switching tabs within a session preserves content (AC-023).

### UI-01 — loading

- Requirements: home-tab.md#FR-007, home-tab.md#FR-008, AC-012, AC-016.
- Entry/exit and selected controls: signed-in Home displays this state from its fixture; loading resolves to populated, empty or error; Home selected, tabs switch screens. Retry reloads both folders and notes through the shared request.
- Primary content and deterministic values: Folders and notes pending; decorative folder skeletons and centered “Loading your previews…”.
- State controls: decorative noninteractive folder skeletons and one shared Home previews loading indicator; no retry in this state.
- Persistent controls: Home, Folders, Settings tab navigation enabled; inactive secondary sample controls remain inactive.
- Exact copy and interactions: “Loading your previews…”; one shared loading indicator represents both folders and notes.. Folder and note cards do not navigate or filter.
- Accessibility/responsive behavior: semantic headings, read-only cards, announced status; 48 dp targets, wrapping and scroll with font scaling.
- Visual anchors and icon identities: show “Recent Folders” with four decorative skeleton tiles in the existing strip; center the shared indicator and label below it; retain the Home search row, floating plus, background and bottom navigation.
- Design-system exception: None.
- Pen export check: OpenPencil candidate rendered and inspected; source-matching lint findings remain, see design/promoted-check.log.

### UI-02 — populated

- Requirements: home-tab.md#FR-007, home-tab.md#FR-008, AC-013, AC-017, AC-022, AC-023, AC-024, AC-025.
- Entry/exit and selected controls: signed-in Home displays this state from its fixture; loading resolves to populated, empty or error; Home selected, tabs switch screens. Retry reloads both folders and notes through the shared request.
- Primary content and deterministic values: Folders ordered newest first: Ideas 3 notes (one direct, two in a nested subfolder), Work 1 note (direct), Travel 0 notes, Personal 0 notes; four account note cards including Untitled note.
- State controls: actual folders and note previews; read-only cards; no retry in this state.
- Persistent controls: Home, Folders, Settings tab navigation enabled; inactive secondary sample controls remain inactive.
- Exact copy and interactions: “Recent Folders”, “Notes”; Folders ordered newest first: Ideas 3 notes (one direct, two in a nested subfolder), Work 1 note (direct), Travel 0 notes, Personal 0 notes; four account note cards including Untitled note. Folder and note cards do not navigate or filter.
- Accessibility/responsive behavior: semantic headings, read-only cards, announced status; 48 dp targets, wrapping and scroll with font scaling.
- Visual anchors and icon identities: follow the source Home frame's folder strip above note grid and bottom navigation; use folder and note shapes, not invented status iconography.
- Design-system exception: None.
- Pen export check: OpenPencil candidate rendered and inspected; source-matching lint findings remain, see design/promoted-check.log.

### UI-03 — empty-folders

- Requirements: home-tab.md#FR-007, home-tab.md#FR-008, AC-014.
- Entry/exit and selected controls: signed-in Home displays this state from its fixture; loading resolves to populated, empty or error; Home selected, tabs switch screens. Retry reloads both folders and notes through the shared request.
- Primary content and deterministic values: No folders; “No folders yet.”; four note cards with titles and body excerpts, including Untitled note.
- State controls: folder empty message and note previews; read-only cards; no retry in this state.
- Persistent controls: Home, Folders, Settings tab navigation enabled; inactive secondary sample controls remain inactive.
- Exact copy and interactions: “Recent Folders”, “Notes”; No folders; “No folders yet.”; four note cards with titles and body excerpts, including Untitled note. Folder and note cards do not navigate or filter.
- Accessibility/responsive behavior: semantic headings, read-only cards, announced status; 48 dp targets, wrapping and scroll with font scaling.
- Visual anchors and icon identities: follow the source Home frame's folder strip above note grid and bottom navigation; use folder and note shapes, not invented status iconography.
- Design-system exception: None.
- Pen export check: OpenPencil candidate rendered and inspected; source-matching lint findings remain, see design/promoted-check.log.

### UI-04 — empty-notes

- Requirements: home-tab.md#FR-007, home-tab.md#FR-008, AC-018, AC-025.
- Entry/exit and selected controls: signed-in Home displays this state from its fixture; loading resolves to populated, empty or error; Home selected, tabs switch screens. Retry reloads both folders and notes through the shared request.
- Primary content and deterministic values: Folders Ideas, Work, Travel and Personal, each 0 notes; “No notes yet.”.
- State controls: folder previews and note empty message; read-only cards; no retry in this state.
- Persistent controls: Home, Folders, Settings tab navigation enabled; inactive secondary sample controls remain inactive.
- Exact copy and interactions: “Recent Folders”, “Notes”; Folders Ideas, Work, Travel and Personal, each 0 notes; “No notes yet.”. Folder and note cards do not navigate or filter.
- Accessibility/responsive behavior: semantic headings, read-only cards, announced status; 48 dp targets, wrapping and scroll with font scaling.
- Visual anchors and icon identities: follow the source Home frame's folder strip above note grid and bottom navigation; use folder and note shapes, not invented status iconography.
- Design-system exception: None.
- Pen export check: OpenPencil candidate rendered and inspected; source-matching lint findings remain, see design/promoted-check.log.

### UI-05 — load-error

- Requirements: home-tab.md#FR-007, home-tab.md#FR-008, AC-015, AC-019.
- Entry/exit and selected controls: shared Home load fails while signed in; Retry starts a new shared load, showing loading before results or error; Home selected and tabs enabled.
- Primary content and deterministic values: shared load fails with no account content displayed.
- State controls: one enabled `home_retry` button.
- Persistent controls: Home, Folders, Settings tabs; inactive secondary sample controls remain inactive.
- Exact copy and interactions: “Couldn’t load your previews.” and “Retry”; Retry reloads both folders and notes.
- Accessibility/responsive behavior: announce error; label Retry; 48 dp minimum target; wrapping and safe-area scrolling.
- Visual anchors and icon identities: center message and Retry as a single group in the shared content area; retain search, floating plus, background and bottom navigation.
- Design-system exception: None approved.
- Pen export check: OpenPencil candidate rendered and inspected; source-matching lint findings remain, see design/promoted-check.log.

### UI-06 — note-with-empty-body

- Requirements: home-tab.md#FR-007, home-tab.md#FR-008, AC-021, AC-024, AC-025.
- Entry/exit and selected controls: signed-in Home displays this state from its fixture; loading resolves to populated, empty or error; Home selected, tabs switch screens. Retry reloads both folders and notes through the shared request.
- Primary content and deterministic values: Folders Ideas 3 notes, Work 1 note, Travel 0 notes, Personal 0 notes; note Empty body with no excerpt.
- State controls: folder previews; title-only note card; read-only cards; no retry in this state.
- Persistent controls: Home, Folders, Settings tab navigation enabled; inactive secondary sample controls remain inactive.
- Exact copy and interactions: “Recent Folders”, “Notes”; Folders Ideas 3 notes, Work 1 note, Travel 0 notes, Personal 0 notes; note Empty body with no excerpt. Folder and note cards do not navigate or filter.
- Accessibility/responsive behavior: semantic headings, read-only cards, announced status; 48 dp targets, wrapping and scroll with font scaling.
- Visual anchors and icon identities: follow the source Home frame's folder strip above note grid and bottom navigation; use folder and note shapes, not invented status iconography.
- Design-system exception: None.
- Pen export check: OpenPencil candidate rendered and inspected; source-matching lint findings remain, see design/promoted-check.log.

### Folder counts

- Each real folder card shows a localized singular or plural note count directly under its name, including zero. Each count includes available notes in the folder and its descendants at any depth, each note counted once per folder. The folder title and count share a fixed 16 dp leading inset; the folder icon remains centered. Count labels use the reference 12-point regular typography and 2 dp gap with the design-system textPrimary token for contrast.

### Loading shimmer behavior

- The static design export captures one moment of a soft highlight slanted from upper left to lower right sweeping across the folder skeletons from left to right while the shared request is pending. The skeletons are decorative, never actionable or focusable, and hidden from accessibility services; announce the single shared loading status once. With reduced motion enabled, show stationary skeletons without shimmer. Remove them when loading resolves.

## Planning Handoff

Map each UI stage to implementation and test plans, including separate structural checks and review captures. Approved source references have been extracted after promotion; lint failure remains documented.
