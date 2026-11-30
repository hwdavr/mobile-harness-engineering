---
name: api-contract-update
description: Deliver a backend API contract change through data, domain, UI, and verification.
---

# Skill — API Contract Update

## Purpose
Drive a complete API contract change end-to-end. Covers DTO updates, domain mapping, optional UI changes, integration tests with shared JSON scenarios, and code quality checks.

Use this skill when:
- A backend API changes its request or response contract.

---

## Scope

Determine scope before running any stage:

| Scope | Stages to run |
|-------|--------------|
| **Full** (contract + repo + UI + tests) | All stages (1 → 2 → 3 → 4 → 5 → 6) |
| **Data & Domain only** (no UI changes) | 1 → 2 → 3 → 4 → 5 (lightweight). Skip UI in stage 3, skip 6. |

---

## Load
- the platform architecture rule (`android-architecture.md` / `ios-architecture.md` in each affected app) (skip if already loaded this session — L1 is session-scoped)
- rule `IMPL` (skip if already loaded this session)
- rule `TEST` is auto-loaded as a system rule — do not re-read
- rule `API`
- `harness/templates/rule-applicability-template.md`
- `$FEATURE_DIR/implementation-plan.md` and `test-plan.md` (once generated in Stage 2)

---

## Execute

### Stage 1 — Specify & Clarify ✅ Always
**INVOKE** the `feature-specification` skill via the Skill tool (name: `feature-specification`). Reading the SKILL.md manually is not a substitute — the Skill tool is the required mechanism.

The `specs/` deltas and `design.md` (and, in Stage 2, the plan) must cover:
- API impact classification (additive, breaking, partial)
- DTO and Domain model changes required
- Identify which layers are affected (data, domain, UI)
- In Stage 2 the plan's complete Rule Applicability matrix is required. API is Required;
  every other rule needs an explicit decision and evidence plan.

Run `bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> api-contract-update specify "$FEATURE_DIR"` — must exit 0 before proceeding.

---

### Stage 2 — Implementation Plan ⛔ STOP ✅ Always
**INVOKE** the `implementation-plan` skill via the Skill tool (name: `implementation-plan`). Reading the SKILL.md manually is not a substitute — the Skill tool is the required mechanism.

Run `bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> api-contract-update analyze "$FEATURE_DIR"` before presenting the plan and `... implementation-plan "$FEATURE_DIR"` after approval — both must exit 0.

**Stop and present the plan. Do not proceed until the user explicitly approves.**

---

### Stage 3 — Implementation (Data + Domain + UI) ✅ Always
**INVOKE** the platform `implementation` skill via the Skill tool (`android-implementation` / `ios-implementation`, for each affected platform). Reading the SKILL.md manually is not a substitute — the Skill tool is the required mechanism.

Implement affected layers sequentially:
1. Update `sharedContracts/openapi.yaml` first if contract changed.
2. Implement DTOs and Data Layer.
3. Implement Domain models, repository interface, and use cases.
4. Implement UI layer (ViewModel, UI views) only if contract change surfaces in UI — on every affected platform.

---

### Stage 4 — Testing ✅ Always
**INVOKE** the platform `testing` skill via the Skill tool (`android-testing` / `ios-testing`, for each affected platform). Reading the SKILL.md manually is not a substitute — the Skill tool is the required mechanism.

Mandatory: at least one integration test per changed API endpoint using shared JSON scenarios. See `testing-strategy.md`.

---

### Stage 5 — Code Quality Fix ⚠️ Lightweight if Data & Domain only
**INVOKE** the `code-quality-fix` skill via the Skill tool (name: `code-quality-fix`). Reading the SKILL.md manually is not a substitute — the Skill tool is the required mechanism.

Scope guidance:
- Always run the platform static analysis checks (Android: Ktlint, Detekt, Lint; iOS: SwiftLint).
- Skip UI-related scripts or rules if UI was not modified.

---

### Stage 6 — Knowledge Capture ⏭️ Skip unless change is non-obvious
**INVOKE** the `knowledge-capture` skill via the Skill tool (name: `knowledge-capture`). Reading the SKILL.md manually is not a substitute — the Skill tool is the required mechanism.

Only run if the contract change involves a tricky mapping, a breaking change, a non-standard pattern, or a decision future agents need to understand.

---

## Output

- Updated `sharedContracts/openapi.yaml`
- Updated DTOs, mappers, local database entities (if affected)
- Updated domain models and use cases (if affected)
- Updated screens/ViewModels (if UI scope)
- Integration tests for every changed endpoint using shared JSON scenarios
- `$FEATURE_DIR/summary.md` with every stage recorded through its gate or `record-stage.py`, and its evidence
- Rule Applicability decisions preserved with evidence for every Required row

---

## Done When

**All of the following must be true:**
- [ ] `sharedContracts/openapi.yaml` reflects the new contract
- [ ] No DTOs referenced outside the data layer
- [ ] All changed API endpoints have at least one integration test using shared JSON scenarios
- [ ] Platform static analysis passes with zero new violations on every affected app
- [ ] Navigation and coverage harness checks pass when their rules are triggered
- [ ] Build passes on every affected app (`./gradlew assembleDebug` / `xcodebuild … build`)
- [ ] Unit + integration tests pass on every affected app (`./gradlew testDebugUnitTest` / `xcodebuild … test`)
- [ ] `python3 harness/scripts/record-stage.py "$FEATURE_DIR" --check --require-complete` exits 0, and `summary.md` cites each stage's artifact

**APPROVED →** This skill is complete. Return control to the caller or close the task.
