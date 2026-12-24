---
name: ui-verification
description: Verify UI visual conformance to the approved design on each platform — design-frame captures, structural checks, registered components, user approval. No screenshot goldens.
---

# Skill — UI Verification (Conformance Review)

## Purpose

Prove each `UI_contract.md` state matches its approved design, fairly and without pixel goldens, on
every affected platform. A design-tool export and a native render never match pixel for pixel (text
rasterization, hinting, anti-aliasing, stroke rounding), so appearance is approved by people and
structure is checked by tests:

1. **Review capture** — the production UI rendered at the state's Viewport (the design frame's size and
   density, whichever tool `UX/design-tool.json` selects) with its deterministic fixture. A `screen-frame` design is a whole screen: render the
   production screen (with the app's real scaffold/tab bar), never a component padded to the viewport.
2. **Structural check** — required test identifiers present, ordered, visible, unclipped, with bounds
   within the contract tolerance (default 4pt/dp position/spacing, 5% size). Expected values come from
   the state's `*.layout.json`, not from measuring the PNG.
3. **Component reuse** — the state's registered design-system components are the ones called.
4. **Side-by-side review** — capture beside the approved design; the user approves or requests changes.

Never record, commit, or compare a screenshot golden.

## Platform mechanics

Steps 1–3 and rich-text checks use platform tooling. Follow the affected app's skill for build
readiness, capture rendering (including simulated status bar / insets / scrim chrome), structural
tests, the comparison-image tool, and its validators — run from that app's root:

| Platform | Skill |
|----------|-------|
| Android | `android/.agents/skills/ui-verification/SKILL.md` (Roborazzi captures, `check-ui-contract.py`, `compose-ui-comparison.py`) |
| iOS | `ios/.agents/skills/ui-verification/SKILL.md` (XCUITest simulator captures, `check-ui-contract.py`, `ui-comparison.py`) |

Store captures and comparison images where the platform skill specifies (its validators read those
paths). Never resize a capture or a design export to make them match — a size mismatch is a contract
error to fix. A feature that ships on both platforms runs this review once per platform.

## Load

- `UX/design-system/README.md` and its `visual-rules.md` (tokens), `components.md` (components, Component Registry)
  and `business-knowledge.md` (pattern choice and behavior).
- `$FEATURE_DIR/UI_contract.md`, the approved design images and their `*.layout.json`, the tests tagged
  `state:<State ID>` (`harness/scripts/lib/test_tags.py`; plans name no test),
  and `implementation-plan.md` → UI State Stages.
- rule `RUNTIME-EVIDENCE`; UI-framework, localization, navigation, and security
  rules only when Required, excepted, or diff-triggered.
- `harness/templates/ui-verification-template.json`.

## Pre-review and Review

**Pre-review (the agent, before the user).** Open every comparison image and write one entry per
state in the platform's comparison `findings.md` under a `### <state-id>` heading.
List each visible difference with its severity (table below), or `None`. Then fix the Critical and Major
differences that have an obvious fix in the planned UI files, recapture, regenerate the comparison, and
re-check. At most 3 fix loops; what remains is listed as `needs user decision`. Never change `intent.md`,
the `specs/` deltas, the state inventory, the approved designs, or the design system, and
never add a design-system exception; a difference that needs any of those, or has no clean fix, is
recorded as `needs user decision`, not guessed. Minor differences are noted and left alone. Rerun the
structural checks and affected on-device journeys after every fix. Record that any simulated status
bar / scrim chrome is review chrome, never app UI.

**User review.** Present, per state and platform, the comparison image, the findings entry, the
structural result, and the reused components. Name any visible difference you notice and classify it:

| Severity | Examples | Effect |
|---|---|---|
| Critical | Missing/wrong component, hidden CTA, clipping, overlap, broken navigation, content under the status bar | Changes required |
| Major | Wrong hierarchy, icon, token, or theme; spacing clearly off design | Changes required unless the user accepts it |
| Minor | Font rasterization, anti-aliasing, sub-point radius or shadow differences | Note only |

Record the user's decision per state, with the `comparison_image` path. Changes requested → fix,
re-capture, regenerate the comparison, re-review.

## Rich-text appearance claims

A claim that formatted text is visible needs a test asserting the rendered text's style runs through the
platform semantics/accessibility tree, plus the review capture (platform skill gives the API and check).

## Output

Copy `harness/templates/ui-verification-template.json` to `$FEATURE_DIR/ui_verification.json` and fill
one `state_results` entry per `UI_contract.md` state (capture and its `capture_sha256`, reused
components, decision, approver, date, notes, result). The hash ties the approval to that image: a new
capture needs a new decision. Keep the final capture and layout test results in
`$FEATURE_DIR/evidence/test-results/<platform>/`.
A change covering both apps keeps this one file, keyed by platform: `{"version": 1, "platforms": {"android": {<report>}, "ios": {<report>}}}`.
The user's decision per state in this file is the approval record; write no separate approval file. Validate
with the common validators from the repo root (`check-ui-verification-artifact.sh "$FEATURE_DIR"`,
`check-visual-evidence-contract.sh --platform <android|ios> "$FEATURE_DIR" --evaluate`), then the workflow's `ui-verification` stage gate.
Record command results in the summary.

## Done When

- Each affected app's build, lint, formatting, and UI-framework rules exit 0.
- Every state has a capture at its Viewport, a passing structural check, and its registered
  components called from the planned UI files — on every affected platform.
- The user approved every state; no Critical or unaccepted Major difference remains.
- `ui_verification.json` passes the platform validators with no placeholders.

After three review loops without approval, stop and present the unresolved differences.
