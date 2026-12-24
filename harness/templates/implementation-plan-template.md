# Implementation Plan — <Feature Name>

**Feature ID**: `<feature-id>`
**Workspace**: `.scratch/<YYYY-MM-DD>-<feature-id>/`
**Workflow**: harness-planning / bug-fixing
**Lane**: single / sliced *(sliced for every feature — one slice per `intent.md` user story; single only for a bug-fix plan)*
**Date**: YYYY-MM-DD
**Status**: Draft / Approved — <user, YYYY-MM-DD>

Use this template in the **Implementation Plan** stage of every lane. It is written once per workspace and
revised in place; do not create `_v<N>` copies. `intent.md` and the `specs/` deltas own product intent
(WHAT/WHY); this plan owns HOW, the Rule Applicability decisions, and verification ownership.

- **Feature (sliced lane)**: this plan owns the `## Slices` table and the `## Verification Strategy`
  — what each slice proves and at which test layer. Approval covers those decisions, not test
  files, methods, or commands: each slice writes its tests in its `summary.md` `## Slice US-n`
  section during the Test stage, and they change without re-approval. `tasks.md`
  ([`tasks-template.md`](tasks-template.md)) holds the outcome tasks per slice and is not approved.
  Slice status is derived from stage receipts.
- **Bug fix** (single lane): the plan holds Root Cause & Reproduction (with the RED reproduction
  test) and `## Verification`; the tests are written in `summary.md` during Testing. No `tasks.md`
  or `test-plan.md`.

**Conditional fragments** — add only when triggered; copy headings verbatim from
[`implementation-plan-fragments/`](implementation-plan-fragments/): bug-fixing lane →
[`bug.md`](implementation-plan-fragments/bug.md) (Root Cause & Reproduction, Reproduction Test,
Screen States, Verification);
platform-bound change → [`platform.md`](implementation-plan-fragments/platform.md) (real boundary
tests and the Platform Capability Matrix).

---

## Product Requirements

One row for `intent.md` and one for every `specs/<capability>.md` delta in this
workspace. The SHA-256 covers the whole file (`intent.md` without its `**Status**` line) and is
recorded when the change is approved; `python3 harness/scripts/tests/change_fixture.py "$FEATURE_DIR"`
prints the rows with current hashes. A changed artifact requires re-approval before the plan can
pass the analyze gate.

| Artifact | Capability file | Requirement IDs | Approved SHA-256 | Approved by / date |
|---|---|---|---|---|
| `intent.md` | — | SC-### | `<64 hex characters>` | <user, YYYY-MM-DD> |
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
(sliced lane: tag its tasks in `tasks.md` with the rule ID) and has a planned verification
(sliced lane: `### Rule Verification`; bug fix: its "Planned work and evidence" cell).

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
the state reuses. Each state is verified by tests tagged `state:<State ID>` (review capture and
layout check); no plan or summary names them (bug fix: `## Verification` names the states).

| Stage ID | Reused registered components | Implementation |
|---|---|---|
| UI-01 | `NoteCard`, `TopActionBar` | <state-specific change> |

## Slices *(sliced lane)*

One row per `intent.md` user story, in delivery order. Each slice is implemented, tested, and
accepted on its own through an existing entry point.

- **Affects UI**: Yes when the slice changes a screen's appearance or states.
- **Visual verification**: Yes on exactly one slice — the last slice that affects UI. It owns the
  design-frame conformance review of every `UI_contract.md` state.
- **Journey required**: Yes when an acceptance criterion of the slice crosses a destination,
  navigation graph, back stack, saved state, destination recreation, or post-return persistence
  boundary. `NAV: Required` needs at least one Yes. The journey test itself is written in the
  slice's `summary.md` section.

| Slice | Title | Priority | Depends on | Independent test | Affects UI | Visual verification | Journey required | Journey reason |
|---|---|---|---|---|---|---|---|---|
| US-1 | <brief title> | 1 | none | <how this slice alone is verified> | Yes / No | Yes / No | Yes / No | <reason> |

## Verification Strategy

*(Bug fix: replace this section with the bug fragment's `## Verification`.)*

What is proven, in which slice, at which test layer. No plan or summary names test files, methods,
or commands: each slice's `summary.md` lists test rows by ID (`### Tests`, `### Production Journey`)
and each test is tagged with what it covers (`harness/scripts/lib/test_tags.py`).

### Rule Verification

One row per `Required` rule.

| Required Rule ID | Planned verification |
|---|---|
| TEST | <test layers and coverage gate> |

### Acceptance Coverage

Every ADDED or MODIFIED `FR-###` and `AC-###` in the `specs/` deltas (Capability file =
`<capability>.md`) and every `SC-###` in `intent.md` (Capability file = `intent.md`), exactly once.
Every `AC-###` that is In scope gets one primary automated test in its slice. A fallback, error,
boundary, or compatibility outcome needs its own `AC-###`.

| Source requirement | Capability file | Requirement summary | User story | Test layer | Handling |
|---|---|---|---|---|---|
| FR-### | `<capability>.md` | <concise text> | US-1 | JVM unit / JVM integration / Instrumented UI | In scope |
| AC-### | `<capability>.md` | <concise text> | US-1 | Instrumented UI | In scope |
| SC-### | `intent.md` | <concise text> | US-1 | Instrumented UI | In scope / Out of scope — <reason> |

## Platform Capability & Environment Contract *(sliced lane)*

Declare whether the change crosses an Android or iOS device/platform boundary (runtime, device,
model, locale, permission, or system service). When it does, add the
[`platform.md`](implementation-plan-fragments/platform.md) fragment's lines and matrix here.
Missing platform resources fail loudly.

- **Platform-bound**: No — <reason> / Yes — <boundary>

## Risks & Migration Notes

1. Risk: <what could go wrong> — Mitigation: <how it is reduced>
2. Migration/compatibility: <Room migration, phased rollout, backward compatibility, or "None">

## Explicit Assumptions

1. <technical assumption>
