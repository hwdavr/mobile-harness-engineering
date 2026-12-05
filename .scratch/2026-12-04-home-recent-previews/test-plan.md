# Test Plan — Home recent folders and note previews

**Feature ID**: `home-recent-previews`
**Workspace**: `.scratch/2026-12-04-home-recent-previews/`

## Rule Applicability Test Mapping

Canonical decisions: [implementation-plan.md#rule-applicability](implementation-plan.md#rule-applicability).

| Required Rule ID | Planned verification |
|---|---|
| ARCH | Repository and ViewModel tests; review DTO boundaries. |
| IMPL | All acceptance tests. |
| TEST | Unit, shared-scenario integration, UI structure and real journeys below. |
| SUI | UI State Verification, accessibility and reduced-motion review. |
| L10N | AC-024, AC-025, AC-022; resource/plural review for zero, one, many. |
| NAV | TC-US-2-08 real tab return journey. |
| API | Shared fixture integration; assert single unfiltered request and response mapping. |
| OBS | Review error categories and confirm no sensitive values in logs. |
| SEC | AC-020 stale completion, existing 401 renewal/replay and session recovery integration. |

## Acceptance Test Cases — android

### US-1 — Recent folders

| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |
|---|---|---|---|---|---|---|---|
| TC-US-1-01 | AC-012 | Unit | `app/src/test/java/com/example/notesapp/HomeViewModelTest.kt#sharedLoading` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | one shared loading indicator | `./gradlew testDebugUnitTest --tests "com.example.notesapp.HomeViewModelTest.sharedLoading"` |
| TC-US-1-02 | AC-013 | Unit | `app/src/test/java/com/example/notesapp/HomeViewModelTest.kt#foldersNewestFirst` | `sharedContracts/test-scenarios/home-preview-items.json` | Arrange deterministic session and relevant state; trigger load or transition | actual folder names and newest-first own timestamps | `./gradlew testDebugUnitTest --tests "com.example.notesapp.HomeViewModelTest.foldersNewestFirst"` |
| TC-US-1-03 | AC-014 | Unit | `app/src/test/java/com/example/notesapp/HomeViewModelTest.kt#noFolders` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | empty folder message and no sample folders | `./gradlew testDebugUnitTest --tests "com.example.notesapp.HomeViewModelTest.noFolders"` |
| TC-US-1-04 | AC-015 | Unit | `app/src/test/java/com/example/notesapp/HomeViewModelTest.kt#sharedFailure` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | one error and one Retry | `./gradlew testDebugUnitTest --tests "com.example.notesapp.HomeViewModelTest.sharedFailure"` |
| TC-US-1-05 | AC-024 | Unit | `app/src/test/java/com/example/notesapp/HomeViewModelTest.kt#recursiveCounts` | `sharedContracts/test-scenarios/home-preview-items.json` | Arrange deterministic session and relevant state; trigger load or transition | deduplicated recursive descendant counts and plurals | `./gradlew testDebugUnitTest --tests "com.example.notesapp.HomeViewModelTest.recursiveCounts"` |
| TC-US-1-06 | AC-025 | Unit | `app/src/test/java/com/example/notesapp/HomeViewModelTest.kt#zeroCount` | `sharedContracts/test-scenarios/home-preview-items.json` | Arrange deterministic session and relevant state; trigger load or transition | localized zero count | `./gradlew testDebugUnitTest --tests "com.example.notesapp.HomeViewModelTest.zeroCount"` |

### US-2 — Note previews

| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |
|---|---|---|---|---|---|---|---|
| TC-US-2-01 | AC-016 | Unit | `app/src/test/java/com/example/notesapp/HomeViewModelTest.kt#sameSharedLoading` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | one indicator covers both sections | `./gradlew testDebugUnitTest --tests "com.example.notesapp.HomeViewModelTest.sameSharedLoading"` |
| TC-US-2-02 | AC-017 | Unit | `app/src/test/java/com/example/notesapp/HomeViewModelTest.kt#allNotePreviews` | `sharedContracts/test-scenarios/home-preview-items.json` | Arrange deterministic session and relevant state; trigger load or transition | all actual titles and body excerpts; no folder name or timestamp | `./gradlew testDebugUnitTest --tests "com.example.notesapp.HomeViewModelTest.allNotePreviews"` |
| TC-US-2-03 | AC-018 | Unit | `app/src/test/java/com/example/notesapp/HomeViewModelTest.kt#noNotes` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | empty notes message and no sample cards | `./gradlew testDebugUnitTest --tests "com.example.notesapp.HomeViewModelTest.noNotes"` |
| TC-US-2-04 | AC-019 | Unit | `app/src/test/java/com/example/notesapp/HomeViewModelTest.kt#retrySharedLoad` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | one retry loads both sections after loading | `./gradlew testDebugUnitTest --tests "com.example.notesapp.HomeViewModelTest.retrySharedLoad"` |
| TC-US-2-05 | AC-020 | Unit | `app/src/test/java/com/example/notesapp/HomeViewModelTest.kt#sessionChangeRejectsStale` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | old content cleared immediately and stale response rejected | `./gradlew testDebugUnitTest --tests "com.example.notesapp.HomeViewModelTest.sessionChangeRejectsStale"` |
| TC-US-2-06 | AC-021 | Unit | `app/src/test/java/com/example/notesapp/HomeViewModelTest.kt#emptyBody` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | title with no invented body | `./gradlew testDebugUnitTest --tests "com.example.notesapp.HomeViewModelTest.emptyBody"` |
| TC-US-2-07 | AC-022 | Unit | `app/src/test/java/com/example/notesapp/HomeViewModelTest.kt#blankTitle` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | localized Untitled note | `./gradlew testDebugUnitTest --tests "com.example.notesapp.HomeViewModelTest.blankTitle"` |
| TC-US-2-08 | AC-023 | Instrumented UI | `app/src/androidTest/java/com/example/notesapp/AuthenticatedHomeJourneyTest.kt#tabReturnPreservesContent` | `sharedContracts/test-scenarios/home-preview-items.json` | Arrange deterministic session and relevant state; trigger tab switch and return | same session content survives tab return | `ANDROID_SERIAL=<device> bash harness/scripts/run-android-instrumented-tests.sh --class com.example.notesapp.AuthenticatedHomeJourneyTest` |

## Acceptance Test Cases — ios

### US-1 — Recent folders

| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |
|---|---|---|---|---|---|---|---|
| TC-US-1-01 | AC-012 | Unit | `NotesTakingAppiOSTests/HomeViewModelTests.swift#sharedLoading` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | one shared loading indicator | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSTests/HomeViewModelTests/sharedLoading` |
| TC-US-1-02 | AC-013 | Unit | `NotesTakingAppiOSTests/HomeViewModelTests.swift#foldersNewestFirst` | `sharedContracts/test-scenarios/home-preview-items.json` | Arrange deterministic session and relevant state; trigger load or transition | actual folder names and newest-first own timestamps | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSTests/HomeViewModelTests/foldersNewestFirst` |
| TC-US-1-03 | AC-014 | Unit | `NotesTakingAppiOSTests/HomeViewModelTests.swift#noFolders` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | empty folder message and no sample folders | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSTests/HomeViewModelTests/noFolders` |
| TC-US-1-04 | AC-015 | Unit | `NotesTakingAppiOSTests/HomeViewModelTests.swift#sharedFailure` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | one error and one Retry | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSTests/HomeViewModelTests/sharedFailure` |
| TC-US-1-05 | AC-024 | Unit | `NotesTakingAppiOSTests/HomeViewModelTests.swift#recursiveCounts` | `sharedContracts/test-scenarios/home-preview-items.json` | Arrange deterministic session and relevant state; trigger load or transition | deduplicated recursive descendant counts and plurals | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSTests/HomeViewModelTests/recursiveCounts` |
| TC-US-1-06 | AC-025 | Unit | `NotesTakingAppiOSTests/HomeViewModelTests.swift#zeroCount` | `sharedContracts/test-scenarios/home-preview-items.json` | Arrange deterministic session and relevant state; trigger load or transition | localized zero count | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSTests/HomeViewModelTests/zeroCount` |

### US-2 — Note previews

| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |
|---|---|---|---|---|---|---|---|
| TC-US-2-01 | AC-016 | Unit | `NotesTakingAppiOSTests/HomeViewModelTests.swift#sameSharedLoading` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | one indicator covers both sections | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSTests/HomeViewModelTests/sameSharedLoading` |
| TC-US-2-02 | AC-017 | Unit | `NotesTakingAppiOSTests/HomeViewModelTests.swift#allNotePreviews` | `sharedContracts/test-scenarios/home-preview-items.json` | Arrange deterministic session and relevant state; trigger load or transition | all actual titles and body excerpts; no folder name or timestamp | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSTests/HomeViewModelTests/allNotePreviews` |
| TC-US-2-03 | AC-018 | Unit | `NotesTakingAppiOSTests/HomeViewModelTests.swift#noNotes` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | empty notes message and no sample cards | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSTests/HomeViewModelTests/noNotes` |
| TC-US-2-04 | AC-019 | Unit | `NotesTakingAppiOSTests/HomeViewModelTests.swift#retrySharedLoad` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | one retry loads both sections after loading | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSTests/HomeViewModelTests/retrySharedLoad` |
| TC-US-2-05 | AC-020 | Unit | `NotesTakingAppiOSTests/HomeViewModelTests.swift#sessionChangeRejectsStale` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | old content cleared immediately and stale response rejected | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSTests/HomeViewModelTests/sessionChangeRejectsStale` |
| TC-US-2-06 | AC-021 | Unit | `NotesTakingAppiOSTests/HomeViewModelTests.swift#emptyBody` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | title with no invented body | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSTests/HomeViewModelTests/emptyBody` |
| TC-US-2-07 | AC-022 | Unit | `NotesTakingAppiOSTests/HomeViewModelTests.swift#blankTitle` | N/A — no API | Arrange deterministic session and relevant state; trigger load or transition | localized Untitled note | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSTests/HomeViewModelTests/blankTitle` |
| TC-US-2-08 | AC-023 | Instrumented UI | `NotesTakingAppiOSUITests/AuthenticatedHomeJourneyTests.swift#testTabReturnPreservesContent` | `sharedContracts/test-scenarios/home-preview-items.json` | Arrange deterministic session and relevant state; trigger tab switch and return | same session content survives tab return | `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' test -only-testing:NotesTakingAppiOSUITests/AuthenticatedHomeJourneyTests/testTabReturnPreservesContent` |

## Spec Coverage Matrix

| Source requirement | Capability file | Requirement summary | User story | Primary acceptance test | Handling |
|---|---|---|---|---|---|
| FR-007 | `home-tab.md` | Recent folders | US-1 | TC-US-1-02 | In scope |
| FR-008 | `home-tab.md` | Note previews | US-2 | TC-US-2-02 | In scope |
| SC-001 | `intent.md` | Folders and counts | US-1 | TC-US-1-05 | In scope |
| SC-002 | `intent.md` | Notes and states | US-2 | TC-US-2-02 | In scope |
| AC-012 | `home-tab.md` | one shared loading indicator | US-1 | TC-US-1-01 | In scope |
| AC-013 | `home-tab.md` | actual folder names and newest-first own timestamps | US-1 | TC-US-1-02 | In scope |
| AC-014 | `home-tab.md` | empty folder message and no sample folders | US-1 | TC-US-1-03 | In scope |
| AC-015 | `home-tab.md` | one error and one Retry | US-1 | TC-US-1-04 | In scope |
| AC-024 | `home-tab.md` | deduplicated recursive descendant counts and plurals | US-1 | TC-US-1-05 | In scope |
| AC-025 | `home-tab.md` | localized zero count | US-1 | TC-US-1-06 | In scope |
| AC-016 | `home-tab.md` | one indicator covers both sections | US-2 | TC-US-2-01 | In scope |
| AC-017 | `home-tab.md` | all actual titles and body excerpts; no folder name or timestamp | US-2 | TC-US-2-02 | In scope |
| AC-018 | `home-tab.md` | empty notes message and no sample cards | US-2 | TC-US-2-03 | In scope |
| AC-019 | `home-tab.md` | one retry loads both sections after loading | US-2 | TC-US-2-04 | In scope |
| AC-020 | `home-tab.md` | old content cleared immediately and stale response rejected | US-2 | TC-US-2-05 | In scope |
| AC-021 | `home-tab.md` | title with no invented body | US-2 | TC-US-2-06 | In scope |
| AC-022 | `home-tab.md` | localized Untitled note | US-2 | TC-US-2-07 | In scope |
| AC-023 | `home-tab.md` | same session content survives tab return | US-2 | TC-US-2-08 | In scope |

## Production Journey Planning Contract — android

| User story | Journey required | Journey reason | Journey acceptance test ID | Production entry point | Planned test file and method | User actions | Return boundary | Post-return assertion |
|---|---|---|---|---|---|---|---|---|
| US-1 | No | No destination or return boundary in this story. | N/A | N/A | N/A | N/A | N/A | N/A |
| US-2 | Yes | AC-023 crosses tabs and return. | TC-US-2-08 | `MainActivity` | `app/src/androidTest/java/com/example/notesapp/AuthenticatedHomeJourneyTest.kt#tabReturnPreservesContent` | Select Folders, then Home | Return to Home in same session | Same account previews remain visible |

## Production Journey Planning Contract — ios

| User story | Journey required | Journey reason | Journey acceptance test ID | Production entry point | Planned test file and method | User actions | Return boundary | Post-return assertion |
|---|---|---|---|---|---|---|---|---|
| US-1 | No | No destination or return boundary in this story. | N/A | N/A | N/A | N/A | N/A | N/A |
| US-2 | Yes | AC-023 crosses tabs and return. | TC-US-2-08 | `NotesTakingAppiOSApp` | `NotesTakingAppiOSUITests/AuthenticatedHomeJourneyTests.swift#testTabReturnPreservesContent` | Select Folders, then Home | Return to Home in same session | Same account previews remain visible |

## Layer Selection

| Layer | Included | Reason |
|---|---|---|
| Unit tests | ✅ | Maintained state, hierarchy, errors and edge cases. |
| Integration tests | ✅ | Maintained authenticated mixed-list request and session behavior. |
| On-device UI tests | ✅ | Maintained tab return and structural checks. |
| Ephemeral exploration | ❌ | Not needed for the planned regression contract. |

## UI State Verification — android

| Stage ID | Review capture (test#method) | Structural check (test#method) | Command |
|---|---|---|---|
| UI-01 | `app/src/test/java/com/example/notesapp/roborazzi/AppTabsReviewCaptureTest.kt#loading` | `app/src/test/java/com/example/notesapp/AppTabsStructureTest.kt#loading` | `./gradlew testDebugUnitTest -Proborazzi.test.record=true --tests "com.example.notesapp.AppTabsStructureTest" --tests "com.example.notesapp.roborazzi.AppTabsReviewCaptureTest"` |
| UI-02 | `app/src/test/java/com/example/notesapp/roborazzi/AppTabsReviewCaptureTest.kt#populated` | `app/src/test/java/com/example/notesapp/AppTabsStructureTest.kt#populated` | `./gradlew testDebugUnitTest -Proborazzi.test.record=true --tests "com.example.notesapp.AppTabsStructureTest" --tests "com.example.notesapp.roborazzi.AppTabsReviewCaptureTest"` |
| UI-03 | `app/src/test/java/com/example/notesapp/roborazzi/AppTabsReviewCaptureTest.kt#emptyFolders` | `app/src/test/java/com/example/notesapp/AppTabsStructureTest.kt#emptyFolders` | `./gradlew testDebugUnitTest -Proborazzi.test.record=true --tests "com.example.notesapp.AppTabsStructureTest" --tests "com.example.notesapp.roborazzi.AppTabsReviewCaptureTest"` |
| UI-04 | `app/src/test/java/com/example/notesapp/roborazzi/AppTabsReviewCaptureTest.kt#emptyNotes` | `app/src/test/java/com/example/notesapp/AppTabsStructureTest.kt#emptyNotes` | `./gradlew testDebugUnitTest -Proborazzi.test.record=true --tests "com.example.notesapp.AppTabsStructureTest" --tests "com.example.notesapp.roborazzi.AppTabsReviewCaptureTest"` |
| UI-05 | `app/src/test/java/com/example/notesapp/roborazzi/AppTabsReviewCaptureTest.kt#loadError` | `app/src/test/java/com/example/notesapp/AppTabsStructureTest.kt#loadError` | `./gradlew testDebugUnitTest -Proborazzi.test.record=true --tests "com.example.notesapp.AppTabsStructureTest" --tests "com.example.notesapp.roborazzi.AppTabsReviewCaptureTest"` |
| UI-06 | `app/src/test/java/com/example/notesapp/roborazzi/AppTabsReviewCaptureTest.kt#emptyBody` | `app/src/test/java/com/example/notesapp/AppTabsStructureTest.kt#emptyBody` | `./gradlew testDebugUnitTest -Proborazzi.test.record=true --tests "com.example.notesapp.AppTabsStructureTest" --tests "com.example.notesapp.roborazzi.AppTabsReviewCaptureTest"` |

## UI State Verification — ios

| Stage ID | Review capture (test#method) | Structural check (test#method) | Command |
|---|---|---|---|
| UI-01 | `NotesTakingAppiOS/ReviewPreviews/AppTabsReviewPreviews.swift#loading` | `NotesTakingAppiOSUITests/AppTabsStructureTests.swift#loading` | `swiftshot run --project NotesTakingAppiOS.xcodeproj --scheme NotesTakingAppiOS --devices "iPhone 16e" --previews "loading" --output Build/ui-review; xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination "platform=iOS Simulator,name=iPhone 16e" test -only-testing:NotesTakingAppiOSUITests/AppTabsStructureTests/loading` |
| UI-02 | `NotesTakingAppiOS/ReviewPreviews/AppTabsReviewPreviews.swift#populated` | `NotesTakingAppiOSUITests/AppTabsStructureTests.swift#populated` | `swiftshot run --project NotesTakingAppiOS.xcodeproj --scheme NotesTakingAppiOS --devices "iPhone 16e" --previews "populated" --output Build/ui-review; xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination "platform=iOS Simulator,name=iPhone 16e" test -only-testing:NotesTakingAppiOSUITests/AppTabsStructureTests/populated` |
| UI-03 | `NotesTakingAppiOS/ReviewPreviews/AppTabsReviewPreviews.swift#empty-folders` | `NotesTakingAppiOSUITests/AppTabsStructureTests.swift#emptyFolders` | `swiftshot run --project NotesTakingAppiOS.xcodeproj --scheme NotesTakingAppiOS --devices "iPhone 16e" --previews "empty-folders" --output Build/ui-review; xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination "platform=iOS Simulator,name=iPhone 16e" test -only-testing:NotesTakingAppiOSUITests/AppTabsStructureTests/emptyFolders` |
| UI-04 | `NotesTakingAppiOS/ReviewPreviews/AppTabsReviewPreviews.swift#empty-notes` | `NotesTakingAppiOSUITests/AppTabsStructureTests.swift#emptyNotes` | `swiftshot run --project NotesTakingAppiOS.xcodeproj --scheme NotesTakingAppiOS --devices "iPhone 16e" --previews "empty-notes" --output Build/ui-review; xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination "platform=iOS Simulator,name=iPhone 16e" test -only-testing:NotesTakingAppiOSUITests/AppTabsStructureTests/emptyNotes` |
| UI-05 | `NotesTakingAppiOS/ReviewPreviews/AppTabsReviewPreviews.swift#load-error` | `NotesTakingAppiOSUITests/AppTabsStructureTests.swift#loadError` | `swiftshot run --project NotesTakingAppiOS.xcodeproj --scheme NotesTakingAppiOS --devices "iPhone 16e" --previews "load-error" --output Build/ui-review; xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination "platform=iOS Simulator,name=iPhone 16e" test -only-testing:NotesTakingAppiOSUITests/AppTabsStructureTests/loadError` |
| UI-06 | `NotesTakingAppiOS/ReviewPreviews/AppTabsReviewPreviews.swift#note-with-empty-body` | `NotesTakingAppiOSUITests/AppTabsStructureTests.swift#emptyBody` | `swiftshot run --project NotesTakingAppiOS.xcodeproj --scheme NotesTakingAppiOS --devices "iPhone 16e" --previews "note-with-empty-body" --output Build/ui-review; xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination "platform=iOS Simulator,name=iPhone 16e" test -only-testing:NotesTakingAppiOSUITests/AppTabsStructureTests/emptyBody` |

Android uses the record flag solely to produce temporary conformance-review images, never screenshot goldens. Capture production screen with deterministic fixture at 390×844 and matching density; compare each with its approved `UI_contract.md` design image for user conformance approval. Structural checks assert contract IDs, ordering, bounds and semantics against extracted layouts. Verify large text, RTL, screen reader labels, minimum targets and reduced-motion stationary shimmer on both platforms.

## Test Cases

For each acceptance method above: (1) arrange the specified session and fixture or deferred response, (2) perform its listed load, retry, session change or real tab action, (3) assert every listed outcome. In addition, integration methods `NotesSessionIntegrationTest#loadsMixedItems` and `NotesSessionIntegrationTests#loadsMixedItems` start the existing fixture server with the shared scenario, trigger the real service, assert exactly one unfiltered authenticated `GET /v1/items`, mapped nested notes and folders, then shut down the server. Exercise 401 renewal and second rejection with existing session fixtures; assert no content or token appears in logs. For cycles, duplicate IDs, missing parent and deleted records, assert termination, unique counts and no fabricated data.

## Shared JSON Scenarios

| Scenario File | API Mock | Expected Domain | Expected UI |
|---|---|---|---|
| `sharedContracts/test-scenarios/home-preview-items.json` | mixed item list | folders, ancestry, notes and bodies | ordered cards and recursive counts |

## Coverage Targets

| Scope | Minimum |
|---|---|
| Overall project | ≥ 80% line coverage |
| New ViewModel / UseCase classes | ≥ 90% line coverage |
| UI screens | excluded |

## Verification Commands

Run from each respective app root: `./gradlew assembleDebug testDebugUnitTest ktlintCheck detekt`, `./gradlew :app:koverXmlReportDebug` and Android coverage check; `ANDROID_SERIAL=<device> bash harness/scripts/run-android-instrumented-tests.sh --all`. On iOS run `xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' -derivedDataPath Build test -enableCodeCoverage YES`, `swiftlint`, full source rules and coverage check. Run platform UI conformance checks and obtain user approval; missing device or runtime is blocked, never PASS.
