# Test-plan fragment — Bug-fixing lane

Append to `test-plan.md` in the bug-fixing lane, above `## Acceptance Test Cases`. Headings are gate-checked; keep them verbatim.

> **Platform note**: test paths and commands below are Android examples. For iOS work use the iOS
> app's equivalents (`NotesTakingAppiOSTests/` / XCUITest `NotesTakingAppiOSUITests/`,
> `xcodebuild test … -only-testing:<Target>/<Class>[/<method>]`); the iOS gates validate the same
> section with Swift paths.

## Reproduction Test *(bug-fixing lane only; written in the bug-reproduction stage)*

- Single-platform fix: record one field set without a suffix: `File`, `Class`, `Test name`, `Layer`, and `Run result`.
- Multi-platform fix: record a separate field set for every affected platform, suffixing each field name with `(android)` or `(ios)`. The gate selects the active platform's set.
- File: `app/src/test/java/<package>/<Class>Test.kt` *(single-platform example)*
- Class: `<test class>`
- Test name: `<method>`
- Layer: `<unit / integration / structural UI / on-device UI>`
- Production activity: `<Activity>` *(IME/keyboard bugs only)*
- Run result: FAILED — <assertion excerpt proving the bug>
- File (android): `app/src/test/java/<package>/<Class>Test.kt` *(multi-platform example)*
- Class (android): `<test class>`
- Test name (android): `<method>`
- Layer (android): `<unit / integration / structural UI / on-device UI>`
- Run result (android): FAILED — <assertion excerpt proving the bug>
- Repeat the same fields with `(ios)` for the iOS reproduction.

## Exploratory QA Handoff *(only when the bug came from an exploratory QA finding)*

- Report: `.qa-artifacts/<run-id>/report.json`
- Finding: `<finding-id>`

