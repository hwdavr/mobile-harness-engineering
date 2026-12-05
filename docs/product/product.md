# Product — Notes App (Android & iOS)

Capability index and lifecycle tracker for the notes app. The Android app lives in
`android/` and the iOS app in `ios/`; both share this tracker,
`docs/product/requirements/`, and `sharedContracts/`.

| Section | Purpose |
|---------|---------|
| [Harness Feature Tracker](#harness-feature-tracker) | **Lifecycle source of truth** for every feature and bug-fix workspace. |

## Harness Feature Tracker

This table is the single lifecycle source of truth for every tracked feature and bug fix, in every execution mode and on both platforms. Agents must run `bash harness/scripts/check-feature-lifecycle.sh` before selecting work and after every tracker transition.

Lifecycle rules:

- Every feature or bug fix uses one stable dated workspace, `.scratch/<YYYY-MM-DD>-<feature-id>/`, for its entire lifecycle. Its specification is the feature block in `docs/product/requirements/<capability>.md`.
- Use only: `Planning`, `Awaiting specification approval`, `Awaiting implementation approval`, `In Progress`, `Blocked`, `To be reviewed`, `To be fixed`, `To be human reviewed`, or `Complete`.
- **Standard mode** (`standard-change`; `intent.md` with `**Mode**: standard`): the row is added at `In Progress` when `intent.md` is approved. `Complete` requires that `intent.md` to be `Archived` (development verified; post-merge acceptance is separate). Fast-mode changes (`quick-change`) get no row.
- **Single-change workspace** (bug fix, API contract update, or a legacy single-lane feature; no `feature_list.json`): its workflow moves the row to `In Progress` on plan approval and finishes it in the same session. `Complete` requires the workspace `summary.md`.
- **Sliced lane** (rigorous mode: one or more user stories; `feature_list.json`): `harness-planning` leaves the row at `Awaiting implementation approval` on plan approval; `sliced-lane-generator` moves it to `In Progress` and runs the slices. `To be reviewed`, `To be fixed`, `To be human reviewed`, and `Complete` require every slice in `feature_list.json` to be `passing`.
- `To be fixed` is set by the Evaluator when the overall score is below 5.0/5; the Generator then resolves every `code_review_{feature_id}.md` / `test_review_{feature_id}.md` finding before transitioning to `To be human reviewed`.
- The Markdown link label and target must both resolve to that exact `.scratch/` workspace.
- Several features may be `In Progress` at once when their workspaces and files do not overlap; record a dependency on another row as `Blocked` with the reason.
- Name the affected platform(s) (`Android`, `iOS`, or `Android + iOS`) in the Notes column.

<!-- HARNESS_TRACKER_START -->
| ID | Feature | Workspace | Status | Updated | Notes |
|---|---|---|---|---|---|
| onboarding-authentication | Onboarding and Authentication | [.scratch/2026-11-30-onboarding-authentication/](../../.scratch/2026-11-30-onboarding-authentication/) | To be reviewed | 2026-12-02 | Android + iOS. Implementation plan approved 2026-12-01; sliced lane US-1 and US-2 passing (documented exceptions in summary.md). Awaiting review; deltas not yet archived. |
| sample-tabs | Sample tab experience | [.scratch/2026-11-30-sample-tabs/](../../.scratch/2026-11-30-sample-tabs/) | Complete | 2026-12-01 | Android + iOS. Temporary launch experience with static sample content. |
| home-recent-previews | Home recent folders and note previews | [.scratch/2026-12-04-home-recent-previews/](../../.scratch/2026-12-04-home-recent-previews/) | To be reviewed | 2026-12-05 | Android + iOS. US-1 and US-2 pass; all 12 Home states are approved. Final test, requirement, and install evidence is in summary.md. |
| fix-home-preview-rendering | Home preview rendering corrections | [.scratch/2026-12-05-fix-home-preview-rendering/](../../.scratch/2026-12-05-fix-home-preview-rendering/) | Blocked | 2026-12-05 | Android + iOS. Implementation, UI verification, and testing are recorded; review fixes applied. Paused while fix-home-folder-filter is In Progress, because the shared iOS suite includes its RED tests. Resumes for Code Quality Fix, Install, and Review. |
| fix-home-folder-filter | Home All Notes card and folder note filter | [.scratch/2026-12-05-fix-home-folder-filter/](../../.scratch/2026-12-05-fix-home-folder-filter/) | In Progress | 2026-12-05 | Android + iOS. Restores home-tab FR-002: All Notes as the first, selected card and folder note filtering. Fix Plan and design approved 2026-12-05; implementation started in this round. |
<!-- HARNESS_TRACKER_END -->

## Capability Index

Each delivered capability is listed here; its requirements live in `requirements/`.

| Capability | Requirements |
|---|---|
| AI Summarization | [ai-summarization.md](requirements/ai-summarization.md) |
| App Navigation and Settings | [app-navigation-and-settings.md](requirements/app-navigation-and-settings.md) |
| Authentication and Session Persistence | [authentication.md](requirements/authentication.md) |
| Charts | [charts.md](requirements/charts.md) |
| Code Blocks | [code-blocks.md](requirements/code-blocks.md) |
| Comments and Mentions | [comments-and-mentions.md](requirements/comments-and-mentions.md) |
| Debug UI Automation | [debug-ui-automation.md](requirements/debug-ui-automation.md) |
| Developer Runtime API Routing | [developer-runtime-api-routing.md](requirements/developer-runtime-api-routing.md) |
| Document Blocks | [document-blocks.md](requirements/document-blocks.md) |
| Emoji | [emoji.md](requirements/emoji.md) |
| Folders and Collections | [folders-and-collections.md](requirements/folders-and-collections.md) |
| Folders Tab | [folders-tab.md](requirements/folders-tab.md) |
| Home Tab | [home-tab.md](requirements/home-tab.md) |
| Mermaid Diagrams | [mermaid-diagrams.md](requirements/mermaid-diagrams.md) |
| Note Editor | [note-editor.md](requirements/note-editor.md) |
| Note Export | [note-export.md](requirements/note-export.md) |
| Note Management | [note-management.md](requirements/note-management.md) |
| Note Sharing & Access Control | [note-sharing.md](requirements/note-sharing.md) |
| Notion Notes | [notion-notes.md](requirements/notion-notes.md) |
| Onboarding | [onboarding.md](requirements/onboarding.md) |
| Sample Tabs | [sample-tabs.md](requirements/sample-tabs.md) |
| Settings Tab | [settings-tab.md](requirements/settings-tab.md) |
| Tables | [tables.md](requirements/tables.md) |
| Voice Notes | [voice-notes.md](requirements/voice-notes.md) |
| Web Bookmarks | [web-bookmarks.md](requirements/web-bookmarks.md) |
