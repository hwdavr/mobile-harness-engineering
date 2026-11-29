# Test-plan fragment — Navigation journey

Append to `test-plan.md` when the `NAV` Rule Applicability row is `Required` (single lane; the sliced lane declares journeys in its Production Journey Planning Contract). Heading is gate-checked; keep it verbatim.

> **Platform note**: test paths and commands below are Android examples. For iOS work use the iOS
> app's equivalents (`NotesTakingAppiOSTests/` / XCUITest `NotesTakingAppiOSUITests/`,
> `xcodebuild test … -only-testing:<Target>/<Class>[/<method>]`). The iOS platform gates for this
> section may not be ported yet — record a missing gate as **missing (not run)**, never PASS.

## Production Journey Boundary

> **MANDATORY when `NAV` is `Required` for navigation, saved-state, back-stack,
> destination-recreation, or post-return persistence behavior.** Name the real
> instrumented journey that enters through the shipped Activity or navigation graph,
> uses UI gestures, crosses the return boundary, and asserts the visible result.

- Test file: `<path under app/src/androidTest/>`
- Test method: `<named @Test method>`
- Production entry point: `<Activity, AppNavigationHost, or production graph function>`
- User actions: `<real UI gestures and stable test tags>`
- Return boundary: `<back/pop/destination selection and resulting return>`
- Post-return assertion: `<visible result asserted after returning>`

The stage gate invokes `bash harness/scripts/check-journey-test-contract.sh` for the
declared file and method. Direct ViewModel, internal UiState, manually invoked
callback, and Content-only tests remain supplemental and do not satisfy this section.

