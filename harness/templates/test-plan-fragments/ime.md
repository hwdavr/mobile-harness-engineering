# Test-plan fragment — IME production boundary

Applies when `UI_contract.md` declares any input under IME State Coverage, even when `NAV` is Not
applicable. Nothing is declared in a plan or summary: the gate takes the inputs from the contract.

## IME Production Boundary

For every input, tag the instrumented (Android `androidTest`) or XCUITest (iOS) tests in a comment
directly above them: `keyboard-open:<input tag>` and `keyboard-dismiss:<input tag>`
(`keyboard-open:<Screen>/<input tag>` when two screens share an input; spaces become `-`). One test may
carry both when it proves the complete transition.

Launch the shipped app (Android `createAndroidComposeRule<MainActivity>()` with the shipped content
and manifest). Replacing Activity content via `setContent` makes the fixture supplemental. Follow the
observed entry route, focus the real input, wait for settled IME visibility/non-zero insets, and
assert window-coordinate control bounds against the keyboard edge. Dismiss and assert restoration.

## Evidence

Copy the final run's results into `evidence/test-results/<platform>/`.

On Android the XML is the JUnit report of the direct AndroidJUnitRunner wrapper, in the run-specific
`.qa-artifacts/android-instrumented/` directory; keep its raw `.log` with it. On iOS use
`-resultBundlePath`. Validate source and results with the active Testing/UI verification
stage gate. Static keyboard previews, configuration-only tests, and Content fixtures are
supplemental evidence and cannot justify declaring the production bug fixed.

