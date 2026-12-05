---
name: bug-fixing
description: Diagnose and fix an Android or iOS bug - reproduce it with a failing test (RED), get the Fix Plan approved, then fix and verify GREEN.
---

# Skill — Bug Fixing

Use for a defect, crash, ANR, regression, test failure, or unexpected behavior. Follow
Product documentation flow (rule `PRODUCT-DOCS`) and, for runtime, UI, navigation,
IME, or rich-text bugs, rule `RUNTIME-EVIDENCE`, which owns
those boundary requirements. Apply each stage skill through the Skill tool, or read its `SKILL.md`
and record the missing interface, as `AGENTS.md` requires.

```text
Root Cause → Reproduction (RED) → Fix Plan ⛔ → Implementation → Testing → Code Quality (+ Install) → Review ⛔
```

**Workspace**: `FEATURE_DIR=.scratch/<YYYY-MM-DD>-fix-<short-name>/` with `summary.md` (`**Type**: bugfix`;
its Stage Progress is generated from gate receipts with the bug-fixing profile; record stages
without a gate via `harness/scripts/record-stage.py`) and a Harness Feature Tracker row (`Planning`). A bug that restores specified
behavior adds no `intent.md` or `specs/`; `implementation-plan.md` cites the violated
`<capability>.md#FR-###`. A wrong or missing requirement is a behavior change: route that part
through `harness-planning`.

---

### Stage 1 — Bug Context & Root Cause

