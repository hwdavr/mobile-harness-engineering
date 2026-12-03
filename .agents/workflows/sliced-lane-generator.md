---
description: Implement an approved complex Android and/or iOS feature slice through sliced-lane-generator stages.
---

# Workflow: Sliced-Lane Generator

The orchestrator (the main session) runs each slice. The Role column of the
[stage profile](../../harness/templates/summary-profiles/sliced-lane-generator.md) names who runs each
stage: a fresh `implementer` for Implement and Code Quality Fix, a fresh `tester` for Test, and the
orchestrator for the rest. An `evaluator` reviews completed evidence through
[harness-evaluation](harness-evaluation.md).
Delegate one fresh subagent per stage and follow [delegation](../agents/delegation.md).

Read and follow Product documentation flow (rule `PRODUCT-DOCS`). Load affected living capability
requirements before scoping or reviewing this change. Dated complex-change contracts and evidence
belong under `.scratch/`.

## When to use

The next slice of a sliced-lane feature whose package the user approved at `harness-planning`
Stage 3, in one dated `.scratch/<YYYY-MM-DD>-<feature-id>/` workspace: `intent.md`, `design.md`,
`specs/` deltas, `implementation-plan.md`, `test-plan.md`, `tasks.md`, and `feature_list.json`. That
approval authorizes the slice; never generate or request approval for a duplicate plan. The slice's
`feature_list.json` entry, its `tasks.md` phase, its `### US-n` acceptance tests in `test-plan.md`,
the design, and the plan are the plan of record. Carry the approved Rule Applicability decisions
into the slice evidence, and each Required row into its implementation and verification records.

If the tracker status is `To be fixed`, stop: follow [harness-fix](harness-fix.md) instead.

## Stage recording and gates

`summary.md`'s Stage Progress table is generated from receipts with the
[stage profile](../../harness/templates/summary-profiles/sliced-lane-generator.md); never edit it.
A stage gate records its stage when it passes; record every other stage with
`python3 harness/scripts/record-stage.py "$FEATURE_DIR" --slice "$FEATURE_ID" --stage "<Stage>"
--platform <android|ios> -- <verifying command>` (recorded only on exit 0), or `--evidence <path>`,
`--na "<reason>"`, `--blocked "<reason>"`. Write each stage's evidence lines under
`## Slice $FEATURE_ID` in `summary.md`.

Every required stage gate is a hard stop. A gate advances only after its command exits `0` and its
evidence is recorded. Any failure or unavailable prerequisite is recorded `⚠️ Blocked` or
non-passing, and the workflow must stop before the next stage.

```text
Orient → Setup → Verify Baseline → Implement → Test → Code Quality Fix → Update State → Clean Exit → Install
```

---

### Stage 1 — Orient

**INVOKE** `feature-orient`. Run `bash harness/scripts/check-feature-lifecycle.sh`, select the
approved workspace from the Harness Feature Tracker by status, and run
`bash harness/scripts/print-context-index.sh --platform <android|ios> --feature-dir "$FEATURE_DIR" --slice "$FEATURE_ID"`.
`implementation-plan.md`, the slice's `test-plan.md` section, and `feature_list.json` are the
change-scope and execution authorities; linked capability requirements give product intent.
`## Slice $FEATURE_ID` in `summary.md` records their paths and hashes as Context Provenance and does
not duplicate scope, acceptance criteria, or the Rule Applicability matrix. Platform-bound features
(`platform_validation.required: true`) read and validate `platform-capability-matrix.md`. When the
index reports `affects_ui: true`, read `docs/product/design_system.md`, `UI_contract.md`, and each
state's `design/*.layout.json` (`check-ui-contract.py` rejects a stale one); PNG exports are a
review aid only.
Gate: `bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> sliced-lane-generator orient "$FEATURE_DIR" "$FEATURE_ID"`
(records Orient; it requires the `## Slice $FEATURE_ID` section). On failure record
`--stage Orient --blocked "<reason>"`.

### Stage 2 — Setup

Record `--stage Setup` per platform with the runtime check as its command (`-- adb devices`,
`-- xcrun simctl list devices booted`), or `--na "<reason>"` when no runtime is required. Prefer an
emulator/simulator for on-device tests; fall back to a physical device only when none is present.

