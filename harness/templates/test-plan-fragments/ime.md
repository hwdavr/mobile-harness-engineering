# Test-plan fragment — IME production boundary

Append to `test-plan.md` when `UI_contract.md` declares any input under IME State Coverage, even when `NAV` is Not applicable. Heading is gate-checked; keep it verbatim.

> **Platform note**: test paths and commands below are Android examples. For iOS work use the iOS
> app's equivalents (`NotesTakingAppiOSTests/` / XCUITest `NotesTakingAppiOSUITests/`,
> `xcodebuild test … -only-testing:<Target>/<Class>[/<method>]`). The iOS platform gates for this
> section may not be ported yet — record a missing gate as **missing (not run)**, never PASS.

## IME Production Boundary

Mandatory for every input in `UI_contract.md`'s IME State Coverage, even when `NAV` is Not
applicable. Predeclare targets during planning; the source and result XML must exist by Testing.
Use `createAndroidComposeRule<ProductionActivity>()` with the shipped content and manifest.
Replacing Activity content via `setContent` makes the fixture supplemental. Follow the observed
entry route, focus the real input, wait for settled IME visibility/non-zero insets, and assert
window-coordinate control bounds against the keyboard edge. Dismiss and assert restoration.
Open and dismissal may share a method when that method proves the complete transition.

| Screen | Input tag | Production activity | Open test | Dismiss test | Command | Result XML |
|---|---|---|---|---|---|---|
| <screen> | <input testTag> | <shipped Activity> | app/src/androidTest/java/<package>/<ImeTest>.kt#<openMethod> | app/src/androidTest/java/<package>/<ImeTest>.kt#<dismissMethod> | ANDROID_SERIAL=<device> bash harness/scripts/run-android-instrumented-tests.sh --class <package>.<ImeTest>#<openMethod> --class <package>.<ImeTest>#<dismissMethod> | evidence/android-instrumented.xml |

The XML is the JUnit report emitted by the direct AndroidJUnitRunner wrapper. Copy it from the
run-specific `.qa-artifacts/android-instrumented/` directory into the declared evidence path,
alongside the raw `.log`. Validate source and results with the active Testing/UI verification
stage gate. Static keyboard previews, configuration-only tests, and Content fixtures are
supplemental evidence and cannot justify declaring the production bug fixed.

