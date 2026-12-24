# Test Plan — <Feature Name>

**Feature ID**: `<feature-id>`
**Workspace**: `.scratch/<YYYY-MM-DD>-<feature-id>/`

Use this template for a feature-acceptance QA plan (`test-design`, in `.qa-artifacts/<suite-id>/`).
No change workspace writes `test-plan.md` any more: a feature's plan owns its Verification Strategy
and each slice writes its tests in its `summary.md` section; a bug fix's `implementation-plan.md`
holds the Reproduction Test and `## Verification`, and its tests are written in `summary.md`
([`summary-template.md`](summary-template.md)). Workspaces written before 2026-12-09 keep their
`test-plan.md`, which the gates still read.

The test plan contains planned cases, preconditions, numbered steps, and expected outcomes only.
Record actual execution status, observations, evidence links, and cleanup results in the run's
report; keep verbose artifacts in the run directory.

**Conditional fragments** — add a fragment's sections only when its trigger holds; otherwise
omit them. Headings are gate-checked; copy them verbatim from
[`test-plan-fragments/`](test-plan-fragments/).

| Trigger | Fragment |
|---|---|
| A tested flow crosses a navigation or saved-state boundary | [`nav-journey.md`](test-plan-fragments/nav-journey.md) |
| `UI_contract.md` declares IME State Coverage | [`ime.md`](test-plan-fragments/ime.md) |
| Layer Selection includes ephemeral exploration | [`ephemeral-qa.md`](test-plan-fragments/ephemeral-qa.md) |

---

## Rule Applicability Test Mapping

