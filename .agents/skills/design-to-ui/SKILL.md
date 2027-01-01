---
name: design-to-ui
description: Design-source steps for a quick-change appearance change whose target is a .fig/.pen frame or Claude Design screen the user names (Android or iOS). Resolves the frame, extracts layout, implements, verifies.
---

# Design to UI

The design-source procedure for the [`quick-change`](../../workflows/quick-change.md) `appearance`
kind when the target is a frame the user names. `quick-change` owns the record
(`intent.md`), the go-ahead, the gates, and closing; this skill supplies the frame-specific steps it
calls and waives none of their gates. `$WS` below is the quick-change `$CHANGE_DIR`, an absolute path.
The record's `**Platforms**:` names the affected app or apps. Steps 3 and 4 run from each affected
app's root and use that app's skills. Invoke each skill with the Skill tool when available; otherwise
read its complete `SKILL.md`, follow it, and record the missing interface once under `## Result`.

| quick-change section | Steps here |
|---|---|
| Contract (before the record passes its gate) | 1 Resolve the design, 2 Minimal contract; the per-state differences go in the record's `## Differences` |
| Implementation | 3 Implement |
| Completion checklist: Runtime evidence | 4 Verify |

## 1. Resolve the design (read-only)

- Use `ui-design-tool` to read `UX/design-tool.json` and load only its adapter. Never edit the
  design source in this skill.
- Locate the frame with the adapter's inspect commands (`tree`, `node`). The node must be the
  top-level screen frame, not a nested group, key, or instance. Ask only when several frames match.
- Each frame for this screen is one state (default, sheet open, empty, ...). States without a frame
  are out of scope; say so.
- Report fonts or assets the app lacks. A substituted export is not authoritative.

## 2. Minimal contract

In `$WS` create:

- `design/mockup_<screen>_<state>.png`: the adapter's frame export at scale 1 (frame dp/pt size).
- `design/mockup_<screen>_<state>.layout.json`: the adapter's extraction script. OpenPencil, run
  from the common harness root:

  ```bash
  python3 harness/scripts/design_adapters/openpencil_layout.py --source <source.fig> \
    --node <frame-id> --out "$WS/design/mockup_<screen>_<state>.layout.json"
  ```

  Claude Design, from the same root and outside the agent sandbox (it also writes the PNG):

  ```bash
  python3 harness/scripts/design_adapters/claude_design_layout.py --source UX/claude-design/<Screen>.dc.html \
    --node <Screen> --out "$WS/design/mockup_<screen>_<state>.layout.json"
  ```

  A screen that is only on the canvas must be copied and approved first, through `ui-design-tool`.

  pen.dev has no extractor yet: report the state as blocked. Never hand-author the layout or derive
  it from the PNG. Re-extract after any source change (the gate compares `source_sha256`).
- `UI_contract.md`: only `## Screen States` from `harness/templates/UI_contract-template.md`, all
  columns filled, `Plan stage` = `UI-1`, `UI-2`, ...
- The existing capture and layout tests of each state: tag them `state:<State ID>`
  (`harness/scripts/lib/test_tags.py`). The record names no test. No `test-plan.md`.

Validate before implementation, from the repo root with the common gate
(`harness/scripts/check-ui-contract.py --platform <app>`), passing
`UX/design-system/components.md` as `--design-system` and the app checkout as `--project-root`:

```bash
python3 harness/scripts/check-ui-contract.py --platform <android|ios> "$WS/UI_contract.md" \
  --design-system UX/design-system/components.md --project-root <android|ios>
```

## 3. Implement

Follow the app's view, string, and resource guidance:

- Android: rules `SUI` and `L10N`; `check-compose-rules.sh`, `check-localization-rules.sh`, and
  `./gradlew assembleDebug` pass.
- iOS: rules `SUI` and `L10N`; `check-swiftui-rules.sh`, `check-localization-rules.sh`, and the
  `xcodebuild` build pass.

ViewModel, mapper, navigation, and analytics steps are out of scope; record UiState coverage as not
applicable (no state change).

- Take colors (`style`, `text.color`), corner radii, shadows, gaps, paddings, sizes, line heights, and icon
  identities from `layout.json`; map each color to a `UX/design-system/visual-rules.md` token or the app's
  theme constant, with no new color literal in a view. Use the
  matching semantic token; where none is within the contract tolerance (4dp/pt), it is a
  design-system exception the user approves in the record, not a raw value.
- Preserve test identifiers (`testTag` on Android, `accessibilityIdentifier` on iOS), accessibility
  semantics and labels, enabled state, callbacks, and analytics.
- Edit only existing UI files (Android `ui/` Composables and resources; iOS SwiftUI Views and
  resources such as the String Catalog and asset catalog), plus theme tokens only with
  `**Shared change**: Approved — …` in the record. Use the platform string mechanism (`stringResource()`
  on Android, `String(localized:)` on iOS) and the localization rules.

## 4. Verify

Invoke the common `ui-verification` with `FEATURE_DIR=$WS`; the minimal contract and the tagged
tests stand in for the planned artifacts. The platform mechanics come from the app's `ui-verification` skill
(Android: Roborazzi captures, `check-ui-contract.py`, `compose-ui-comparison.py`; iOS: XCUITest
simulator captures, `check-ui-contract.py`, `ui-comparison.py`). Run all of it: static checks, review
captures into `$WS/evidence/ui/`, structural checks, the comparison tool, pre-review findings with at
most 3 fix loops, user approval per state, `ui_verification.json`, and both validators. Reuse existing
capture and structural tests; add a narrowly scoped one only when none covers the state. Also run
`git diff --check`. A missing build, runtime, or capture leaves verification incomplete: name the
blocker and never report the gate as passed. Record the results under the record's `## Result`.
