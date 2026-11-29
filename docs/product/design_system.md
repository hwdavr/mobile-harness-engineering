# Notes App Design System (Android & iOS)

**Status**: Active project-wide UI contract for both apps
**Derived from**: the NotesTakingApp (Android) and NotesTakingAppiOS design systems, including the accessibility token update approved by hwdavr on 2026-11-15
**Applies to**: Requirements, UX design, mockups, Compose and SwiftUI implementation, UI tests, visual verification, and review

---

## Purpose And Authority

This document is the shared visual source of truth for the Android app (`android/NoteEditorAndroid/`)
and the iOS app (`ios/NoteEditorIOS/`). One product, one visual language: both apps use the same
semantic tokens, typography roles, spacing scale, and component contracts, rendered with each
platform's native mechanisms.

Precedence for UI decisions:

1. Explicit user direction for the active task.
2. User-provided design or screenshot for the active task.
3. This project-wide design system.
4. Feature-local `design.md` decisions that extend, but do not silently contradict, this file.
5. Platform defaults (Material 3 on Android, Human Interface Guidelines on iOS).

If a feature needs a new token or intentionally changes an existing pattern, document the exception in
its `design.md`, obtain user approval, and update this file and each affected app's token source in the
same delivered change. Never silently invent colors, typography, shapes, or component behavior in a
generated mockup.

## Code Sources

| Concern | Android (`android/NoteEditorAndroid/`) | iOS (`ios/NoteEditorIOS/`) |
|---------|----------------------------------------|----------------------------|
| Semantic colors | `app/src/main/java/com/example/notesapp/ui/theme/AppColors.kt` | `NotesTakingAppiOS/DesignSystem/ThemeColors.swift` |
| Theme wiring | `app/src/main/java/com/example/notesapp/ui/theme/Theme.kt` | SwiftUI environment / theme provider |
| Typography | `app/src/main/java/com/example/notesapp/ui/theme/Type.kt` | `NotesTakingAppiOS/DesignSystem/Typography.swift` |
| Spacing and shapes | Compose modifiers and this document | `NotesTakingAppiOS/DesignSystem/Metrics.swift` |

The apps were reset to minimal entry points on 2026-11-29, so these token sources do not exist yet; the
first UI foundation slice on each platform creates them from the tables below. Once they exist, code is
the runtime source of truth and this document is the design and workflow contract. If they diverge, stop
UI work, reconcile them explicitly, and update both rather than choosing one silently.

## Product Visual Modes

- **Light theme is the primary visual identity** and the baseline for all design contracts and mockups.
- Clean light background (`background` `#F8F7FF`) for home, notes list, folders, and note editor; Settings uses `settingsBackground` (`#F8F8FA`).
- White surfaces (`surface` `#FFFFFF`) for cards, dialogs, floating panels, and bottom sheets.
- Purple (`primary` `#6A5AE0`) is the brand accent and main action color, supported by lavender (`secondary` `#9B8CFF`).
- High-contrast dark text (`textPrimary` `#191627`) with subtle borders (`border` `#E7E3F6`) and dividers (`divider` `#E7EBF0`).
- Dark theme (`#121212` background, `#1E1E1E` surface, `#9B8CFF` primary) follows the system setting on both platforms.

## Color Tokens

Every token has a Light and a Dark value and is consumed by name: Android through
`LocalAppColors.current.<token>`, iOS through the shared `ThemeColors` adaptive colors.

### Primary & Surface Tokens

| Token | Light Hex | Dark Hex | Intended role |
|-------|-----------|----------|---------------|
| `primary` | `#6A5AE0` | `#9B8CFF` | Primary actions, selected tabs, floating action buttons, branding. White `onPrimary` text on it is 5.06:1. |
| `secondary` | `#9B8CFF` | `#7C6CF2` | Supporting interactive elements, secondary chips and badges. |
| `background` | `#F8F7FF` | `#121212` | Main screen background. |
| `settingsBackground` | `#F8F8FA` | `#121212` | Settings screen background. |
| `surface` | `#FFFFFF` | `#1E1E1E` | Cards, dialogs, bottom sheets, elevated elements. |
| `textPrimary` | `#191627` | `#E1E1E1` | Titles, body text, prominent headers. |
| `textSecondary` | `#686380` | `#B0B0B0` | Subtitles, metadata, timestamps, supporting labels. At least 4.95:1 on every light surface. |
| `textTertiary` | `#666C73` | `#808080` | Placeholders, disabled labels, quiet hints. At least 4.61:1 on every light surface. |
| `onPrimary` | `#FFFFFF` | `#121212` | Content over `primary`. |
| `border` | `#E7E3F6` | `#333333` | Outlines, card borders, input strokes. |
| `divider` | `#E7EBF0` | `#2C2C2C` | Separators between list items and sections. |
| `error` | `#B23A3A` | `#CF6679` | Destructive actions, validation errors, error states. At least 5.13:1 on every light surface. |

### Accents & Highlights

