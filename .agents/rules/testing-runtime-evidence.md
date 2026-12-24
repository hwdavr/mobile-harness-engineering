# Runtime Testing Evidence Rules

Platform-neutral contract for runtime evidence. The concrete test APIs, runners, capture tooling,
and commands are in the app files of split rule `RUNTIME-EVIDENCE` (Android: Compose test
rules, instrumented runner, Roborazzi review captures; iOS: XCUITest, simulator runs, xcresult
attachments, Swiftshot review captures).

## When to Load

Load this rule when the approved scope or submitted diff touches UI rendering, user gestures,
navigation/back stack, saved/restored state, destination recreation, post-return persistence, OS
SDK behavior, hardware/device services, models, locales, permissions, or visual evidence.

## Runtime Selection and Execution

First classify the request using `testing-strategy.md`. For an ephemeral exploratory run,
drive the installed app through `agent-device`; collect actual UI actions, state, request
receipts, and cleanup under `.qa-artifacts/<run-id>/`. Do not translate a WireMock/device
journey into a permanent on-device test merely because it crosses the app's networking.
The on-device source/report requirements below govern maintained feature/bug regression
acceptance; they do not require authoring test code for standalone exploratory QA.

- Prefer an emulator/simulator; use a connected physical device only when none is present.
- Use the production entry point (Activity / App scene and navigation graph) whenever navigation,
  lifecycle, saved state, or post-return behavior is part of the claim; isolated component hosts
  only prove rendering/callbacks.
- Use stable test identifiers and real UI gestures.
- Never sleep for a fixed time; wait on an observable condition.
- Never call a real production backend; use deterministic local fixtures.
- When an on-device loopback server supplies the endpoint, start it before app launch, pass a
  validated local URL through composition/DI/launch arguments, record redacted method/path/status
  receipts, and stop it during teardown. Listener failure, missing URL, zero requests, or a
  live-network fallback is blocked evidence.

## Platform-Bound Evidence

A platform-bound feature requires a real on-device boundary test, per affected platform, in addition
to deterministic off-device/fake tests. The test must exercise the shipped adapter against the
declared OS API or resource and assert an observable platform result.

Fake adapters, fake callbacks, off-device-only intent assertions, and seam instantiation are
supplemental. If a required runtime, device, model, locale, permission, hardware feature, SDK, or
service is unavailable, the command must fail or record `Blocked`/`Revise`; it cannot pass by skip
or warning.

A feature is platform-bound when it depends on an OS-owned boundary (input method, selection,
system service, permission, hardware, storage, accessibility or motion setting); a version
difference is not required. Run the test on the target runtime; add the minimum runtime only for a
version-dependent code path or OS behavior difference, named in the row's `Version-specific reason`
(enforced by `check-platform-evidence.sh`).

## IME Window Boundary

Editable inputs require full-window closed/open designs and an explicit layout policy in the
UI contract's `IME State Coverage` inventory. Keep the focused input and required actions visible;
record the dismissed state, which may reuse the closed design when identical.

IME geometry is a production-entry claim even when navigation is unchanged. Primary evidence launches
the shipped app entry with its shipped configuration, follows the observed route, taps the real input,
waits for the settled software keyboard, and asserts input/panel/result/action bounds in window
coordinates against the real keyboard top; then dismisses it and asserts restoration. Tag those tests
`keyboard-open:` / `keyboard-dismiss:` and keep the runner report in the workspace's
`evidence/test-results/<platform>/` (`harness/templates/test-plan-fragments/ime.md`). A configuration
assertion alone is supplemental.

Static keyboard images and off-device review captures prove deterministic appearance only. Clearing
focus before capture, a prefilled query, or a generic host fixture cannot establish the shipped IME
boundary or justify skipping a production replay.

## Production Journey Boundary

For navigation, saved-state, back-stack, destination recreation, or post-return persistence:

- Mount the production app entry or navigation graph.
- Perform real UI gestures through stable test identifiers.
- Cross the declared return boundary.
- Assert the visible result after returning.

Direct ViewModel calls, internal state mutation, manually invoked callbacks, and content-only tests
are supplemental. Register shipped required journeys in `docs/product/journey-registry.yaml`.
During a bug-fix or API-update Testing stage, run each affected registered journey with the platform
`harness/scripts/check-journey-registry.sh --platform <android|ios> --run-one <journey-id>` from the repo root. Run `--run-all`
when the active harness or review workflow requires the full journey regression gate.

## UI Conformance Evidence

UI appearance is approved by a conformance review, never by a screenshot golden. A design-tool export
and a native render differ in text rasterization, hinting, anti-aliasing, and stroke rounding, so a
pixel comparison between them is not a fair or passable gate. For every `UI_contract.md` state:

- **Review capture**: a deterministic capture of the production UI at the state's Viewport (the design
  frame's size and density) with its fixture, theme, locale, and font scale. Never resize a capture
  or an export to make them match.
- **Structural check**: a test asserts that required test identifiers are present, ordered, visible,
  unclipped, and within the contract tolerance (default 4pt/dp position/spacing, 5% size).
- **Registered components**: the state's reused design-system components are called from the planned
  UI files, and no wrapped primitive is called outside its wrapper.
- **Approval**: the user reviews the capture beside the approved design; the decision is recorded per
  state in `ui_verification.json`.

Screenshot record/verify tasks are not acceptance evidence, and an implementation-recorded screenshot
is never promoted to a golden. On-device tests prove interaction, navigation, and platform behavior;
device screenshots may support a review but are not the review capture of record.

## Rendered Rich-Text Evidence

Claims that bold, italic, underline, strikethrough, code, monospace, or another inline style is
visibly rendered require a test that asserts the rendered text's style runs through the platform's
accessibility/semantics tree, plus the state's review capture. Model marks, toolbar state, text
content, and a non-empty PNG alone are supplemental. Run the platform
`harness/scripts/check-rendered-output-contract.sh` for the named method where it exists.