### Stage 3 — Verify Baseline

Recording Setup triggers this gate per platform (agent hook; see `harness/scripts/lib/stage_gates.py`):
source-rule bundle, build, and unit tests, or reuse of the last green Test and Code Quality Fix on
unchanged source (`source_sha256`). Output stays under `$FEATURE_DIR/evidence/stage-gates/`. If the
stage is not recorded after Setup, run
`python3 harness/scripts/run-stage-gate.py "$FEATURE_DIR" --stage "Verify Baseline" --platform <android|ios> --slice "$FEATURE_ID"`.
A broken baseline is `Blocked`: fix the existing regressions before the slice starts.

### Stage 4 — Implement

**INVOKE** the platform `implementation` skill (`android-implementation` / `ios-implementation`).
Implement only the layers and conditional rules the slice selects, including test-target
infrastructure when the slice owns a deterministic loopback boundary. UI follows
`docs/product/design_system.md` plus approved exceptions; production ViewModels/repositories stay
unaware of fixture selection. Implementation comes first: no feature-level RED/TDD stage.
Gate: each affected app builds (`./gradlew assembleDebug` / `xcodebuild … build`). Record
`--stage Implement` per platform with the build as its command, and list created/modified files
under the slice section.

### Stage 5 — Test

**INVOKE** the platform `testing` skill (`android-testing` / `ios-testing`) and implement every
`Acceptance Test Cases` row of the selected user story.

- The primary acceptance test exercises the production entry point; an isolated helper or use-case
  test cannot substitute for user-visible or cross-layer behavior. A slice that owns a loopback HTTP
  server drives the shipped app HTTP client path, asserts redacted server receipts, and fails on
  listener/setup failure.
- Each `platform_validation.real_boundary_test_ids` entry in the slice's `acceptance_test_ids` runs on
  the required runtime against the real shipped OS boundary — never a fake recognizer, off-device
  intent assertion, or manually emitted callback. An unavailable emulator, device, model, locale,
  permission, or service fails the command and records `Blocked`/`Revise`, never skipped or passing.
  A slice that does not own a real-boundary test is not blocked on a later slice's boundary.
- A slice with `requires_visual_verification: true` **INVOKE**s `ui-verification` for every
  `UI_contract.md` state: capture at the state's Viewport, structural check, side-by-side review, and
  the user's decision in `$FEATURE_DIR/ui_verification.json`. No screenshot golden is recorded or
  compared. Then run `bash harness/scripts/check-visual-evidence-contract.sh --platform <android|ios> "$FEATURE_DIR" --evaluate`.
- An acceptance claim that rich text or an inline mark is visibly rendered needs a test that asserts
  style runs through the semantics/accessibility tree and passes
  `bash harness/scripts/check-rendered-output-contract.sh --platform <android|ios>`; a model assertion
  or screenshot alone is not rendered-output evidence.

