# Runtime Testing Evidence Rules — iOS

Follow common RUNTIME-EVIDENCE. `<App>` = `app_target` in `harness/app.json`.

## Runtime Selection and Execution
Use iPhone 16e simulator/XCUIApplication and stable identifiers; hosted structural tests only where
`ui-verification` permits. No fixed sleeps: use immediate exists check then bounded polling helper
`appears(within:)` for ordinary waits; `waitForExistence` for keyboard/animation/review captures. Fixture
launch args must not substitute a host/root for shipped entry. Loopback boundary validated by
`check-ui-test-http-boundary.sh`.

## Platform-Bound Evidence
Real XCUITest in `<App>UITests`, run with `xcodebuild test -only-testing:<App>UITests/<Class>`; common capability
matrix/evidence contract, `check-platform-evidence.sh`.

## Production Journey Boundary
`XCUIApplication().launch()`, real gestures, cross return via Back/dismiss/second gesture and query visible
result (`check-journey-test-contract.sh`). Registry requirements follow common rule.

## IME Window Boundary
Tap actual input; wait `app.keyboards`, compare control frames against keyboard top, dismiss and wait
disappearance, assert restoration. Retain tagged `.xcresult` or converted JUnit in
`evidence/test-results/ios/`; `XCTSkip` or `.disabled` cannot pass.

## UI Conformance Evidence
Follow iOS `ui-verification`: named `#Preview` in `ReviewPreviews/<Feature>ReviewPreviews.swift#<state-id>`,
Swiftshot exact viewport, copied to `evidence/ui/<state-id>.png`. Keyboard-open capture instead XCUITest of
shipped app with visible keyboard, `XCUIScreen.main.screenshot` as XCTAttachment exported from xcresult.
Structural identifiers and user approval with `ui-comparison.py`. Never resize; absent
Swiftshot/runtime/device blocks. Snapshot references, `swiftshot verify`/`record`/`accept` and external simctl
screenshot are not approval evidence.

## Rendered Rich-Text Evidence
Assert actual rendered AttributedString runs (`inlinePresentationIntent`, font traits, underline/strike
attributes) with review capture and `check-rendered-output-contract.sh`.
