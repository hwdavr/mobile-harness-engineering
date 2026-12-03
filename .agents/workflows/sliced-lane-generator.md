---
description: Implement an approved complex Android and/or iOS feature slice through sliced-lane-generator stages.
---

# Workflow: Harness Generator

The orchestrator (the main session) runs each slice. The Role column of the
[stage profile](../../harness/templates/summary-profiles/sliced-lane-generator.md) names who runs each
stage: a fresh `implementer` for Implement and Code Quality Fix, a fresh `tester` for Test, and the
orchestrator for the rest. An `evaluator` reviews completed evidence through
[harness-evaluation](harness-evaluation.md).
Delegate one fresh subagent per stage and follow [delegation](../agents/delegation.md).

Read and follow Product documentation flow (rule `PRODUCT-DOCS`). Load affected living capability requirements before scoping or reviewing this change. Dated complex-change contracts and evidence belong under `.scratch/`.

## When to use
Use this workflow as the orchestrator of an approved slice. This workflow ensures that you are properly oriented, verify safety baselines, implement features surgical-by-surgical, test continuously on runtime, and commit clean states back to the repository.

## Planning Authorization

This workflow starts only after the user approves the sliced-lane package from `harness-planning` Stage 3 in one dated `.scratch/<YYYY-MM-DD>-<feature-id>/` workspace: the approved `intent.md`, `design.md`, and `specs/` deltas, `implementation-plan.md`, `test-plan.md`, `tasks.md`, and `feature_list.json`. That approval authorizes implementation of the selected slice. Do not generate or request approval for a duplicate plan in this workflow; the slice's `feature_list.json` entry, its `tasks.md` phase, its `### US-n` acceptance tests in `test-plan.md`, the design, and the plan are the plan of record.

Before implementation begins, preserve the approved Rule Applicability decisions from
the feature specification in the slice evidence and carry each Required row into its
implementation and verification records.

---

## Gate Semantics

Every required stage gate is a hard stop. A gate may advance only after its command exits
`0` and its required evidence is recorded. Any failure or unavailable prerequisite must
be recorded as `⚠️ Blocked` or non-passing, and the workflow must stop before the next stage.

---

## 🔄 Stage Execution Pipeline

> **Routing**: If the active feature's tracker status is `To be fixed`, **stop here** — this workflow does not apply. Instead, follow the **[harness-fix workflow](harness-fix.md)** in full. It runs the Fix Mode Pipeline (resolve every `code_review` / `test_review` finding and update the per-finding status inside those reports, then transition to `To be human reviewed`). Stages 1–9 below apply only when implementing a new slice (status `In Progress` / `Awaiting implementation approval`).

### Stage 1 — Orient
Before making any changes or planning code, gather complete session and git context. Select the next task to implement.
*   **Action**: **INVOKE** the `feature-orient` skill via the Skill tool (name: `feature-orient`). Reading the SKILL.md manually is not a substitute — the Skill tool is the required mechanism.
*   **Action**: Run `bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> sliced-lane-generator orient "$FEATURE_DIR" "$FEATURE_ID"` after the orientation skill completes; when it passes it records the slice's **Orient** stage. If it fails, record `--stage Orient --blocked "<reason>"` and stop.
*   **Stage recording**: `summary.md`'s Stage Progress table is generated from receipts; never edit it. Record each later stage with `python3 harness/scripts/record-stage.py "$FEATURE_DIR" --slice "$FEATURE_ID" --stage "<Stage>" --platform <android|ios> -- <verifying command>` (recorded only on exit 0), or `--evidence <path>`, `--na "<reason>"`, `--blocked "<reason>"`. Write the stage's evidence lines under `## Slice $FEATURE_ID` in `summary.md`.
*   **Objective**: Run `bash harness/scripts/check-feature-lifecycle.sh`, select the approved `.scratch/` workspace from the Harness Feature Tracker by status, run `bash harness/scripts/print-context-index.sh --platform <android|ios> --feature-dir "$FEATURE_DIR" --slice "$FEATURE_ID"`, and establish `implementation-plan.md`, the slice's `test-plan.md` section, and `feature_list.json` as the approved change-scope and execution authorities; read linked capability requirements for product intent. The slice section `## Slice $FEATURE_ID` must exist in `$FEATURE_DIR/summary.md` and records their paths and hashes as Context Provenance; it does not duplicate scope, acceptance criteria, or the Rule Applicability matrix. Read and validate `$FEATURE_DIR/platform-capability-matrix.md` when the feature is platform-bound (`platform_validation.required: true`). If the index reports `affects_ui: true`, read `docs/product/design_system.md`, the approved feature `UI_contract.md`, and each state's `design/*.layout.json` (extracted from the canonical design source; `check-ui-contract.py` rejects a stale one) before implementation. The PNG exports are a review aid only.
*   **Gate**: `check-stage-artifacts.sh --platform <android|ios> sliced-lane-generator orient` must exit `0` and find the `## Slice $FEATURE_ID` section in `$FEATURE_DIR/summary.md`. A missing section or missing feature id is `⚠️ Blocked`; do not advance to Setup.

