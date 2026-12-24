# Layer 3: Static Assets

Part of the [{{PRODUCT}} Design System](../README.md).

## Reference Components

Standard system UI is captured from real emulators and simulators so mockups never invent it. Assets
live under `UX/design-system/assets/reference_components/<device name>/`, and each feature's
`visual_evidence/visual-target.json` declares the `device`, `appearance`, and logical size that select
them. The device `manifest.json` is the source of truth for bounds, density, and variants.

### Software Keyboard Reference Components

| Platform | Device | Appearance | Logical bounds | Asset |
|---|---|---|---|---|
| Android | `Medium_Phone(AVD) - 13` | Light | `x: 0, y: 580.95, w: 411.43, h: 333.33` dp | [`keyboard_light.png`](reference_components/Medium_Phone%28AVD%29%20-%2013/keyboard_light.png) |
| Android | `Medium_Phone(AVD) - 13` | Dark | `x: 0, y: 580.95, w: 411.43, h: 333.33` dp | [`keyboard_dark.png`](reference_components/Medium_Phone%28AVD%29%20-%2013/keyboard_dark.png) |
| iOS | `iPhone 16` | Light | `x: 0, y: 544, w: 393, h: 308` pt | [`keyboard_light.png`](reference_components/iPhone%2016/keyboard_light.png) |
| iOS | `iPhone 16` | Dark | `x: 0, y: 544, w: 393, h: 308` pt | [`keyboard_dark.png`](reference_components/iPhone%2016/keyboard_dark.png) |

Keyboard invariants:

1. **Real capture**: assets are authentic crops from the booted target device with the real keyboard
   visible (Android `UiAutomation.takeScreenshot()`; iOS XCUITest / `simctl` capture).
2. **Device-aligned docking**: keyboard-visible mockups dock the matching asset at the manifest bounds;
   app content above it must not overlap the keyboard.
3. **No hallucinated keyboards**: mockups composite or reference the real asset, never synthetic keys.
4. **Dynamic-region handling**: keyboard-visible states in `visual-target.json` declare
   `{ "kind": "keyboard", "handling": "fixture" }` with a rationale naming the fixed locale and focused field.

Regenerate the Android assets with the Android app's `harness/scripts/generate-keyboard-reference-components.sh`.
