# Test-plan fragment — Bug-fixing lane

Append to `test-plan.md` in the bug-fixing lane, above `## Acceptance Test Cases`. Headings are gate-checked; keep them verbatim.

> **Platform note**: test paths and commands below are Android examples. For iOS work use the iOS
> app's equivalents (`NotesTakingAppiOSTests/` / XCUITest `NotesTakingAppiOSUITests/`,
> `xcodebuild test … -only-testing:<Target>/<Class>[/<method>]`). The iOS platform gates for this
> section may not be ported yet — record a missing gate as **missing (not run)**, never PASS.

## Reproduction Test *(bug-fixing lane only; written in the bug-reproduction stage)*

- File: `app/src/test/java/<package>/<Class>Test.kt`
- Test name: `<method>`
- Production activity: `<Activity>` *(IME/keyboard bugs only)*
- Run result: FAILED — <assertion excerpt proving the bug>

## Exploratory QA Handoff *(only when the bug came from an exploratory QA finding)*

- Report: `.qa-artifacts/<run-id>/report.json`
- Finding: `<finding-id>`