### Stage 2 — Setup
Verify target emulator/device runtime environment readiness.
*   **Action**:
    1. Check runtime availability for each affected platform:
        ```bash
        adb devices                       # Android
        xcrun simctl list devices booted  # iOS
        ```
    2. **Record** `--stage Setup` per platform with the runtime check as its command (`-- adb devices`, `-- xcrun simctl list devices booted`), or `--na "<reason>"` when no runtime is required.
*   **Objective**: Confirm device availability for runtime testing. Prefer an emulator/simulator for on-device UI tests (e.g. `ANDROID_SERIAL=emulator-5554`, a booted iPhone simulator UDID), and fall back to a connected physical device only when none is present. Register progress in the summary.

### Stage 3 — Verify Baseline
Ensure that the existing codebase compiles and all tests pass before making any changes. The previous session or developer may have introduced bugs or broken tests.
*   **Action**:
    1. The harness runs this gate: recording Setup triggers it per platform (agent hook), running the source-rule bundle, build, and unit tests from each app root, or reusing the last green Test and Code Quality Fix when the app source is unchanged (`source_sha256`). It records `Verify Baseline` as complete or blocked and keeps the full output under `$FEATURE_DIR/evidence/stage-gates/`.
    2. If the stage is not recorded after Setup (no hook), run it in one call per platform:
        ```bash
        python3 harness/scripts/run-stage-gate.py "$FEATURE_DIR" --stage "Verify Baseline" --platform <android|ios> --slice "$FEATURE_ID"
        ```
*   **Objective**: Confirm the repository is in a perfectly stable, compilable, and green state. If the baseline is broken, stop and fix existing regressions first! Record failures under `## Slice $FEATURE_ID` in `$FEATURE_DIR/summary.md`.

### Stage 4 — Implement
Build out the selected feature across the necessary layers.
*   **Action**:
    1. **INVOKE** the platform `implementation` skill via the Skill tool (`android-implementation` / `ios-implementation`, for each affected platform). Reading the SKILL.md manually is not a substitute — the Skill tool is the required mechanism.
    2. **Record** `--stage Implement` per platform with the build as its command (`-- ./gradlew assembleDebug`, `-- xcodebuild … build`), and list created/modified files under the slice section.
*   **Objective**: Only the layers and conditional rules selected by the approved slice are implemented, including
    test-target infrastructure when the slice owns a deterministic loopback boundary. Each affected app's build
    (`./gradlew assembleDebug` / `xcodebuild … build`) compiles cleanly, UI changes conform to `docs/product/design_system.md` plus approved feature exceptions, and
    production ViewModels/repositories remain unaware of fixture selection.

This workflow is implementation-first; do not insert a feature-level RED/TDD stage before Stage 4.

