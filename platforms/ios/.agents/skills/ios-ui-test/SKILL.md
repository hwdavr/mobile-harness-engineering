---
name: ios-ui-test
description: Write XCUITest UI tests for SwiftUI screens and navigation flows.
---

# Skill — iOS UI Testing

## Purpose
Write UI tests using XCUITest for SwiftUI screens, user gestures, and navigation flows.

---

## Load
- rule `SUI`
- rule `TEST` is auto-loaded as a system rule — do not re-read

---

## Execute
- **Scope**: Gestures, navigation flows, critical multi-screen paths, visual verification on simulator.
- **Framework**: `XCUIApplication()`, launch with UI test arguments.
- **Identifiers**: Locate elements via `.accessibilityIdentifier` — **never by static text**.
- **Choose the layer first**: Check layout and stored-content variations in process where the `ui-verification` skill allows it. Keep one XCUITest for the real path.
- **Launches**: Each one costs about 5 s. Combine layout checks of the same open screen into one test with named steps (`XCTContext.runActivity`). Keep separate journeys separate.
- **Timing**: Follow rule `RUNTIME-EVIDENCE` § Runtime Selection and Execution — **never a fixed `sleep()`**.
- **Keyboard**: Wait until it has settled before a long press, paste or frame check.
- **Replacing a test**: First break each covered state on purpose; the new test must fail too. Move its tags.
- **Visual Verification**: When required, capture screen via `XCUIScreen.main.screenshot()` and save under `visual_evidence/`.

---

## Done When
- All interactive elements have `accessibilityIdentifier`
- No fixed `sleep()` calls — waits are on conditions
- One main business scenario per test
- Tests pass on simulator
