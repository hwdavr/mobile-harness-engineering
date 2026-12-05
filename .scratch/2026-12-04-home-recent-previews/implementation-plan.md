# Implementation Plan — Home recent folders and note previews

**Feature ID**: `home-recent-previews`
**Workspace**: `.scratch/2026-12-04-home-recent-previews/`
**Workflow**: harness-planning
**Lane**: sliced
**Date**: 2026-12-04
**Status**: Approved — requesting user, 2026-12-04

## Product Requirements

| Artifact | Capability file | Requirement IDs | Approved SHA-256 | Approved by / date |
|---|---|---|---|---|
| `intent.md` | — | SC-001, SC-002 | `1900090e6314fcef400019525abf8c024f0a629b9503e2d2d78e33915d47aad1` | requesting user, 2026-12-04 |
| `design.md` | — | — | `124df08caf134469ab752cce0f7b90699765030c03e3e9b2c3786e2b39afc092` | requesting user, 2026-12-04 |
| `specs/home-tab.md` | `docs/product/requirements/home-tab.md` | ADDED FR-007, FR-008 | `323d87eb3b36ff2d379a38309b550489c874985dbc5c13f2c6f187ce0e2fcccc` | requesting user, 2026-12-04 |

## Summary

Replace illustrative folders and title-only note cards with account data from one unfiltered item-list request. Map the tree into recent folders with recursive counts and read-only note previews, preserving the existing session-aware recovery and tab state.

## Technical Context

- **Platforms in scope**: Android and iOS
- **Language/Version**: Kotlin / Java 17; Swift / Xcode 16+
- **Primary dependencies**: Compose, Hilt, Retrofit/Moshi; SwiftUI, URLSession. No new library.
- **Storage**: No persistence change; keep only session-scoped in-memory state.
- **Network/API**: existing authenticated `GET /v1/items` in `sharedContracts/openapi.yaml`.
- **Testing**: maintained unit, shared-scenario integration, instrumented tab journey, structural checks and design conformance captures on both platforms.
- **Target platform**: Android minSdk 24 / targetSdk 34; iOS 18+; locale and accessibility settings verified on supported runtimes.
- **Constraints**: no cross-account display, no content in logs, localized plurals, accessible reduced motion, no screenshot goldens.
- **Unknowns**: None.

## Rule Applicability

| Rule ID | Rule document | Decision | Feature-specific trigger or reason | Planned work and evidence |
|---|---|---|---|---|
| ARCH | `android-architecture.md` / `ios-architecture.md` | Required | Data mapping and state ownership | Keep DTOs in data; review and repository tests. |
| IMPL | `implementation-rules.md` | Required | Real data and recovery | Implement all states and session guards; acceptance tests. |
| TEST | `testing-strategy.md` | Required | Feature behavior | Unit, integration, UI and journey tests in test plan. |
| SUI | `compose-rules.md` / `swiftui-rules.md` | Required | UI and accessibility | Implement six contract states; structural and conformance review. |
| L10N | `localization-rules.md` | Required | Copy and plural counts | Resource strings and plurals; zero/one/many tests and review. |
| NAV | `navigation-rules.md` | Required | AC-023 crosses tabs and return boundary | Preserve same-session state; real production tab journey. |
| API | `api-contract-rules.md` | Required | Change request selection and mapping | Unfiltered list, shared fixture and request receipt integration checks. |
| OBS | `observability.md` | Required | Network and recovery boundary | Retain structured category/status-only diagnostics; review for sensitive data. |
| ANL | `analytics-rules.md` | Not applicable — analytics: none | No approved event | No event added. |
| SEC | `android-security.md` / `ios-security.md` | Required | Authenticated account content and network | Preserve credential isolation, one renewal/replay and stale-result rejection; security tests and review. |

## Phase 0 — Research

| Unknown | Decision | Rationale | Alternatives considered |
|---|---|---|---|
| Shared data source | Unfiltered `GET /v1/items`, no `type`, `parentId`, `rootOnly` or `sinceVersion` filters. | Existing schema returns folder and note items including `parentId`, `updatedAt`, `content` and deletion status in one response. | Separate requests violate the shared-load decision. |
| Tree counts | Deduplicate valid IDs, exclude tombstones, walk each available note's parent chain with a visited set; increment each available ancestor once. | Covers arbitrary depth and terminates on malformed cycles. | Direct-only counts violate AC-024. |
| Ordering and limits | Sort folders by parsed `updatedAt` descending, stable ID as tie-break; do not truncate valid account notes. | Own update time governs recency and all available notes are required. | Existing iOS 500-title cap violates all-notes requirement. |

## Phase 1 — Design

### Project Structure