| Token | Light Hex | Dark Hex | Intended role |
|-------|-----------|----------|---------------|
| `accentYellow` | `#FFD66B` | `#D4AF37` | Favorites, star ratings, warning indicators. |
| `accentPink` | `#FFBFD7` | `#D81B60` | Secondary soft accent highlights. |
| `accentMint` | `#C6F1E7` | `#00897B` | Success states, mint badges, tag chips. |
| `accentBlue` | `#CFE1FF` | `#1976D2` | Soft blue highlights and informational chips. |
| `highlight` | `#F0F4FF` | `#2A2A3A` | Active note item highlight and selected background. |
| `searchBackground` | `#EEEFF1` | `#2C2C2C` | Search field container background. |
| `searchIcon` | `#8E959B` | `#B0B0B0` | Search field icon tint. |

### Code Syntax Tokens

| Token | Light Hex | Dark Hex | Intended role |
|-------|-----------|----------|---------------|
| `codeKeyword` | `#7C6CF2` | `#C792EA` | Language keywords and literals. |
| `codeType` | `#00897B` | `#4DB6AC` | Built-in and declared type names. |
| `codeString` | `#16A34A` | `#A5D6A7` | String and template literals. |
| `codeComment` | `#6B7280` | `#9E9E9E` | Line and block comments. |
| `codeNumber` | `#E65100` | `#FFB74D` | Numeric literals. |
| `codeOperator` | `#7B7694` | `#B0B0B0` | Operators and punctuation. |

### Gradients & Special Tokens

| Token | Light Hex | Dark Hex | Intended role |
|-------|-----------|----------|---------------|
| `proBadgeStart` / `proBadgeEnd` | `#6A5AE0` → `#A6359F` | `#7C6CF2` → `#C569E0` | Pro feature badge gradient. White text is at least 5.06:1. |
| `heroBannerStart` / `heroBannerEnd` | `#6A5AE0` → `#9C3FBF` | `#5A4EB3` → `#8E4AA3` | Dashboard hero banner gradient. White text is at least 5.06:1. |
| `roleOwnerBg` / `roleOwnerText` | `#EFF3FF` / `#4C6FFF` | `#1A237E` / `#82B1FF` | Owner role badge in note sharing. |
| `roleEditorBg` / `roleEditorText` | `#F1EEFF` / `#6E4CFF` | `#311B92` / `#B388FF` | Editor role badge in note sharing. |
| `roleViewerBg` / `roleViewerText` | `#FFF7ED` / `#F59E0B` | `#F57F17` / `#FFE57F` | Viewer role badge in note sharing. |

`codeKeyword` and `secondary` are not approved as normal-weight text on light surfaces; any new text use
of them must meet the Color Rules.

### Color Rules

- Read colors only through the semantic tokens; never hardcode raw hex values in UI views (Android
  `Color(0x…)` in `@Composable` functions; iOS `Color(red:…)` / hex literals in SwiftUI views).
- Use `background` for screen backgrounds and `surface` for cards, sheets, and dialogs.
- Text contrast meets WCAG 2.1 AA: at least 4.5:1 for normal text and 3:1 for large text. Use
  `textPrimary` for high emphasis, `textSecondary` for medium, `textTertiary` for placeholders and hints.
  A new token or gradient that carries text must meet the same ratios on every surface it appears on.
- Disabled content uses 38% opacity on text and icons.
- Communicate state (selection, errors, roles) with color plus iconography, typography, or shape.

## Typography

Android uses the platform sans-serif through the Compose theme (sizes in `sp`); iOS uses San Francisco
with Dynamic Type (sizes in `pt`). The baseline numbers are shared for visual parity.

| Role | Baseline | Weight | Usage |
|---|---:|---|---|
| `screenTitle` | 24 | Bold | Editor top title and screen header title |
| `controlLabel` | 14 | Semibold | Editor controls and prominent labels |
| `supportingText` | 12–13 | Regular/Medium | Metadata, status, supporting text |
| `toolLabel` | 10 (11 line height) | Semibold; bold when selected | Compact editor tool labels |
| `body` / `headline` / `caption` | Platform roles | Regular / Semibold / Regular | Note content, section headings, compact metadata |

- Prefer platform text roles for new screens (Material typography roles; Dynamic Type `.body`, `.headline`, `.caption`).
- Support system font scaling without clipping: allow wrapping, scrolling, or component growth.
- Use a monospaced face only inside code blocks.

## Spacing, Shape, And Touch

Values are `dp` on Android and `pt` on iOS; the numbers are shared but the physical sizes differ, so
validate final geometry on the target emulator or simulator.

- Spacing scale: 4, 8, 12, 16, 24, 32.
- Screen horizontal inset: 16 on phones, 24 on tablets unless a surface defines otherwise.
- Minimum interactive target: 48 × 48, including icon-only actions.
- Editor tool tile: 78 × 60, 8 corner radius, 6 internal padding, 4 icon/label gap, 22 icon.
- Corner radii: cards and dialogs 12; bottom-sheet top corners 16; search fields 12 (the shared home/folders search header 8); editor tiles 8.
- Sheet rows: 56 minimum height.
- Keep flat tool rails and overlays flat; do not turn them into cards or sheets without approval.
- Respect safe areas, status bars, navigation/home indicators, cutouts, keyboards, and gesture insets.

