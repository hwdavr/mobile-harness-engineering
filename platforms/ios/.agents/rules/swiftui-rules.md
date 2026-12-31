# SwiftUI Rules

iOS mechanics for rule `SUI`. Resolve and read its common UI invariants first. Use the `ios-ui-layer`
skill for implementation.

- Stateful Screen owns `@Observable` ViewModel with `@State` or injected environment; stateless Content takes
  state and action closures. No legacy `ObservableObject`/`@StateObject`/`@ObservedObject` pattern. One
  independent screen per file; extract shared components to `Components/`.
- Use `accessibilityIdentifier` with stable descriptive names; dynamic IDs require registration in
  `docs/harness/documented-dynamic-accessibility-identifiers.json` (source file, template, source type and
  line pattern).
- Use `LocalizedStringKey`/`String(localized:)` per L10N. Raw color values belong only in Asset Catalog or
  theme extensions; access via semantic tokens; no inline hex/RGB/named raw colors. Use List/LazyVStack,
  stable ForEach id.
- Respect actual safe area and keyboard avoidance. For iOS, dismiss bottom toolbar while keyboard visible
  and restore when hidden; never overlap focused controls. Editable sheets stay open and usable above
  keyboard; distinct full-window design and real-IME evidence per SUI/RUNTIME-EVIDENCE.
- Native sheet drag indicator only once and default swipe/scrim dismissal; additional controls require
  approved reason and identifier. Bottom button spacing follows `UX/design-system/visual-rules.md`; use
  actual bottom safe area, custom sheet reads it; verify open/closed gaps on simulator and unit-test
  no-home-indicator case.

Run full-source gate (SwiftUI/localization checks). Content-only tests do not prove production-entry
journeys; use RUNTIME-EVIDENCE and `ui-verification`.