| Layer | Files affected | Change type |
|---|---|---|
| UI | `android/app/src/main/java/com/example/notesapp/ui/tabs/screen/HomeScreen.kt`, `ios/NotesTakingAppiOS/Views/Tabs/HomeScreen.swift` | modify |
| Presentation | `android/app/src/main/java/com/example/notesapp/ui/notes/viewmodel/HomeViewModel.kt`, `ios/NotesTakingAppiOS/ViewModels/HomeViewModel.swift` | modify |
| Domain | `android/app/src/main/java/com/example/notesapp/domain/notes/model/HomePreview.kt`, `android/app/src/main/java/com/example/notesapp/domain/notes/repository/HomePreviewRepository.kt`, `ios/NotesTakingAppiOS/Domain/Notes/HomePreview.swift`, `ios/NotesTakingAppiOS/Domain/Notes/HomePreviewRepository.swift` | new |
| Data | `android/app/src/main/java/com/example/notesapp/data/notes/remote/NotesService.kt`, `android/app/src/main/java/com/example/notesapp/data/notes/repository/DefaultNoteTitleRepository.kt`, `ios/NotesTakingAppiOS/Data/Notes/NotesService.swift`, `ios/NotesTakingAppiOS/Data/Notes/DefaultNoteTitleRepository.swift` | modify |
| Composition | `android/app/src/main/java/com/example/notesapp/di/AuthModule.kt`, `ios/NotesTakingAppiOS/AppServices.swift` | modify bindings |
| Resources | `android/app/src/main/res/values/strings.xml`, `ios/NotesTakingAppiOS/Localizable.xcstrings` | modify |
| Test infrastructure | `sharedContracts/test-scenarios/home-preview-items.json`, `android/app/src/androidTest/java/com/example/notesapp/NotesFixtureSupport.kt`, `ios/NotesTakingAppiOSUITests/UITestHTTPTestCase.swift` | new fixture / modify |
| Tests | `android/app/src/test/java/com/example/notesapp/HomeViewModelTest.kt`, `android/app/src/test/java/com/example/notesapp/NotesSessionIntegrationTest.kt`, `android/app/src/test/java/com/example/notesapp/SampleTabsStructureTest.kt`, `android/app/src/test/java/com/example/notesapp/roborazzi/SampleTabsReviewCaptureTest.kt`, `android/app/src/androidTest/java/com/example/notesapp/AuthenticatedHomeJourneyTest.kt`, `ios/NotesTakingAppiOSTests/HomeViewModelTests.swift`, `ios/NotesTakingAppiOSTests/NotesSessionIntegrationTests.swift`, `ios/NotesTakingAppiOSUITests/SampleTabsStructureTests.swift`, `ios/NotesTakingAppiOSUITests/AuthenticatedHomeJourneyTests.swift`, `ios/NotesTakingAppiOS/ReviewPreviews/SampleTabsReviewPreviews.swift` | modify |

### Data Model & Persistence

Use data-layer item DTO fields `id`, `type`, `parentId`, `name`, `content`, `updatedAt`, `deletedAt`. Map to immutable folder previews (id, name, timestamp, descendant count) and note previews (id, title, body). Reject malformed identity/type/timestamp where essential rather than fabricate values; prevent cycles and duplicate counting. Session change clears state immediately and rejects stale completions. No schema migration or persistence change.

### API Contract Changes

- **Classification**: none; existing list endpoint and item schema.
- **Force update required**: no.
- **OpenAPI status**: already defined in `sharedContracts/openapi.yaml`.
- **Shared JSON scenarios**: `sharedContracts/test-scenarios/home-preview-items.json` with nested, empty, deleted and duplicate cases; failure and auth scenarios reuse existing fixtures where appropriate.

### UiState Design

Single session-bound state: Loading, Loaded(folders, notes), or Error; empty sections derive independently from Loaded. Retry starts one new request; generation/request identity protects all completions. Empty body yields no excerpt and blank title uses localized fallback. Keep state across tab switches and clear it on session change.

### UI State Stages

| Stage ID | Reused registered components | Implementation |
|---|---|---|
| UI-01 | None — registries empty | Shared indicator and decorative shimmer with reduced-motion fallback. |
| UI-02 | None — registries empty | Ordered folders, recursive localized counts and note previews. |
| UI-03 | None — registries empty | Empty folder message with notes. |
| UI-04 | None — registries empty | Zero-count folders and empty notes message. |
| UI-05 | None — registries empty | Shared failure and single Retry. |
| UI-06 | None — registries empty | Note title without invented body. |

## Platform Capability & Environment Contract

- **Platform-bound**: No — ordinary application UI and HTTPS request; no new device, model, permission or system-service capability. UI and tab journeys nevertheless require real supported Android and iOS runtimes, with missing runtimes failing loudly.

## Test Strategy

See [test-plan.md](test-plan.md).

## Delivery

See [tasks.md](tasks.md), [feature_list.json](feature_list.json), and [summary.md](summary.md). Final UI slice owns visual conformance approval.

## Risks & Migration Notes

1. A malformed or cyclic tree can miscount: deduplication, cycle guards and explicit malformed-data coverage mitigate it.
2. Full-list responses increase memory compared with title-only results; avoid retaining DTOs and do not silently truncate available notes. No persistence migration.
3. `design/promoted-check.log` remains FAIL with 411 findings; user instructed “Ignore the lint check continue” in `evidence/design-approval.md`. Preserve failure in review evidence; do not report lint as passing.

## Explicit Assumptions

1. The service's unfiltered response contains all available account items as specified; no pagination is declared. Missing or malformed data is handled without fabricated account content.
2. Prior onboarding Home implementation is present and must pass its pending review/archive before delivery; coordinate dependency with its owner.