## Component Contracts

### Component Registry

Shared Android Compose components that UI work must reuse instead of rebuilding.
`kotlin_ast_checker.py compose` and `check-ui-contract.py` read this table (keep the header exactly):
a Material primitive named in **Wraps Material** may only be called inside that row's composable file;
`None` registers the component for reuse without enforcing wrapping yet. A reused component that is not
listed here fails the UI contract.

| Component | Pen component | Composable | Required testTag | Wraps Material |
|-----------|---------------|------------|------------------|----------------|

No Android components are registered yet. Add a row in the same approved change that creates the component.

### iOS Component Registry

Shared SwiftUI components that iOS UI work must reuse instead of rebuilding. The iOS UI-contract checker
reads this table (keep the header exactly).

| Component | Pen component | SwiftUI view | Required accessibilityIdentifier | Wraps SwiftUI |
|-----------|---------------|--------------|----------------------------------|---------------|

No iOS components are registered yet. Add a row in the same approved change that creates the component.

### Components To Port

The previous apps shipped these shared components. Each is a candidate for its platform registry when a
feature rebuilds it; register it only once the component exists in the app:
`AddFab` (wraps the floating action button), `EditorTopBar`, `EditorNoteActionsSheet`, `NoteItemActionsSheet`,
`NoteCard`, `AppSearchBar`, `SearchHeader`, `SectionTitle`, `ErrorDialog`, `ConfirmDialog`, `AppModalSheet`,
`SettingsCard`, `SettingsRow`, `CollectionTile`.

### Top Action Bar / Header Bar

- Top header on `background` / `surface` with back action, title, search, and note action menu.
- Action icons and title use `textPrimary`; every action has a 48 × 48 target.

### Note Action Sheet

- Bottom sheet on `surface` with 16 top corner radius and a drag indicator.
- Options (Move to folder, Add to favorites, Export note, Delete note) use 56-high rows and `textPrimary` labels.
- Destructive options use the `error` tint for icon and text.

### Search & Filter Controls

- Search container uses `searchBackground`; icon uses `searchIcon`; placeholder uses `textSecondary`.
- Corner radius 12 (the shared home/folders search header uses 8).

### Overlays And Sheets

- Platform bottom sheets for action pickers and folder selectors, on `surface`.
- 16 top radius for bottom sheets; 12 for cards and dialogs.
- Confirm dialogs: two actions; the confirm action uses `error` when destructive.

## Reference Components

Standard system UI is captured from real emulators and simulators so mockups never invent it. Assets
live under `docs/product/reference_components/<device name>/`, and each feature's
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

## Accessibility And Testability

- Every interactive element has a localized accessibility label and a stable test identifier
  (Android `testTag`; iOS `accessibilityIdentifier`).
- Selected, disabled, loading, error, read-only, and value states are exposed semantically and visually.
- Body text contrast at least 4.5:1; large text and icons at least 3:1.
- Support screen readers (TalkBack / VoiceOver), keyboard focus, RTL, font scaling, narrow phones,
  landscape, and tablets.
- Never rely on gesture-only behavior when an accessible button or action is practical.
- UI tests locate elements by test identifier, never by coordinates or visible text alone.

## Workflow Requirements

For every UI-affecting task:

1. Read this file before requirements/design work.
2. Inspect the relevant existing screens, components, and tokens on each affected platform.
3. Cite this file in the feature `design.md` and identify any approved exception.
4. Include the exact applicable tokens and component rules in every generated mockup prompt.
5. Before implementation, map the approved mockups back to semantic tokens and registered components.
6. During verification, run the `ui-verification` conformance review on each affected platform.
7. If code changes a reusable token or component contract, update this file in the same change.

## Mockup Prompt Baseline

Every AI-generated UI mockup prompt must include:

> Follow `docs/product/design_system.md` as the visual source of truth. Reuse its exact semantic colors, typography, spacing, shapes, opacity, and component patterns. Do not invent a new accent palette, glassmorphism, gradients, or component family. Any feature-specific exception must be stated explicitly in the approved `design.md`.

## Design-System Verification Checklist

- [ ] Feature `design.md` links to `docs/product/design_system.md`.
- [ ] Mockups use exact design-system tokens with no unexplained colors.
- [ ] Each app uses the semantic tokens and its registered components instead of raw values or rebuilt equivalents.
- [ ] Light and Dark values exist for every reusable color token.
- [ ] Toolbars, overlays, sheets, typography, and spacing match the component contracts.
- [ ] Accessibility labels and test identifiers are specified and implemented on every affected platform.
- [ ] Keyboard-visible mockups use the real reference keyboard for the visual target device.
- [ ] Visual verification reports any approved exceptions and any unintended deviations.