Read the affected capability file(s). Write `implementation-plan.md` from its template with the
Product Requirements row (`none — restores <capability>.md#FR-###`), `## Root Cause & Reproduction`
(fragment `harness/templates/implementation-plan-fragments/bug.md`: expected vs. actual, fault localization UI → VM → UC → Repo → API, root cause "triggered when
<cond>, causing <behavior>"), `## Screen States` for UI bugs, and all ten Rule Applicability rows
for the fix scope. The rest of the plan is completed in Stage 3.

Runtime evidence: when coming from Exploratory QA, read the finding once with
`python3 harness/scripts/read-qa-bug-context.py --report .qa-artifacts/<run-id>/report.json --finding <finding-id>`
and record `## Exploratory QA Handoff` (Report, Finding) in `test-plan.md` from
`harness/templates/test-plan-fragments/bug.md`; do not rerun QA, and
collect only evidence the finding lacks. Otherwise, for runtime-dependent bugs, reproduce with
`agent-device` (open, follow the path, inspect UI and logs, close) and record device, build, steps,
and results.

Gate: `bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> bug-fixing bug-context "$FEATURE_DIR"` exits 0.

### Stage 2 — Bug Reproduction

Prove the root cause with a failing test before any fix. Do not change application code in this
stage. Pick the **lowest** layer that reproduces the root cause, and load only its guidance:

| Bug type | Layer | Load |
|---|---|---|
| Logic / calculation error | Unit test (Android `app/src/test/`; iOS `NotesTakingAppiOSTests/`) | `testing-practices.md` |
| Data flow / API mapping / error state | Integration test (same unit-test targets) | `testing-practices.md`; `shared-json-scenarios` when an API response is involved |
| Rendered visual mismatch | Structural semantics test (bounds, order, visibility) or span-style assertion for rich text; the fix is later confirmed by `ui-verification` | `ui-verification` |
| Unresponsive element, navigation crash, deep link, or other runtime behavior | On-device UI test (Android `app/src/androidTest/`; iOS `NotesTakingAppiOSUITests/`) | `testing-runtime-evidence.md` |

Write the minimal test that targets the Stage 1 root cause statement, named
`given <precondition>, when <action>, then <expected outcome>`. Use shared JSON scenarios for API
responses, never inline mock data. With an Exploratory QA handoff, design the test from the
finding's observed trigger and outcome; the QA report alone is not a reproduction. Add a
skip marker (Android `@Ignore("BUG: … — remove when fixed")`; iOS `XCTSkip("BUG: …")` /
`.disabled("BUG: …")`) only if the test would block CI before the fix lands.

Run it from the affected app root:
- Android: `./gradlew :app:testDebugUnitTest --tests '<FullyQualifiedTestClass>'`, or
  `ANDROID_SERIAL=<serial> bash harness/scripts/run-android-instrumented-tests.sh --class <FullyQualifiedTestClass>[#method]`.
- iOS: `xcodebuild test -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination '<simulator>' -only-testing:<Target>/<TestClass>[/<method>]`.
The command must exit non-zero with an assertion failure that matches the root cause, not a
compilation error or an unrelated failure. A test that passes immediately means the root cause or
the test is wrong: fix it and rerun.

Record `## Reproduction Test` in `test-plan.md` as `harness/templates/test-plan-fragments/bug.md` defines (File, Class, Test name,
Layer, Run result `FAILED ✓`, key failure message), and mark the `Bug Reproduction` row RED in
`summary.md`.

Gate: the test fails RED for the stated root cause with no application code changed;
`bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> bug-fixing bug-reproduction "$FEATURE_DIR"` exits 0.
⛔ If no test can reproduce the root cause, surface it to the user.

### Stage 3 — Fix Plan ⛔

Apply `implementation-plan`: minimal fix citing the reproduction test, the `@Ignore`
to remove, and Rule Applicability re-checked against the fix, with every `Required` row mapped in
`test-plan.md`. UI fixes add `## UI State Verification`; boundary sections follow
testing-runtime-evidence.

Gate: `check-stage-artifacts.sh --platform <android|ios> bug-fixing analyze "$FEATURE_DIR"` exits 0. ⛔ Present the Fix Plan
and test plan; wait for explicit approval. Then set the plan Status, move the tracker to
`In Progress`, and run `check-stage-artifacts.sh --platform <android|ios> bug-fixing implementation-plan "$FEATURE_DIR"`.

### Stage 4 — Implementation

Implement from the approved `implementation-plan.md`: its Root Cause, file list, and Rule
Applicability decisions. Make only the approved minimal fix in the affected layers; no refactors
beyond the plan. Follow the L1 rules and `implementation-rules.md`. Load a conditional rule only
when its Rule Applicability row is `Required`/excepted or the fix newly triggers it:
the platform UI-framework rule (`compose-rules.md` / `swiftui-rules.md`), `localization-rules.md`, and the design system for UI; `navigation-rules.md`
(NAV); `api-contract-rules.md` (API — update `sharedContracts/openapi.yaml` first);
`analytics-rules.md` (ANL); `observability.md` (OBS); the platform security rule (SEC). A local
database schema change ships a migration (Android Room `AppDatabase` version; iOS SwiftData schema
version). Remove the reproduction test's skip marker.
Gate: the affected app builds (`./gradlew assembleDebug` / `xcodebuild … build`). UI bugs then apply `ui-verification` to the touched
states and run `check-stage-artifacts.sh --platform <android|ios> bug-fixing ui-verification "$FEATURE_DIR"` from the repo root.

### Stage 5 — Testing

Load `testing-practices.md`; add `testing-runtime-evidence.md` when the claim needs an OS
runtime. Implement and run every approved case in `test-plan.md`, including
`## UI State Verification` and boundary sections. Make the reproduction test GREEN, and add
regression tests only for fix branches the approved cases do not cover. Run suite-scoped
selectors for the reproduction test and existing tests that cover the changed code:
Android `./gradlew :app:testDebugUnitTest --tests '<Class>'` and instrumented tests via
`ANDROID_SERIAL=<serial> bash harness/scripts/run-android-instrumented-tests.sh --class <Class>[#method]`
(never Gradle connected tasks — they uninstall the app); iOS `xcodebuild test … -only-testing:<Target>/<Class>`. Map every `Required` Rule Applicability
row to test, static-check, or review evidence. Record each selector, exit code, non-zero executed
count, and runtime in `summary.md`. A required runtime that is unavailable is `Blocked`, never
replaced by an off-device or fake test. Cap: 2 revision rounds, then surface the failure to the user.

Gate: the reproduction test and selected related tests pass GREEN with
non-zero executed counts; required on-device boundaries pass on the declared runtime. When `NAV`
is `Required` or the fix touches UI/IME, run `check-stage-artifacts.sh --platform <android|ios> bug-fixing testing "$FEATURE_DIR"`;
rich-text fixes also run `bash harness/scripts/check-rendered-output-contract.sh --platform <android|ios>`.

### Stage 6 — Code Quality Fix

Apply `code-quality-fix`. Gate: its conditions pass, the skip marker is removed, and no unrelated
changes slipped in.

Then install the final build, so the device runs exactly the code under review. When the fix
affects UI, needs platform verification, or the user asks: install on the affected platform (Android
`./gradlew installDebug` on every connected device; iOS `xcrun simctl install booted <App.app>`), replay any Stage 1 `agent-device` journey, and record the command, device IDs,
and exit status in the `Install App To Device` row. Otherwise record that row as a non-runtime
N/A. A required install with no connected device is `Blocked`.

### Stage 7 — Independent Review ⛔

Present the fix and results and ask whether to start independent review; record the decision in
`summary.md`. After approval, a fresh evaluator runs
[Independent review](../../agents/evaluator.md#independent-review).

### Close

Reconcile affected capability claims in place and record them in the summary's
`## Product Requirement Reconciliation` table (use `Confirm unchanged` with a reason for an
already-correct contract), as the product documentation flow defines. Run
`python3 harness/scripts/check-product-docs.py --change-dir "$FEATURE_DIR" --summary "$FEATURE_DIR/summary.md"`
and the lifecycle validator, then set the tracker row to `Complete`.
