# Debug UI Automation

**Capability ID**: `debug-ui-automation`
**Scope**: Stable Compose test-tag selectors for authorized local UI automation in debug builds.

## User goal

Use stable accessibility identifiers to automate the shipped Android UI during authorized
local development and QA.

## Requirements

### Requirement: FR-001 Expose debug selectors
The app SHALL expose debug selectors as described in the scenario. Formerly DEV-AUTO-001.

#### Scenario: AC-001 Expose debug selectors
- **WHEN** a tagged control appears in the Activity Compose hierarchy in a debug build
- **THEN** its tag is available as an Android resource identifier to UI automation.

### Requirement: FR-002 Keep release selectors private
The app SHALL keep release selectors private as described in the scenario. Formerly DEV-AUTO-001.

#### Scenario: AC-002 Keep release selectors private
- **WHEN** the app runs as a release build
- **THEN** the Activity root does not export test tags as resource identifiers.

### Requirement: FR-003 Address modal windows
The app SHALL address modal windows as described in the scenario. Formerly DEV-AUTO-001.

#### Scenario: AC-003 Address modal windows
- **WHEN** automation interacts with a separate Compose modal window
- **THEN** it uses accessible labels because the Activity-root selector bridge is not inherited.

## Verification evidence

Verification qualification: the Activity instrumentation and recorded table replay were reported passing on Android 13. Release has no instrumentation task and the combined exploratory QA report was inconclusive.

Verification evidence recorded in the previous capability document:


- `ComposeTestTagResourceIdTest` passes against the shipped Activity on debug.
- `create-4x4-table.ad` replays the table workflow and the accessibility snapshot shows 16 cells.
- Release `BuildConfig.DEBUG` is `false` and `assembleRelease` succeeds; this project has no
  release Android instrumentation task.
- The combined Exploratory QA report is INCONCLUSIVE because the app has no approved
  HarnessLens state/analytics contracts or hooks for this run.
