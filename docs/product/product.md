# Product — Notes App (Android & iOS)

Capability index and lifecycle tracker for the notes app. The Android app lives in
`android/NoteEditorAndroid/` and the iOS app in `ios/NoteEditorIOS/`; both share this tracker,
`docs/product/requirements/`, and `sharedContracts/`.

| Section | Purpose |
|---------|---------|
| [Harness Feature Tracker](#harness-feature-tracker) | **Lifecycle source of truth** for every feature and bug-fix workspace. |

## Harness Feature Tracker

This table is the single lifecycle source of truth for every feature and bug fix, in both delivery lanes and on both platforms. Agents must run `bash harness/scripts/check-feature-lifecycle.sh` before selecting work and after every tracker transition.

Lifecycle rules:

- Every feature or bug fix uses one stable dated workspace, `.scratch/<YYYY-MM-DD>-<feature-id>/`, for its entire lifecycle. Its specification is the feature block in `docs/product/requirements/<capability>.md`.
- Use only: `Planning`, `Awaiting specification approval`, `Awaiting implementation approval`, `In Progress`, `Blocked`, `To be reviewed`, `To be fixed`, `To be human reviewed`, or `Complete`.
- **Single lane** (no user stories; no `feature_list.json`): `harness-planning` moves the row to `In Progress` on plan approval and `single-lane-generator` finishes it in the same session. `Complete` requires the workspace `summary.md`.
- **Sliced lane** (two or more user stories; `feature_list.json`): `harness-planning` leaves the row at `Awaiting implementation approval` on plan approval; `sliced-lane-generator` moves it to `In Progress` and runs the slices. `To be reviewed`, `To be fixed`, `To be human reviewed`, and `Complete` require every slice in `feature_list.json` to be `passing`.
- `To be fixed` is set by the Evaluator when the overall score is below 5.0/5; the Generator then resolves every `code_review_{feature_id}.md` / `test_review_{feature_id}.md` finding before transitioning to `To be human reviewed`.
- The Markdown link label and target must both resolve to that exact `.scratch/` workspace.
- At most one feature may be `In Progress`.
- Name the affected platform(s) (`Android`, `iOS`, or `Android + iOS`) in the Notes column.

<!-- HARNESS_TRACKER_START -->
| ID | Feature | Workspace | Status | Updated | Notes |
|---|---|---|---|---|---|
<!-- HARNESS_TRACKER_END -->
