# Harness Retrospective — iOS Swiftshot Review Capture (2026-11-30)

## Incident

- **Trigger:** Android review captures render the production Composable at the design frame size on
  the JVM (Roborazzi). The iOS review capture had to launch the whole app through XCUITest on a
  simulator whose size matched the frame, which ties each Viewport to an installed simulator model
  and needs a booted simulator for every capture.
- **Observed evidence:** a trial in `.scratch/2026-11-30-swiftshot-trial/` (gitignored):
  - `swiftshot run` rendered the existing `ContentView` `#Preview` (Home tab) on iPhone 17 Pro Max
    with no simulator booted, in 9.7 s. Compared with a booted-simulator screenshot of the same build
    at 1320x2868 px, every pixel matched except the Dynamic Island cutout, which only `simctl` draws
    (1.04% of pixels, all in the top 51 pt).
  - At iPhone 16e size (390x844 pt), the Swiftshot render and the OpenPencil export of
    "Tab 1 - Home Notes - options closed" (`UX/NotesApp.fig`, node 0:4101, scale 3, cropped to its
    opaque 1170x2532 bounds) lined up with no resizing. The side-by-side
    (`design-vs-swiftshot.png`) showed real conformance gaps in the sample Home screen, not renderer
    artifacts.
  - On a copy of the app: `--previews "<name>"` renders only that preview, to
    `<lang>/<device>-<name>.png`. An unknown `--devices` value exits 1. Preview names do not appear in
    a Release build. `swiftshot list` creates and boots its own simulator.
- **Affected stage:** UI verification (`ui-verification`), and the planning and review stages that
  validate `## UI State Verification` targets through `check-ui-contract.py --platform ios`.

## Classification and root cause

`WORKFLOW_GAP`: the iOS harness had no way to render the production UI at an arbitrary design frame
size without a matching, booted simulator, while Android did. The skill also named "the Pen frame",
although the design tool is chosen by `UX/design-tool.json` (currently OpenPencil).

## Invariant

Every iOS UI state's review capture is either a named `#Preview` of the production screen rendered by
`swiftshot run --devices <device> --previews "<state-id>"`, or, for a keyboard-open state only, an
XCUITest that waits for the keyboard and keeps a full-screen screenshot. Swiftshot's
`verify`/`record`/`accept` baseline commands are never the capture.

## Harness change

- **Instruction files (approved by the user, 2026-11-30, "Approve all"):**
  - `ios/.agents/skills/ui-verification/SKILL.md`: Swiftshot capture procedure (named previews in
    `NotesTakingAppiOS/ReviewPreviews/<Feature>ReviewPreviews.swift`, wrapped in `#if DEBUG`), the
    keyboard-open XCUITest exception, tool readiness (`swiftshot --version`, `swiftshot devices`;
    Blocked when missing), design-tool-neutral wording, and output fields.
  - `ios/.agents/rules/testing-runtime-evidence.md` § UI Conformance Evidence: review capture
    definition; Swiftshot baseline commands are not evidence.
  - `ios/.agents/gates/ci-checks.md` §10 and `ios/.agents/skills/ios-code-review/SKILL.md`: capture
    wording.
  - `ios/AGENTS.md`: Swiftshot in the stack and the capture command.
  - `.agents/skills/ui-verification/SKILL.md` and `.agents/rules/testing-runtime-evidence.md`
    (common): "Pen frame" becomes "design frame"; Swiftshot named as the iOS capture tooling.
- **Validator:** `ios/harness/platform_adapter.py` `UI_CONTRACT`:
  - `PREVIEW_TARGET` (`NotesTakingAppiOS/…/ReviewPreviews/<Feature>ReviewPreviews.swift#<preview>`)
    is accepted beside the XCUITest `REVIEW_TARGET`.
  - `review_target_error` rejects any command that runs `swiftshot verify`, `record`, or `accept`.
  - `target_command_error` requires `swiftshot run` with `--devices` and a `--previews` list that
    names the preview.
  - `screen_frame_capture_error`: a preview must call a production `*Screen`, `*ScreenContent`, or
    `ContentView` declared outside `ReviewPreviews/`, and must not use `.fixedLayout`,
    `.sizeThatFitsLayout`, or `.previewLayout`. An XCUITest capture must wait for `app.keyboards`.
  - The common `check-ui-contract.py` is unchanged; it already delegates these checks to the adapter.
- **Regression fixtures** (`harness/scripts/tests/platform/ios/`):
  - `ui-screen-frame-capture-contract-test.sh`: a valid preview passes. A component-only preview, a
    `.fixedLayout` trait, a `.sizeThatFitsLayout` trait, and an XCUITest capture without a keyboard
    wait are each rejected.
  - `ui-contract-contract-test.sh`: fixtures moved to preview targets. A wrong preview path, a missing
    `--previews`, a missing `--devices`, a different preview name, `swiftshot record`, and an added
    `swiftshot verify` are each rejected. An XCUITest target still needs `-only-testing`.
  - `stage-artifacts-lanes-contract-test.sh`, `ui-verification-artifact-contract-test.sh`, and
    `ime-state-boundary-contract-test.py`: fixtures moved to preview targets. The IME keyboard-open
    state keeps its XCUITest capture.

## Verification

- `bash harness/scripts/tests/run-platform-gate-tests.sh ios` → `19 passed, 0 failed`.
- Platform-neutral tests, run with `HARNESS_PLATFORM` set to `ios` and to `android`: all PASS.
  - `instruction-budget`, `description-routing`, `visual-evidence`, `instruction-change-approval`,
    `rule-registry`, and `context-index` (`*-contract-test.sh`).
  - `ui-cross-platform` and `single-lane-cross-platform` (`*-contract-test.py`).
  - `agent-routing-contract-test.sh`: PASS outside the sandbox. Its temp directory is refused inside
    the sandbox, which has nothing to do with this change.
- `ios/harness/scripts/tests/visual-comparison-contract-test.sh` and `visual-runtime-contract-test.sh`:
  PASS. `ui-comparison-contract-test.py` was not run because Pillow is not installed; that script did
  not change.
- `git diff --check` is clean in both repos.
- Against the real app sources (on a scratch copy, with
  `ReviewPreviews/HomeReviewPreviews.swift#home-default` calling `ContentView()`), the adapter accepts
  the target, the `swiftshot run` command, and the whole-screen rule, and rejects `swiftshot record`.
- No app source changed in `ios/`, so the build, unit, and coverage gates were not affected.

## Routed items (outside harness scope)

- Making the sample Home screen conform to its design (avatar button, folder tiles, card text size,
  tab bar position) is application work for the Home tab feature.
- No feature has a `ReviewPreviews/` file in the app target yet. The first UI feature that uses this
  flow adds one, and adds it to `project.pbxproj` because the project does not use synchronized folders.

## Remaining risk

- Swiftshot is new: v1.0.0 (18 Nov 2026), one maintainer, licensed AGPL-3.0 (covering the tool only,
  not the app). It runs the app against simulator runtime frameworks through undocumented internals,
  so an Xcode update can break it. A failure is reported as Blocked, never PASS.
- Fidelity against a booted simulator was proven on iPhone 17 Pro Max only. Run `swiftshot calibrate`
  once for any other device a Viewport needs, such as iPhone 16e, whose safe areas were not measured on
  a real device.
- The XCUITest keyboard-wait rule is enforced only for `screen-frame` states, which is where the
  common checker calls the adapter. Keyboard-open designs use the full window, so they are screen
  frames.
- Swiftshot's handling of sheets, NavigationStack, and List has not been checked against a simulator
  for this app yet.
