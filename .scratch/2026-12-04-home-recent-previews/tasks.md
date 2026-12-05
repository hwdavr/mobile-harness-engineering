# Tasks — Home recent folders and note previews

**Feature ID**: `home-recent-previews`
**Input**: [implementation-plan.md](implementation-plan.md), intent, design and specs
**Slices**: [feature_list.json](feature_list.json)

## Slices

| Slice | Delivers | Requirements | Tasks | Depends on | Acceptance tests |
|---|---|---|---|---|---|
| US-1 | Actual recent folders and recursive counts on Home | FR-007, AC-012–015, AC-024–025 | T001–T015, T027–T032 | none | TC-US-1-01, TC-US-1-02, TC-US-1-03, TC-US-1-04, TC-US-1-05, TC-US-1-06 |
| US-2 | Actual note previews and same-session return on Home | FR-008, AC-016–023 | T016–T026, T033–T035 | US-1 | TC-US-2-01, TC-US-2-02, TC-US-2-03, TC-US-2-04, TC-US-2-05, TC-US-2-06, TC-US-2-07, TC-US-2-08 |

## US-1: Recent folders (Priority: P1)

**Slice**: `US-1`
**Requirements**: `home-tab.md#FR-007`
**Independent Test**: Load Home for an account and observe ordered actual folders and counts.
**Acceptance tests**: `TC-US-1-01`, `TC-US-1-02`, `TC-US-1-03`, `TC-US-1-04`, `TC-US-1-05`, `TC-US-1-06`

### Prerequisites

- [x] T001 [US-1] [API] Add mixed hierarchy fixture in `sharedContracts/test-scenarios/home-preview-items.json`

### Implementation

- [x] T002 [US-1] [API] [SEC] [OBS] Load and map mixed account items with session renewal and recursive folder counts in `android/app/src/main/java/com/example/notesapp/data/notes/remote/NotesService.kt`
- [x] T003 [US-1] [SEC] [OBS] Integrate session-safe repository, domain model and binding in `android/app/src/main/java/com/example/notesapp/data/notes/repository/DefaultNoteTitleRepository.kt`
- [x] T004 [US-1] [API] [SEC] [OBS] Load and map mixed account items with session renewal and recursive folder counts in `ios/NotesTakingAppiOS/Data/Notes/NotesService.swift`
- [x] T005 [US-1] [SEC] [OBS] Integrate session-safe repository, domain model and composition in `ios/NotesTakingAppiOS/Data/Notes/DefaultNoteTitleRepository.swift`
- [x] T006 [US-1] [SUI] [L10N] Render real folder states and localized recursive counts in `android/app/src/main/java/com/example/notesapp/ui/tabs/screen/HomeScreen.kt`
- [x] T007 [US-1] [SUI] [L10N] Render real folder states and localized recursive counts in `ios/NotesTakingAppiOS/Views/Tabs/HomeScreen.swift`
- [x] T008 [US-1] [L10N] Add localized folder and shared state strings and plurals in `android/app/src/main/res/values/strings.xml`
- [x] T009 [US-1] [L10N] Add localized folder and shared state strings and plurals in `ios/NotesTakingAppiOS/Localizable.xcstrings`
- [x] T010 [US-1] [SEC] Wire session-scoped folder and shared load state in `android/app/src/main/java/com/example/notesapp/ui/notes/viewmodel/HomeViewModel.kt`
- [x] T011 [US-1] [SEC] Wire session-scoped folder and shared load state in `ios/NotesTakingAppiOS/ViewModels/HomeViewModel.swift`

- [x] T027 [US-1] [SEC] Define immutable preview models and repository contracts in `android/app/src/main/java/com/example/notesapp/domain/notes/model/HomePreview.kt`
- [x] T028 [US-1] [SEC] Define preview repository interface in `android/app/src/main/java/com/example/notesapp/domain/notes/repository/HomePreviewRepository.kt`
- [x] T029 [US-1] [SEC] Define immutable preview models and repository contracts in `ios/NotesTakingAppiOS/Domain/Notes/HomePreview.swift`
- [x] T030 [US-1] [SEC] Define preview repository interface in `ios/NotesTakingAppiOS/Domain/Notes/HomePreviewRepository.swift`
- [x] T031 [US-1] [SEC] Bind preview repository in `android/app/src/main/java/com/example/notesapp/di/AuthModule.kt`
- [x] T032 [US-1] [SEC] Compose preview repository in `ios/NotesTakingAppiOS/AppServices.swift`

