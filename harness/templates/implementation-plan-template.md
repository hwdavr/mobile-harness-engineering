# Implementation Plan — <Feature Name>

**Feature ID**: `<feature-id>`
**Workspace**: `.scratch/<YYYY-MM-DD>-<feature-id>/`
**Workflow**: harness-planning / bug-fixing / api-contract-update
**Lane**: single / sliced *(fixed at Specify in `design.md`: no user stories → single; two or more → sliced)*
**Date**: YYYY-MM-DD
**Status**: Draft / Approved — <user, YYYY-MM-DD>

Use this template in the **Implementation Plan** stage of every lane. It is written once per workspace and
revised in place; do not create `_v<N>` copies. `intent.md`, `design.md`, and the `specs/` deltas own product intent
(WHAT/WHY); this plan owns HOW, the Rule Applicability decisions, and verification ownership.
`test-plan.md` owns everything about tests. The sliced lane adds `tasks.md` (ordered work per
story) and `feature_list.json` (slice status and evidence); a single-change plan (bug fix, API
contract update) uses neither.

**Conditional fragments** — add only when triggered; copy headings verbatim from
[`implementation-plan-fragments/`](implementation-plan-fragments/): bug-fixing lane →
[`bug.md`](implementation-plan-fragments/bug.md) (Root Cause & Reproduction, Screen States);
platform-bound change → [`platform.md`](implementation-plan-fragments/platform.md).

---

## Product Requirements

One row each for `intent.md`, `design.md`, and every `specs/<capability>.md` delta in this
workspace. The SHA-256 covers the whole file (`intent.md` without its `**Status**` line) and is
recorded when the change is approved; `python3 harness/scripts/tests/change_fixture.py "$FEATURE_DIR"`
prints the rows with current hashes. A changed artifact requires re-approval before the plan can
pass the analyze gate.

| Artifact | Capability file | Requirement IDs | Approved SHA-256 | Approved by / date |
|---|---|---|---|---|
| `intent.md` | — | SC-### | `<64 hex characters>` | <user, YYYY-MM-DD> |
| `design.md` | — | — | `<64 hex characters>` | <user, YYYY-MM-DD> |
| `specs/<capability>.md` | `docs/product/requirements/<capability>.md` | ADDED FR-###; MODIFIED FR-### | `<64 hex characters>` | <user, YYYY-MM-DD> |

Bug-fixing lane without a delta: one row with `none — restores FR-###` in the Artifact column,
the capability file, and `N/A` for the hash.

## Summary

<Two or three sentences: the primary requirement and the chosen technical approach.>

## Technical Context

- **Platforms in scope**: <Android / iOS / both>
- **Language/Version**: <Android: Kotlin <version>, Java/Kotlin 17> <iOS: Swift <version>, Xcode <version>>
- **Primary dependencies**: <Android: Compose, Room, Hilt, Retrofit, …> <iOS: SwiftUI, SwiftData, URLSession, …> plus any new library and version
- **Storage**: <Room entities/migrations, DataStore, SwiftData models/migrations, files, or "No persistence change">
- **Network/API**: <endpoints in `sharedContracts/openapi.yaml`, or "None">
- **Testing**: <JVM unit / integration / instrumented layers and UI review captures in scope>
- **Target platform**: minSdk 24 / targetSdk 34; <devices, locales, permissions, services>
- **Constraints**: <performance, offline, security, accessibility>
- **Unknowns**: <list each as `NEEDS RESEARCH: …`, or "None">

## Rule Applicability

The project's rules gate and the canonical matrix for this change. Keep all ten rows; decision
vocabulary, default triggers, and guardrails are in
`harness/templates/rule-applicability-template.md`. Decide every row before
Phase 0 and re-check after Phase 1. Every `Required` row states planned work and evidence
(sliced lane: tag its tasks in `tasks.md` with the rule ID); `test-plan.md` maps each to a
planned verification.

