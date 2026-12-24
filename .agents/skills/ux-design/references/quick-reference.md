# Quick Reference — Mobile UX Rules (Android & iOS)

A categorized set of platform-neutral mobile UI/UX rules for quick scanning during feature design and
review. Each rule names the native mechanism per platform as *(Android: …; iOS: …)*. Follow each
platform's conventions where they differ (Material 3 on Android, Human Interface Guidelines on iOS)
unless `UX/design-system/visual-rules.md` defines a shared token.

---

## 1. Accessibility (CRITICAL)

- `color-contrast`: Minimum 4.5:1 ratio for body text, 3:1 for large text/icons against background (WCAG AA).
- `accessibility-label`: Every non-decorative icon and image has a localized accessibility label; decorative ones are hidden from assistive tech *(Android: `contentDescription`; iOS: `accessibilityLabel` / `accessibilityHidden`)*.
- `touch-target-size`: Minimum interactive size *(Android: 48×48dp, `minimumInteractiveComponentSize()`; iOS: 44×44pt)*.
- `dynamic-type`: Support system font scaling without clipping; truncate or scroll *(Android: font scale; iOS: Dynamic Type)*.
- `keyboard-focus`: Provide visible focus indication for hardware keyboard navigation.
- `screen-reader-traversal`: Group composite components for a clean reading order *(Android: TalkBack, `semantics(mergeDescendants = true)`; iOS: VoiceOver, `accessibilityElement(children: .combine)`)*.
- `color-not-only`: Never convey state or error solely by color — combine with icons, text labels, or shapes.

---

## 2. Touch & Interaction (CRITICAL)

- `press-feedback`: Provide immediate visual press feedback within 100ms *(Android: ripple; iOS: highlight/opacity)*.
- `gesture-conflicts`: Avoid horizontal swipes that conflict with the system back gesture *(Android: back-swipe; iOS: edge-swipe back)* or tab pagers.
- `loading-states`: Disable controls during async operations; show a progress indicator or skeleton.
- `destructive-actions`: Irreversible actions (delete, discard changes) need a confirmation dialog or sheet.
- `safe-area-awareness`: Respect status bar, notch/Dynamic Island, and the gesture/home indicator *(Android: `WindowInsets`; iOS: safe-area insets)*.

---

## 3. Performance (HIGH)

- `lazy-list-virtualization`: Use lazy/recycling lists for dynamic content with stable item identity *(Android: `LazyColumn` + `key`; iOS: `List` / `LazyVStack` + `id`)*.
- `cache-derived-state`: Cache expensive derived values instead of recomputing per render.
- `image-memory`: Scale, crop, or downsample images off the main thread; release unused image memory.
- `avoid-rerender`: Keep UI models immutable and leaf views stateless so the framework skips unchanged views.

---

## 4. Style Selection (HIGH)

- `design-tokens`: Use design-system color and typography tokens — no raw hex codes or inline font sizes in UI views.
- `sleek-dark-mode`: Dark theme for editor/focused context — high-contrast surfaces, neutral dark background (`#121212` / `#1E1E1E`), bright accent pop (primary color).

---

## 8. Forms & Controls (MEDIUM)

- `field-labels`: Always show visible field labels — never rely solely on placeholders.
- `inline-errors`: Display validation error text below the input field in the error color with a warning icon.
- `active-slider`: Numerical/range sliders display live values beside the thumb during drag.

---

## 9. Navigation Patterns (HIGH)

- `predictable-back`: Back navigation (button and system gesture) predictably pops the stack or closes the active sheet/dialog.
- `bottom-bar-limit`: Limit the main tab/bottom bar to 3–5 items with visible icons and labels.
- `deep-linking`: Routes accept primitive/serializable parameters for state restoration.

---

## 10. Visual Verification (LOW)

- `state-completeness`: Design and verify all 4 core visual states for every screen: Loading, Content, Empty, and Error.
- `mockup-alignment`: The implementation on each platform visually matches the design mockup in hierarchy, copy, and layout.