Gate: `bash harness/scripts/check-journey-registry.sh --platform <android|ios> --run-all` passes, and
`bash harness/scripts/check-acceptance-test-traceability.sh --platform <android|ios> "$FEATURE_DIR" --test "$FEATURE_ID"`
resolves every selected acceptance row to its source method. Record `--stage Test` per platform with
the traceability check as its command (or `--blocked "<runtime>"`), and write passed counts, platform
matrix results, and any blocked runtime under the slice section. Coverage is gated in Stage 6. A
failure caused by production code goes through the
[Test-fix loop](../agents/delegation.md#test-fix-loop); the Strict Verification Gate's 3-retry limit
applies.

### Stage 6 — Code Quality Fix

Recording Test triggers this gate per platform (agent hook; see `harness/scripts/lib/stage_gates.py`):
lint, the full source-rule bundle (`check-full-source-rules.sh`, never a changed-file invocation), and
`check-coverage.sh` (80% overall). When it records `Code Quality Fix` for every affected platform, the
stage is done: spawn no implementer. Otherwise **INVOKE** `code-quality-fix`, fix root causes, and
rerun `python3 harness/scripts/run-stage-gate.py "$FEATURE_DIR" --stage "Code Quality Fix" --platform <android|ios> --slice "$FEATURE_ID"`.

### Stage 7 — Update State

> [!IMPORTANT]
> **Strict Verification Gate**: A slice transitions to `passing` **only** after every acceptance-test command from the slice's `### US-n` section of `$FEATURE_DIR/test-plan.md` exits `0`, with evidence attached per Test ID. Up to 3 fix retries per failing command; unresolved after 3 → `blocked`. Reuse Test-stage evidence only when `bash harness/scripts/check-evidence-receipt.sh` validates unchanged source/config/command/runtime hashes. Platform-boundary owners require `check-platform-evidence.sh --platform <android|ios> --evaluate --slice "$FEATURE_ID"` exit 0. Visual-verification owners require `check-visual-evidence-contract.sh --platform <android|ios> --evaluate` exit 0, meaning `$FEATURE_DIR/ui_verification.json` records an approved conformance review and a passing structural check for every `UI_contract.md` state. Never record, verify, or compare a screenshot golden.

1. Update `$FEATURE_DIR/feature_list.json` and the slice section of `summary.md`.
2. Reconcile product requirements. Read each affected capability file in full and reconcile its
   existing claims in place against delivered, verified behavior: replace or retire stale statements
   instead of appending beside them, and preserve unverified scope and pending review. In `summary.md`
   add `## Product Requirement Reconciliation` with columns `Capability file`,
   `Existing claim reviewed`, `Disposition` (`Replace`, `Retire`, `Retain`, `Confirm unchanged`),
   `Current requirement location or retired status`, and `Evidence / qualification`, quoting an exact,
   concise prior excerpt (for an already-correct bug contract, `Confirm unchanged` with the reason).
   Update overview links in `docs/product/product.md` only where navigation changes, and its
   `*Document last updated*` date. Do not edit capability requirements per slice: when every slice is
   `passing`, run `python3 harness/scripts/archive-change.py "$FEATURE_DIR"` once to merge the
   `specs/` deltas. Run
   `python3 harness/scripts/check-product-docs.py --change-dir "$FEATURE_DIR" --summary "$FEATURE_DIR/summary.md"`.
   Relocation never renews approvals or runtime evidence.
3. When every feature in `feature_list.json` is `passing`, set the Harness Feature Tracker to
   `To be reviewed` in place (never move or rename the workspace); otherwise keep it `In Progress`.
   **Never** set `To be human reviewed`: only the evaluator does that, through `harness-evaluation`.
4. When the slice has `production_journey.required: true`, register the journey in
   `docs/product/journey-registry.yaml` from the test plan's Production Journey Planning Contract and
   run `bash harness/scripts/check-journey-registry.sh --platform <android|ios> --validate`.
5. Run `bash harness/scripts/check-feature-lifecycle.sh`; do not claim completion or commit if it
   fails. Commit only the slice's source, test, and product-documentation changes:
   `git commit -m "feat(<area>): <short description>"`.

Record `--stage "Update State" -- bash harness/scripts/check-feature-lifecycle.sh` (the receipt
stores the commit).

### Stage 8 — Clean Exit

Follow [`clean-state-checklist-template.md`](../../harness/templates/clean-state-checklist-template.md)
(Core + triggered sections; omit with `N/A — <reason>`) and write `$FEATURE_DIR/session-handoff.md`
per [`session-handoff-template.md`](../../harness/templates/session-handoff-template.md), citing fresh
Test and Code Quality evidence; re-run only a command invalidated by a later relevant change. Record
`--stage "Clean Exit" --evidence "$FEATURE_DIR/session-handoff.md"`. Then apply rule `RETENTION`:
cite every run the slice relies on by its full `.qa-artifacts/<run>` path in `summary.md`, and run
`python3 harness/scripts/prune-harness-artifacts.py --apply`. A prune failure is reported in the
handoff, not blocking. Never move the feature directory.

### Stage 9 — Install App To Device

When the slice affects UI, needs instrumented/platform verification, or the user asks: install on
each affected platform (Android `./gradlew installDebug` on every connected device; iOS
`xcrun simctl install booted <App.app>`); record `--stage "Install App To Device"` per platform with
the install as its command, and device IDs under the slice section. Otherwise record
`--na "no device runtime or installation boundary in the approved scope"`. Failure or no connected
device is `--blocked`.
