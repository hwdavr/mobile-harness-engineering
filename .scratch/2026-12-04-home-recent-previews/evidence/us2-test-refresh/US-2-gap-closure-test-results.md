# US-2 Test gap closure — 2026-12-05

Scope was limited to production-entry loading/retry/session/tab journeys and production repository hierarchy mapping. No app production source, approved plan, or `feature_list.json` was changed. The shared `home-preview-items.json` US-1 scenario remains unchanged; deep/cycle rows are derived from it in each platform integration test. A separate held-retry and loaded-account-change case was added to `notes-authenticated-titles.json`.

## Changed test sources

- `android/app/src/androidTest/java/com/example/notesapp/AuthenticatedHomeJourneyTest.kt`
- `android/app/src/test/java/com/example/notesapp/NotesSessionIntegrationTest.kt`
- `ios/NotesTakingAppiOSUITests/AuthenticatedHomeJourneyTests.swift`
- `ios/NotesTakingAppiOSTests/NotesSessionIntegrationTests.swift`
- `sharedContracts/test-scenarios/notes-authenticated-titles.json`

## Executed tests and gates

| Command | Exit | Result / evidence |
|---|---:|---|
| From `android/`: `./gradlew :app:testDebugUnitTest --rerun-tasks --tests 'com.example.notesapp.NotesSessionIntegrationTest.testHomePreviewCountsDeepDescendantsOnceAndTerminatesFolderCycles'` | 0 | 1 test passed. `android-unit/TEST-com.example.notesapp.NotesSessionIntegrationTest.xml` |
| From `android/`: `ANDROID_SERIAL=emulator-5554 bash harness/scripts/run-android-instrumented-tests.sh --class com.example.notesapp.AuthenticatedHomeJourneyTest#testNoteManagementLoadNoteTitles --class com.example.notesapp.AuthenticatedHomeJourneyTest#testNoteManagementRetryLoadingTitles --class com.example.notesapp.AuthenticatedHomeJourneyTest#tabReturnPreservesContent --output-dir ../.scratch/2026-12-04-home-recent-previews/evidence/us2-test-refresh/android-instrumented` | 0 | 3/3 passed on emulator-5554. Covers one shared production loading indicator, user Retry gesture with held loading→resolved transition, and populated Home content after tab return. Runner log/XML in `android-instrumented/`. |
| From `ios/`: `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,id=C0351C0A-64C8-4452-B61A-1C9EE498F831' -parallel-testing-enabled NO -derivedDataPath Build test -only-testing:NotesTakingAppiOSTests/NotesSessionIntegrationTests` | 0 | 7/7 passed on iPhone 17 Pro / iOS 26.5, including deep descendants, duplicate IDs, and cyclic parent links. Summary: `ios-notes-session-integration-summary.json`; xcresult: `ios/Build/Logs/Test/Test-NotesTakingAppiOS-2026.12.05_16-15-05-+0800.xcresult`. |
| From `ios/`: same `xcodebuild` destination/options, selecting `AuthenticatedHomeJourneyTests/testNoteManagementRetryLoadingTitles`, `testNoteManagementDiscardTitlesOnSessionChange`, and `testTabReturnPreservesContent` | 0 | 3/3 passed. Confirms Retry gesture/loading/result, stale prior-session response rejection, and populated-content tab return. xcresult: `ios/Build/Logs/Test/Test-NotesTakingAppiOS-2026.12.05_16-14-06-+0800.xcresult`. |
| From `ios/`: same `xcodebuild` destination/options, selecting `AuthenticatedHomeJourneyTests/testNoteManagementClearVisibleTitlesOnSessionChange` | 0 | 1/1 passed. Home showed old account title/body, then after sign-out/sign-in showed only the second account's content. Summary: `ios-session-change-journey-summary.json`; xcresult: `ios/Build/Logs/Test/Test-NotesTakingAppiOS-2026.12.05_16-16-27-+0800.xcresult`. |
| From repo root: `ANDROID_SERIAL=emulator-5554 bash harness/scripts/check-journey-registry.sh --platform android --run-all` | 0 | Registered Android journeys 3/3 passed. |
| From repo root: `HARNESS_IOS_DESTINATION='platform=iOS Simulator,id=C0351C0A-64C8-4452-B61A-1C9EE498F831' bash harness/scripts/check-journey-registry.sh --platform ios --run-all` | 0 | Registered iOS journeys 3/3 passed. Summary: `ios-journey-registry-summary.json`; xcresult in the user's DerivedData test logs. |
| From repo root: `bash harness/scripts/check-acceptance-test-traceability.sh --platform android .scratch/2026-12-04-home-recent-previews --evaluate US-2`; iOS equivalent | 0 / 0 | Both validate all 8 acceptance rows. |
| `bash harness/scripts/check-journey-test-contract.sh` for Android `tabReturnPreservesContent` and iOS `testTabReturnPreservesContent` | 0 / 0 | Both production-entry/return contracts pass. |
| From each app root: `bash harness/scripts/check-test-assertions-quality.sh` | 0 / 0 | Android scans 19 test files; no violations. iOS rendering assertions pass. |

## Non-passing attempts and limits

- The first Android retry attempt exposed a test assertion that read the held retry receipt before the initial 500 receipt. The test now consumes the initial receipt before tapping Retry; its fresh focused run passes. This was a test sequencing issue, not a production failure.
- An initial iOS per-method Swift Testing selector ran 0 unit tests. The suite-scoped selector was used afterward and ran the containing `NotesSessionIntegrationTests` suite with 7 passing tests, including the new deep/cycle case.
- An earlier iPhone 16 run stalled while another simulator test session was active. A fresh, idle iPhone 17 Pro simulator was used for the successful runs. The 390×844 UI conformance captures/approval are outside these focused behavioral reruns.
- The Skill invocation interface is not available in this session. Both platform testing skills and the applicable rules were read in full; invocation itself is recorded as unavailable.
- No production behavior failed in the successful runs. Visual conformance was approved in the separate recorded review (`evidence/us2-conformance-approval.md`) and was not rerun here. This report does not write a Test-stage receipt or advance lifecycle state.
