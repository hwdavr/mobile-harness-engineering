---
name: bug-fixing
description: Diagnose and fix an Android or iOS bug - reproduce it with a failing test (RED), get the Fix Plan approved, then fix and verify GREEN.
---

# Skill — Bug Fixing

Use for a defect, crash, ANR, regression, test failure, or unexpected behavior. Invoke
[product-documentation](../product-documentation/SKILL.md) for the affected capability and reconciliation; for runtime, UI, navigation,
IME, or rich-text bugs, rule `RUNTIME-EVIDENCE`, which owns
those boundary requirements. Apply each stage skill through the Skill tool, or read its `SKILL.md`
and record the missing interface, as `AGENTS.md` requires.

```text
Root Cause & Reproduction (RED) → Fix Plan ⛔ → Implementation → Testing (GREEN) → Code Quality → Review ⛔
```

**Workspace**: `FEATURE_DIR=.scratch/<YYYY-MM-DD>-fix-<short-name>/` holds two files:
`implementation-plan.md` (root cause, reproduction test, fix plan, verification) and `summary.md`
(`**Type**: bugfix`; tests, evidence, and the Stage Progress generated from gate receipts with the
bug-fixing profile; record stages without a gate via `harness/scripts/record-stage.py`), plus a
Harness Feature Tracker row (`Planning`). No `test-plan.md` or `tasks.md`. A bug that restores
specified behavior adds no `intent.md` or `specs/`; the plan cites the violated
`<capability>.md#FR-###`. A wrong or missing requirement is a behavior change: route that part
through `harness-planning`.

Three gates, run from the repo root:
`bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> bug-fixing <stage> "$FEATURE_DIR"`
with stage `bug-reproduction`, `implementation-plan` (after `analyze` passes), and `testing`.

---

### Stage 1 — Root Cause & Reproduction

Read the affected capability file(s). Write `implementation-plan.md` from its template with the
Product Requirements row (`none — restores <capability>.md#FR-###`), all ten Rule Applicability
rows for the fix scope, and the bug fragment's `## Root Cause & Reproduction`
(`harness/templates/implementation-plan-fragments/bug.md`: expected vs. actual, fault localization
UI → VM → UC → Repo → API, root cause "triggered when <cond>, causing <behavior>") and, for UI
bugs, `## Screen States`.

Runtime evidence: when coming from Exploratory QA, read the finding once with
`python3 harness/scripts/read-qa-bug-context.py --report .qa-artifacts/<run-id>/report.json --finding <finding-id>`
and record `### Exploratory QA Handoff` (Report, Finding); do not rerun QA, and collect only
evidence the finding lacks. Otherwise, for runtime-dependent bugs, reproduce with `agent-device`
(open, follow the path, inspect UI and logs, close) and record device, build, steps, and results.

Then prove the root cause with a failing test before any fix. Do not change application code in this
stage. Pick the
**lowest** layer that reproduces the root cause, and load only its guidance:

