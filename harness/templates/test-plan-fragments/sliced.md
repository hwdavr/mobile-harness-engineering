# Test-plan fragment — Sliced lane

Sliced lane only. Use this `## Acceptance Test Cases` section in place of the core template's single-lane one (one subsection per user story), and add the two sliced-only sections after it. Headings are gate-checked; keep them verbatim.

> **Platform note**: test paths and commands below are Android examples. For iOS work use the iOS
> app's equivalents (`NotesTakingAppiOSTests/` / XCUITest `NotesTakingAppiOSUITests/`,
> `xcodebuild test … -only-testing:<Target>/<Class>[/<method>]`); the iOS gates validate the same
> section with Swift paths.

## Acceptance Test Cases

Every ADDED or MODIFIED `AC-###` scenario in the approved `specs/` deltas has exactly one primary automated test case. A
secondary test is allowed only for a distinct layer. A fallback, error, boundary, or compatibility
outcome needs its own `AC-###` and its own test. Visual appearance is approved through
`## UI State Verification`, not here.

**Sliced lane** — one subsection per user story, in priority order:

### US-1 — <Brief title>

| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |
|---|---|---|---|---|---|---|---|
| TC-US-1-01 | AC-### | JVM integration / Instrumented UI | `app/src/.../<Class>Test.kt#<method>` | `N/A — no API` | Given <fixture>, when <event> | Assert <…> | `./gradlew <task> --tests "<…>"` |

For a shared Android and iOS plan, use `## Acceptance Test Cases — android` and
`## Acceptance Test Cases — ios` in place of the unqualified section. Include the same story sections,
test IDs, and covered criteria in both. Use each platform's test file, method, and runner command.

## Spec Coverage Matrix *(sliced lane only)*

Map every ADDED or MODIFIED `FR-###` and `AC-###` in the approved `specs/` deltas (Capability file = `<capability>.md`) and every `SC-###` in `intent.md` (Capability file = `intent.md`) to its user story and
primary acceptance test, or give the approved out-of-scope reason. (The single lane needs no
matrix: its acceptance table already maps every `AC-###` to a test.)

| Source requirement | Capability file | Requirement summary | User story | Primary acceptance test | Handling |
|---|---|---|---|---|---|
| FR-### | `<capability>.md` | <concise text> | US-1 | TC-US-1-01 | In scope |
| AC-### | `<capability>.md` | <concise text> | US-1 | TC-US-1-01 | In scope |
| SC-### | `<capability>.md` | <concise text> | US-1 | TC-US-1-02 | In scope |

## Production Journey Planning Contract *(sliced lane only)*

Classify every user story. **Yes** when any acceptance criterion crosses a destination,
navigation graph, back stack, saved state, destination recreation, or post-return persistence
boundary; `NAV: Required` needs at least one **Yes**. Mirror each row in
`feature_list.json` `production_journey`. The single lane skips this table and declares its NAV
journey in `## Production Journey Boundary` ([`nav-journey.md`](nav-journey.md)).

| User story | Journey required | Journey reason | Journey acceptance test ID | Production entry point | Planned test file and method | User actions | Return boundary | Post-return assertion |
|---|---|---|---|---|---|---|---|---|
| US-1 | Yes / No | <reason> | `TC-US-1-01` or `N/A` | `AppNavigationHost` or `N/A` | `app/src/androidTest/.../<Class>Test.kt#<method>` or `N/A` | <real gestures> | <boundary> or `N/A` | <visible result> or `N/A` |

For a shared plan, likewise use `## Production Journey Planning Contract — android` and
`## Production Journey Planning Contract — ios`. The entry point and test target may differ by
platform. In `feature_list.json`, declare them as `production_journey.platform_targets.android`
and `production_journey.platform_targets.ios` with `production_entry_point`, `test_file`, and
`test_method` fields. Keep the journey reason, acceptance ID, actions and outcome shared.