| Rule ID | Rule document | Decision | Feature-specific trigger or reason | Planned work and evidence |
|---|---|---|---|---|
| ARCH | `android-architecture.md` / `ios-architecture.md` | <decision> | | |
| IMPL | `implementation-rules.md` | <decision> | | |
| TEST | `testing-strategy.md` | <decision> | | |
| SUI | `compose-rules.md` / `swiftui-rules.md` | <decision> | | |
| L10N | `localization-rules.md` | <decision> | | |
| NAV | `navigation-rules.md` | <decision> | | |
| API | `api-contract-rules.md` | <decision> | | |
| OBS | `observability.md` | <decision> | | |
| ANL | `analytics-rules.md` | <decision> | | |
| SEC | `android-security.md` / `ios-security.md` | <decision> | Authentication, sensitive storage, URI/IPC, exported components, network/TLS, WebView, AI/model, SDK, or release-security boundary. | |

## Phase 0 — Research

Resolve every `NEEDS RESEARCH` item. For each: decision, rationale, alternatives considered.
Write long findings to `research.md` in the workspace and link it; otherwise record
"No unknowns".

| Unknown | Decision | Rationale | Alternatives considered |
|---|---|---|---|
| <unknown> | <decision> | <why> | <rejected options> |

## Phase 1 — Design

### Project Structure

| Layer | Files affected | Change type |
|---|---|---|
| UI | `path/to/Screen.kt` / `path/to/ScreenView.swift` | new / modify / delete |
| Presentation | `path/to/ViewModel.kt` | |
| Domain | `path/to/UseCase.kt` | |
| Data | `path/to/Repository.kt`, `path/to/Dto.kt` | |
| Navigation | `path/to/NavGraph.kt` | |
| Test infrastructure | `path/to/FixtureServer.kt` | |
| Tests | `path/to/ViewModelTest.kt` | |

### Data Model & Persistence

<Entities, fields, relationships, validation, state transitions. Room schema version and
migration, or "No persistence change". Write long models to `data-model.md` and link it.>

### API Contract Changes

- **Classification**: none / backward compatible / backward compatible but risky / breaking
- **Force update required**: yes / no / unknown
- **OpenAPI status**: <already defined in `sharedContracts/openapi.yaml` / requires update: …>
- **Shared JSON scenarios**: <`sharedContracts/test-scenarios/<scenario>.json` to add or reuse>

### UiState Design *(UI scope)*

```kotlin
// Android (iOS: an equivalent immutable struct, e.g. `struct ExampleUiState`)
data class ExampleUiState(
    val isLoading: Boolean = false,
    val content: ExampleUiModel? = null,
    val error: UiError? = null,
)
```

States covered: Loading · Content · Empty · Error · Retry · Permission/Auth (if applicable)

### UI State Stages *(UI scope; remove otherwise)*

Copy each Plan stage ID from `UI_contract.md` and name the registered design-system Composables
the state reuses. How each state is verified (review capture and structural check) is planned in
`test-plan.md` under `## UI State Verification`.

| Stage ID | Reused registered components | Implementation |
|---|---|---|
| UI-01 | `NoteCard`, `TopActionBar` | <state-specific change> |

## Test Strategy

Test design lives in [`test-plan.md`](test-plan.md) (from `harness/templates/test-plan-template.md`
plus the fragments its triggers select).

## Delivery

- **Feature (sliced lane)**: this plan, [`test-plan.md`](test-plan.md), [`tasks.md`](tasks.md),
  [`feature_list.json`](feature_list.json) (one slice per user story), and [`summary.md`](summary.md)
  (plus `UI_contract.md` for UI); each slice records evidence in its `## Slice <FEATURE_ID>` section.
  One story: one approval covers the spec, design, and plans.
- **Single-change plan** (bug fix, API contract update): this plan, `test-plan.md`, and `summary.md`.

## Risks & Migration Notes

1. Risk: <what could go wrong> — Mitigation: <how it is reduced>
2. Migration/compatibility: <Room migration, phased rollout, backward compatibility, or "None">

## Explicit Assumptions

1. <technical assumption>