Canonical decisions: [`implementation-plan.md#rule-applicability`](implementation-plan.md#rule-applicability).
Do not duplicate the ten-row matrix. Map every `Required` row to a test, static check, review
evidence, or documented blocking failure. Update the implementation plan's matrix if a new test
trigger appears.

| Required Rule ID | Planned verification |
|---|---|
| <RULE_ID> | <test IDs, planned command, review check, or verification gap> |

## Acceptance Test Cases

For a shared Android and iOS plan, add sections named
`Acceptance Test Cases — android` and `Acceptance Test Cases — ios` with the same
table columns and matching test IDs. Their execution evidence goes in `summary.md`
`## Test Evidence — android` and `## Test Evidence — ios` (see the summary template).

Every ADDED or MODIFIED `AC-###` scenario in the approved `specs/` deltas has exactly one primary automated test case. A
secondary test is allowed only for a distinct layer. A fallback, error, boundary, or compatibility
outcome needs its own `AC-###` and its own test. Visual appearance is approved through
`## UI State Verification`, not here.

One flat table:

| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |
|---|---|---|---|---|---|---|---|
| TC-01 | AC-### | JVM integration / Instrumented UI | `app/src/.../<Class>Test.kt#<method>` | `sharedContracts/test-scenarios/<scenario>.json` or `N/A — no API` | Given <fixture>, when <event> | Assert <state, output, observable result> | `./gradlew <task> --tests "<fully.qualified.Class>"` |

---

## Layer Selection

Declare each item's execution intent before choosing a layer: maintained regression for
the approved app change, or ephemeral exploration using `exploratory-qa`/`agent-device`.
For ephemeral WireMock checks, name the run-scoped scenario, UI journey, request evidence,
and cleanup; do not invent a permanent test class, shared regression fixture, or CI job.
The integration and instrumented requirements below apply to maintained regression scope.

| Layer | Included | Reason |
|-------|----------|--------|
| Unit tests (Android `app/src/test/`; iOS `<AppTarget>Tests/`) | ✅ / ❌ | |
| Integration tests (unit-test targets, or the on-device loopback boundary) | ✅ / ❌ | |
| On-device UI tests (Android instrumented `app/src/androidTest/`; iOS XCUITest `<AppTarget>UITests/`) | ✅ / ❌ | |
| Ephemeral exploration (`exploratory-qa` / `agent-device`) | ✅ / ❌ | |


## UI State Verification *(UI scope; remove otherwise)*

For a shared Android and iOS plan, use two level-two sections named exactly
`UI State Verification — android` and `UI State Verification — ios`, each with
the same columns and one row per state. Each platform gate validates its own table.

One row per Plan stage ID in `UI_contract.md`. Appearance is approved through a conformance
review, never a screenshot golden: (1) a deterministic review capture rendered at the state's
`UI_contract.md` viewport (the Pen frame's dp size and density) via `@Config` qualifiers, placed
side by side with the approved design for user approval; (2) a structural check on the semantics
tree — required `testTag`s present, in order, with bounds within the contract tolerance.

| Stage ID | Review capture (test#method) | Structural check (test#method) | Command |
|---|---|---|---|
| UI-01 | `app/src/test/java/<package>/roborazzi/<Feature>ReviewCaptureTest.kt#<state>` | `app/src/test/java/<package>/<Feature>StructureTest.kt#<state>` | `./gradlew testDebugUnitTest -Proborazzi.test.record=true --tests "<package>.<Feature>StructureTest" --tests "<package>.roborazzi.<Feature>ReviewCaptureTest"` |

Android example shown. For iOS rows, use the review-capture and structural tests and command defined by
the iOS `ui-verification` skill (`ios/.agents/skills/ui-verification/`).

## Test Cases

List every test case grouped by the class under test. Use concise tables for the case descriptions and stable IDs. Provide concrete, ordered, numbered test steps below each table for every case; Given/When/Then rows alone are insufficient.

### `<ClassName>Test.kt` — Unit

| ID | Given | When | Then |
|----|-------|------|------|
| T1 | \<precondition\> | \<action / trigger\> | \<expected outcome\> |

#### T1 — Detailed steps

1. Arrange the precondition declared in the table.
2. Perform the declared action or trigger.
3. Assert the expected outcome.

### `<ClassName>IntegrationTest.kt` or `<FixtureServer>InstrumentedTest.kt` — Integration

> **MANDATORY**: Every new or exercised API endpoint must have at least one integration test using a shared JSON
> scenario. When a real app-process HTTP boundary is required, the owning test may run in the instrumented target
> beside a local loopback server and must assert request receipts plus the shipped client's observable result.

| ID | Given | When | Then | Shared Scenario |
|----|-------|------|------|-----------------|
| T2 | API returns error | load data | show error UiState | `scenario-error.json` |

#### T2 — Detailed steps

1. Arrange the scenario's API mock.
2. Trigger the load through the class under test.
3. Assert the expected domain or UI state.

### Rendered Output Contract *(when a claim concerns rich text or inline formatting)*

A claim that formatted text is visible (bold, italic, underline, strikethrough, code, monospace)
needs a test that asserts the rendered node's `AnnotatedString` span styles through the semantics
tree, plus the state's review capture in `## UI State Verification`. Toolbar state or model marks
alone are supplemental.

| Claim | Test file and method | Asserted span styles |
|---|---|---|
| `<exact visible formatting claim>` | `app/src/test/java/<package>/<Feature>RenderedTextTest.kt#<method>` | `<SpanStyle(fontWeight = Bold) over "<text>">` |

## Shared JSON Scenarios

| Scenario File | API Mock | Expected Domain | Expected UI |
|---------------|----------|-----------------|-------------|
| `scenario.json` | ✅ | ✅ | ✅ |

Location: `sharedContracts/test-scenarios/` or a feature-owned JSON resource catalog in the test target.

---

## Coverage Targets

| Scope | Minimum |
|-------|---------|
| Overall project | ≥ 80% line coverage |
| New ViewModel / UseCase classes | ≥ 90% line coverage |
| UI screens (Compose / SwiftUI) | excluded |

---

## Verification Commands

Run from each affected app root; list only the platforms in scope.

```bash
# Android
./gradlew testDebugUnitTest          # unit + integration tests
./gradlew :app:koverXmlReportDebug   # machine-readable coverage report
bash harness/scripts/check-coverage.sh app/build/reports/kover/reportDebug.xml
ANDROID_SERIAL=<device> bash harness/scripts/run-android-instrumented-tests.sh --all  # instrumented UI tests (when UI changed)

# iOS
xcodebuild -project <AppTarget>.xcodeproj -scheme <AppTarget> -destination '<simulator>' -derivedDataPath Build test -enableCodeCoverage YES
bash harness/scripts/check-coverage.sh "$(find Build/Logs/Test -maxdepth 1 -type d -name '*.xcresult' -print -quit)"
```