### Tests

- [x] T012 [US-1] [API] [SEC] Verify mixed endpoint, hierarchy, shared loading and failure in `android/app/src/test/java/com/example/notesapp/NotesSessionIntegrationTest.kt`
- [x] T013 [US-1] [API] [SEC] Verify mixed endpoint, hierarchy, shared loading and failure in `ios/NotesTakingAppiOSTests/NotesSessionIntegrationTests.swift`
- [x] T014 [US-1] [SUI] [L10N] Verify folder cases and structure in `android/app/src/test/java/com/example/notesapp/HomeViewModelTest.kt`
- [x] T015 [US-1] [SUI] [L10N] Verify folder cases and structure in `ios/NotesTakingAppiOSTests/HomeViewModelTests.swift`







## US-2: Note previews (Priority: P1)

**Slice**: `US-2`
**Requirements**: `home-tab.md#FR-008`
**Independent Test**: Load Home for an account and observe actual note previews and tab return.
**Acceptance tests**: `TC-US-2-01`, `TC-US-2-02`, `TC-US-2-03`, `TC-US-2-04`, `TC-US-2-05`, `TC-US-2-06`, `TC-US-2-07`, `TC-US-2-08`

### Implementation

- [x] T016 [US-2] [SUI] [L10N] Render all read-only note titles and body excerpts in `android/app/src/main/java/com/example/notesapp/ui/tabs/screen/HomeScreen.kt`
- [x] T017 [US-2] [SUI] [L10N] Render all read-only note titles and body excerpts in `ios/NotesTakingAppiOS/Views/Tabs/HomeScreen.swift`
- [x] T018 [US-2] [SEC] [NAV] Preserve note state over tab return and reject stale results in `android/app/src/main/java/com/example/notesapp/ui/notes/viewmodel/HomeViewModel.kt`
- [x] T019 [US-2] [SEC] [NAV] Preserve note state over tab return and reject stale results in `ios/NotesTakingAppiOS/ViewModels/HomeViewModel.swift`

### Tests

- [x] T020 [US-2] [SUI] [SEC] Verify note, retry and session cases in `android/app/src/test/java/com/example/notesapp/HomeViewModelTest.kt`
- [x] T021 [US-2] [SUI] [SEC] Verify note, retry and session cases in `ios/NotesTakingAppiOSTests/HomeViewModelTests.swift`
- [x] T022 [US-2] [NAV] Verify production tab return journey in `android/app/src/androidTest/java/com/example/notesapp/AuthenticatedHomeJourneyTest.kt`
- [x] T023 [US-2] [NAV] Verify production tab return journey in `ios/NotesTakingAppiOSUITests/AuthenticatedHomeJourneyTests.swift`
- [x] T024 [US-2] [SUI] Add six production screen captures and structural checks in `android/app/src/test/java/com/example/notesapp/AppTabsStructureTest.kt`
- [x] T025 [US-2] [SUI] Add six production screen captures and structural checks in `ios/NotesTakingAppiOSUITests/AppTabsStructureTests.swift`

- [x] T033 [US-2] [SUI] Add production review captures in `android/app/src/test/java/com/example/notesapp/roborazzi/AppTabsReviewCaptureTest.kt`
- [x] T034 [US-2] [SUI] Add production review previews in `ios/NotesTakingAppiOS/ReviewPreviews/AppTabsReviewPreviews.swift`

### Final checks

- [x] T026 [US-2] [SUI] Run platform checks and user conformance review in `.scratch/2026-12-04-home-recent-previews/summary.md`



- [x] T035 [US-2] [TEST] Complete product-document and install evidence in `docs/product/requirements/home-tab.md`