### Stage 5 — Test
Verify the correctness of the implemented behavior visually and logically.
*   **Action**:
    1. **INVOKE** the platform `testing` skill via the Skill tool (`android-testing` / `ios-testing`, for each affected platform). Reading the SKILL.md manually is not a substitute — the Skill tool is the required mechanism. Implement every `Acceptance Test Cases` row in the selected user story. The primary acceptance test must exercise the production entry point; an isolated helper or use-case test cannot substitute for user-visible or cross-layer behavior. When the selected slice owns a loopback HTTP server, the acceptance test must drive the shipped app HTTP client path, assert redacted server receipts, and fail on listener/setup failure. Verify through the actual UI/API and meet code coverage targets (overall project **≥ 80%**, ViewModel & Use Case **≥ 90%**).
    2. For every `platform_validation.real_boundary_test_ids` entry listed in the selected slice's `acceptance_test_ids`, run the declared on-device test against the required runtime using the real shipped OS boundary on each affected platform. Do not replace it with a fake recognizer, off-device-only intent assertion, or manually emitted callback. If the emulator, device, model, locale, permission, or platform service is unavailable, let the command fail and record the gate as `Blocked`/`Revise`; do not mark it skipped or passing. A slice that does not own a declared real-boundary test validates the contract without being blocked on a later slice's unimplemented boundary.
    3. If the selected slice declares `requires_visual_verification: true` (the final UI slice), **INVOKE** the `ui-verification` skill via the Skill tool (name: `ui-verification`) for every `UI_contract.md` state: render each review capture at the state's Viewport (Pen frame size and density), run its structural check, present it beside the approved design, and record the user's decision in `$FEATURE_DIR/ui_verification.json`. No screenshot golden is recorded or compared. Run `bash harness/scripts/check-visual-evidence-contract.sh --platform <android|ios> "$FEATURE_DIR" --evaluate`; a missing capture, failing structural check, unregistered component, or unapproved state is `⚠️ Blocked`.
    4. Run `bash harness/scripts/check-journey-registry.sh --platform <android|ios> --run-all` to verify that the current implementation does not regress any existing critical journey. A failure blocks the pipeline.
    5. Run `bash harness/scripts/check-acceptance-test-traceability.sh --platform <android|ios> "$FEATURE_DIR" --test "$FEATURE_ID"` before leaving the Test stage. The command must resolve every selected acceptance row in `test-plan.md` to its source method and, for explicit rich-text appearance claims, the named test must pass the rendered-output contract.
    6. For every acceptance claim that says rich text or an inline formatting mark is visibly rendered, ensure the named test asserts the rendered text's style runs through the platform semantics/accessibility tree and passes `bash harness/scripts/check-rendered-output-contract.sh --platform <android|ios>`. A model/state assertion or device screenshot alone is not rendered-output evidence.
    7. **Record** `--stage Test` per platform with the traceability check of step 5 as its command (or `--blocked "<runtime>"`), and write coverage percentages, passed test counts, platform matrix results, and any blocked runtime under the slice section.
    8. A failure caused by production code goes through the [Test-fix loop](../agents/delegation.md#test-fix-loop); the Strict Verification Gate's 3-retry limit applies.
*   **Objective**: All local tests pass cleanly, coverage targets are fully met, and verification evidence is documented in the summary.

### Stage 6 — Code Quality Fix
Run all static check suites, lint rules, and custom compliance rules, and resolve all violations.
*   **Harness-run gate**: recording Test triggers this gate per platform (agent hook; see `harness/scripts/lib/stage_gates.py`). When it records `Code Quality Fix` for every affected platform, the stage is done: spawn no implementer. Otherwise continue with the action below.
*   **Action**: **INVOKE** the `code-quality-fix` skill via the Skill tool (name: `code-quality-fix`). Reading the SKILL.md manually is not a substitute — the Skill tool is the required mechanism.
*   **Required gate**: The skill MUST run `bash harness/scripts/check-full-source-rules.sh` from each affected app root after its individual platform checks. This bundle is the authoritative repository-wide architecture, UI-framework, localization, navigation, and test-assertion gate; do not substitute a changed-file invocation.
*   **Objective**: Diagnose and resolve all formatting, quality, localization, and architectural style guidelines issues, recording `Code Quality Fix` per platform with `python3 harness/scripts/run-stage-gate.py "$FEATURE_DIR" --stage "Code Quality Fix" --platform <android|ios> --slice "$FEATURE_ID"`.

### Stage 7 — Update State
Update repository history, project task logs, and product documentation to reflect completion.

> [!IMPORTANT]
> **Strict Verification Gate**: A slice transitions to `passing` **only** after every acceptance-test command from the slice's `### US-n` section of `$FEATURE_DIR/test-plan.md` exits `0`, with evidence attached per Test ID. Up to 3 fix retries per failing command; unresolved after 3 → `blocked`. Reuse Test-stage evidence only when `bash harness/scripts/check-evidence-receipt.sh` validates unchanged source/config/command/runtime hashes. Platform-boundary owners require `check-platform-evidence.sh --platform <android|ios> --evaluate --slice "$FEATURE_ID"` exit 0. Visual-verification owners require `check-visual-evidence-contract.sh --platform <android|ios> --evaluate` exit 0, meaning `$FEATURE_DIR/ui_verification.json` records an approved conformance review and a passing structural check for every `UI_contract.md` state. Never record, verify, or compare a screenshot golden.

*   **Action**:
    1. Once verification passes and evidence is attached, update `$FEATURE_DIR/feature_list.json` and the `## Slice $FEATURE_ID` section of `$FEATURE_DIR/summary.md`.
    2. Update `docs/product/product.md` directly:
        *   Reconcile affected living capability requirement files with verified behavior and link evidence.
        *   Update capability links in the overview only where navigation changes. Detailed behavior belongs in the existing capability files.
        *   Do not edit capability requirements per slice. When every slice is `passing`, run `python3 harness/scripts/archive-change.py "$FEATURE_DIR"` once to merge the `specs/` deltas; until then delivered-but-unarchived behavior stays in the workspace.
        *   Update the `*Document last updated*` date at the bottom of the file.
        *   If every feature in `$FEATURE_DIR/feature_list.json` is now `passing`, update the Harness Feature Tracker status to `To be reviewed` in place and update its date/notes (do not move or rename the workspace). **NEVER transition directly to `To be human reviewed`** — only the Evaluator agent (via `harness-evaluation`) is authorized to make that transition after scoring. Otherwise, keep the Harness Feature Tracker `In Progress` while slices remain.
        *   Run `bash harness/scripts/check-feature-lifecycle.sh` after the tracker update. Do not claim completion or commit if it fails.
    3. If the shipped slice has `production_journey.required: true`, register the journey in `docs/product/journey-registry.yaml` using the values from the test plan's Production Journey Planning Contract. Run `bash harness/scripts/check-journey-registry.sh --platform <android|ios> --validate` to confirm the entry is well-formed.

    4. Commit only the **source code, test changes, and product documentation** for the implemented feature:
        ```bash
        git commit -m "feat(<area>): <short description of implemented feature>"
        ```
    5. **Record** `--stage "Update State" -- bash harness/scripts/check-feature-lifecycle.sh` (the receipt stores the commit), and log the verification outcome under the slice section.
*   **Objective**: Ensure all state updates are backed by mechanical, verifiable evidence. The stable product workspace remains at the same path throughout delivery.

### Stage 8 — Clean Exit
Ensure that the final repository state is clean, verified, and fully prepared for the next developer or agent session.

> [!IMPORTANT]
> Follow [`clean-state-checklist-template.md`](../../harness/templates/clean-state-checklist-template.md) (Core + triggered sections; omit with `N/A — <reason>`). Produce `$FEATURE_DIR/session-handoff.md` per [`session-handoff-template.md`](../../harness/templates/session-handoff-template.md). Never move the feature directory.

*   **Action**:
    1. Verify all checklist criteria, reference fresh Test and Code Quality evidence, and write `$FEATURE_DIR/session-handoff.md`. Re-run only a verification command invalidated by a later relevant change.
    2. **Record** `--stage "Clean Exit" --evidence "$FEATURE_DIR/session-handoff.md"`, and document key outcomes, open items, and handoff decisions under the slice section.
    3. Apply rule `RETENTION`: run `python3 harness/scripts/prune-harness-artifacts.py --apply`. Cite every run this slice relies on by its full `.qa-artifacts/<run>` path in the summary first. A prune failure is reported in the handoff; it does not block the stage.
*   **Objective**: Leave the repository in a completely green, stable, and self-documenting state that a fresh session can immediately pick up and resume.

### Stage 9 — Install App To Device
Install the completed debug build when the slice affects UI, requires instrumented/platform
verification, or the user explicitly requests installation. Otherwise record
`N/A — no device runtime or installation boundary in the approved scope`.

*   **Action**:
    1. Install the app on each affected platform:
        ```bash
        ./gradlew installDebug                      # Android, every connected device/emulator
        xcrun simctl install booted <path/to/App.app>  # iOS, after an xcodebuild simulator build
        ```
    2. **Record** `--stage "Install App To Device"` per platform with the install command as its command (or `--na`/`--blocked` with the reason), and log the connected device IDs under the slice section.
*   **Objective**: Leave the implemented feature installed on every connected runtime device for immediate manual review.
*   **Gate**: When required, the install command must exit 0; failure or no connected device is
    `⚠️ Blocked`. When not required, the explicit N/A rationale completes the stage without an
    install command.

## Product Requirements Reconciliation

Before closing this change, read each affected capability file in full and reconcile its existing claims in place against delivered behavior and verification. Replace or retire stale statements instead of appending a dated proposal beside them. Preserve unverified scope and pending review. Record each affected prior claim in `$FEATURE_DIR/summary.md` under `## Product Requirement Reconciliation`, with columns `Capability file`, `Existing claim reviewed`, `Disposition` (`Replace`, `Retire`, `Retain`, or `Confirm unchanged`), `Current requirement location or retired status`, and `Evidence / qualification`. Quote an exact, concise prior excerpt; the checker rejects a replaced/retired excerpt that remains or a retained/unchanged excerpt that is absent. For an already-correct bug contract, use `Confirm unchanged` and explain why. Run `python3 harness/scripts/check-product-docs.py --change-dir "$FEATURE_DIR" --summary "$FEATURE_DIR/summary.md"` and the lifecycle validator. Relocation never renews approvals or runtime evidence.
