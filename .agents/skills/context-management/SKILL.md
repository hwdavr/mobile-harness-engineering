---
name: context-management
description: Set up focused session context and project rules for the active task.
---

# Context Management

Follow `.agents/rules/product-documentation.md`. Read affected `docs/product/requirements/<capability>.md` files and update those same files for behavior changes. Keep dated change contracts/evidence in `.scratch/`. New specs include `## Product Requirements` with capability links, changed requirements, and approval-time SHA-256 hashes. Completion reconciles verified behavior or records `Confirmed unchanged` for an already-correct bug contract.

## Session Start — Load in Order

1. `AGENTS.md`
2. The platform `AGENTS.md` and the platform architecture rule (`android-architecture.md` / `ios-architecture.md` in each affected app) (skip if already loaded this session)
3. `rules/testing-strategy.md` (auto-loaded as system rule — do not re-read)
4. The workflow or direct skill that matches the task
5. The skill(s) for the current stage only
6. Source files for the specific feature area (ViewModel, use case, repository interface)

**Implementation-only:** load `rules/implementation-rules.md` only after the
Implementation stage is selected. Do not infer or preload platform security guidance at session
start; the selected stage skill loads it only after inspected scope triggers its boundary.

**Rule:** Never preload all skills or conditional rules. Use the Rule Applicability trigger
catalog, or the complex-slice context index, and load only Required, excepted, or newly triggered
documents. During testing/review load `rules/testing-practices.md`; add
`rules/testing-runtime-evidence.md` only for runtime-bound claims.

---

## What to Load per Layer

| Layer | Load these files |
|-------|-----------------|
| UI / Presentation | Screen composable · `UiState` · ViewModel · UI model · mapper |
| Domain | Use case · domain model · repository interface |
| Data | Repository impl · DAO · DTO · mapper |

---

## Workflow Selection

| Task type | File to load |
|-----------|-------------|
| New feature or enhancement | `workflows/harness-planning.md` |
| Bug, crash, or regression | `skills/bug-fixing/SKILL.md` |
| UI behavior, state, or new screen | `workflows/harness-planning.md` |
| Appearance-only UI change (no behavior, state, or data change) | `workflows/quick-change.md` (`appearance` kind, entry check) |
| API contract change | `workflows/api-contract-update.md` |

## UI Request Routing

Follow the consuming project's `AGENTS.md` routing and explicit user overrides.
Inspect current-state evidence before classifying a UI request. An unexpected
defect uses `bug-fixing`; new UI behavior, state, or screens use `harness-planning`.
An Appearance-only change uses `quick-change` (`appearance`) only after its entry check passes; a
frame the user names adds the `design-to-ui` steps.


---

## Project Map Quick Reference

| Directory | Contains |
|-----------|----------|
| `android/NoteEditorAndroid/app/src/main/java/...` | Android app code (`ui/`, `domain/`, `data/`) |
| `android/NoteEditorAndroid/app/src/test/`, `…/androidTest/` | Android unit/integration (JVM) and instrumented UI tests |
| `ios/NoteEditorIOS/NotesTakingAppiOS/` | iOS app code (Views, ViewModels, Domain, Data) |
| `ios/NoteEditorIOS/NotesTakingAppiOSTests/`, `…UITests/` | iOS unit/integration and XCUITest UI tests |
| `sharedContracts/` | API specs and shared JSON test scenarios |
| `docs/knowledge/` | Historical decisions and known pitfalls |

---

## Context Drift — Warning Signs

- Wrong package structure or naming conventions
- UI view (Composable / SwiftUI view) calling a repository directly
- Fixed sleeps in tests instead of condition waits
- Hardcoded strings instead of platform string resources
- Missing test identifier (`testTag` / `accessibilityIdentifier`) on interactive elements
- Legacy state holders instead of the platform's state stream (Android `LiveData` instead of `StateFlow`)
- DTO outside the data layer
- Hallucinated class names

## Context Drift — Recovery

1. Stop generating code
2. Re-read the violated rule file
3. Re-read the affected source files
4. State the correction explicitly before rewriting

---

## Session Start Checklist

- [ ] `AGENTS.md` + both L1 rule files loaded
- [ ] Correct workflow or direct skill identified
- [ ] Only current-stage skill(s) loaded
- [ ] Implementation rules loaded only when the Implementation stage is selected
- [ ] Feature-area source files loaded
- [ ] No unresolved assumptions