| Bug type | Layer | Load |
|---|---|---|
| Logic / calculation error | Unit test (Android `app/src/test/`; iOS app's unit-test target) | `testing-practices.md` |
| Data flow / API mapping / error state | Integration test (same unit-test targets) | `testing-practices.md`; `shared-json-scenarios` when an API response is involved |
| Rendered visual mismatch | Structural semantics test (bounds, order, visibility) or span-style assertion for rich text; the fix is later confirmed by `ui-verification` | `ui-verification` |
| Unresponsive element, navigation crash, deep link, or other runtime behavior | On-device UI test (Android `app/src/androidTest/`; iOS app's UI-test target) | `testing-runtime-evidence.md` |

Write the minimal test that targets the root cause statement, named
`given <precondition>, when <action>, then <expected outcome>`. Use shared JSON scenarios for API
responses, never inline mock data. With an Exploratory QA handoff, design the test from the
finding's observed trigger and outcome; the QA report alone is not a reproduction. Add a
skip marker (Android `@Ignore("BUG: … — remove when fixed")`; iOS `XCTSkip("BUG: …")` /
`.disabled("BUG: …")`) only if the test would block CI before the fix lands.

Run it from the affected app root:
- Android: `./gradlew :app:testDebugUnitTest --tests '<FullyQualifiedTestClass>'`, or
  `ANDROID_SERIAL=<serial> bash harness/scripts/run-android-instrumented-tests.sh --class <FullyQualifiedTestClass>[#method]`.
- iOS: use the app's Xcode test command and destination with
  `-only-testing:<target>/<test-class>` or `-only-testing:<target>/<test-class>/<method>`.
  Resolve the target from the platform adapter's `UNIT_TEST_TARGET` or `UI_TEST_TARGET`.
The command must exit non-zero with an assertion failure that matches the root cause, not a
compilation error or an unrelated failure. A test that passes immediately means the root cause or
the test is wrong: fix it and rerun.

Tag the test `repro:<change-id>` and `<capability>#AC-###` (`harness/scripts/lib/test_tags.py`), then
record `### Reproduction Test` under Root Cause & Reproduction as the fragment defines (Layer, Run
result `FAILED — <key failure message>`).

Gate: `bug-reproduction` exits 0 (tracker row, Rule Applicability, root cause, QA handoff, RED
reproduction test). ⛔ If no test can reproduce the root cause, surface it to the user.

### Stage 2 — Fix Plan ⛔

Apply `implementation-plan`: complete the plan with the minimal fix (Phase 1 Project Structure),
the skip marker to remove, Rule Applicability re-checked against the fix with planned work and
evidence for every `Required` row, and the fragment's `## Verification` — the reproduction test,
related existing tests, any new regression outcome and layer, and, for UI bugs, the affected
`UI_contract.md` states. Name no test files or methods; Testing writes the rows.

Gate: `analyze` exits 0. ⛔ Present the Fix Plan and wait for explicit approval. Then set the plan
Status, move the tracker to `In Progress`, and run the `implementation-plan` gate.

### Stage 3 — Implementation

Implement from the approved `implementation-plan.md`: its Root Cause, file list, and Rule
Applicability decisions. Make only the approved minimal fix in the affected layers; no refactors
beyond the plan. Follow the L1 rules and `implementation-rules.md`. Load a conditional rule only
when its Rule Applicability row is `Required`/excepted or the fix newly triggers it:
the platform UI-framework rule (`compose-rules.md` / `swiftui-rules.md`), `localization-rules.md`, and the design system for UI; `navigation-rules.md`
(NAV); `api-contract-rules.md` (API — update `sharedContracts/openapi.yaml` first);
`analytics-rules.md` (ANL); `observability.md` (OBS); the platform security rule (SEC). A local
database schema change ships a migration (Android Room `AppDatabase` version; iOS SwiftData schema
version). Remove the reproduction test's skip marker. The affected app builds
(`./gradlew assembleDebug` / `xcodebuild … build`); record the stage with `record-stage.py`.

### Stage 4 — Testing

Load `testing-practices.md`; add `testing-runtime-evidence.md` when the claim needs an OS
runtime. Implement what the plan's `## Verification` calls for and write it in `summary.md`
(`summary-template.md`): `## Tests` (the reproduction test first) and `## Production Journey Boundary`
when `NAV` is `Required`. Tag the tests of the named states `state:<State ID>`, and the keyboard tests
when `UI_contract.md` declares IME states. UI bugs apply `ui-verification` to the touched states. Make the
reproduction test GREEN, and add regression tests only for fix branches it does not cover. Run
suite-scoped selectors for the reproduction test and existing tests that cover the changed code:
Android `./gradlew :app:testDebugUnitTest --tests '<Class>'` and instrumented tests via
`ANDROID_SERIAL=<serial> bash harness/scripts/run-android-instrumented-tests.sh --class <Class>[#method]`
(never Gradle connected tasks — they uninstall the app); iOS `xcodebuild test … -only-testing:<Target>/<Class>`.
Record each run in `## Test Evidence` (command, exit code, non-zero executed count, result report).
Map every `Required` Rule Applicability row to test, static-check, or review evidence. A required
runtime that is unavailable is `Blocked`, never replaced by an off-device or fake test. Cap: 2
revision rounds, then surface the failure to the user.

Gate: `testing` exits 0 — it checks the summary's tests, the UI contract at runtime, the
production journey when `NAV` is `Required`, and, for UI bugs, the conformance review. Rich-text
fixes also run `bash harness/scripts/check-rendered-output-contract.sh --platform <android|ios>`.

### Stage 5 — Code Quality Fix

The harness runs Code Quality Fix after the Testing receipt (`harness/scripts/run-stage-gate.py`);
fix its findings and rerun it until it passes. Confirm the skip marker is removed and no unrelated
changes slipped in.


### Stage 6 — Independent Review ⛔

Present the fix and results and ask whether to start independent review; record the decision in
`summary.md`. After approval, a fresh evaluator runs
[Independent review](../../agents/evaluator.md#independent-review).

### Close

Reconcile affected capability claims in place and record them in the summary's
`## Product Requirement Reconciliation` table (use `Confirm unchanged` with a reason for an
already-correct contract), as the product documentation flow defines. Run
`python3 harness/scripts/check-product-docs.py --change-dir "$FEATURE_DIR" --summary "$FEATURE_DIR/summary.md"`
and the lifecycle validator, then set the tracker row to `Complete`.
