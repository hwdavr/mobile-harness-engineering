# UI View Rules

Common contract for split rule SUI. Use the approved UI contract, design system and platform UI-layer skill.

- Screen wrappers bind the single ViewModel state/effects; stateless Content renders state and dispatches
  callbacks. No business logic, use cases, repository access or data-layer imports in views (ARCH).
- One independent screen per file. Extract repeated or independently testable UI into focused components.
  Hoist local state to the lowest common owner; business state belongs in the ViewModel.
- Use registered design-system components and semantic themed tokens; never hardcode colors or bypass
  wrappers. New theme colors support light and dark appearance.
- Use rule L10N for text and accessible control labels. All interactive controls, key content,
  loading/empty/error states and navigation elements have descriptive stable test identifiers. Dynamic
  identifiers may use only immutable domain IDs or fixed catalog keys registered in the platform
  allowlist; no transient indexes, random IDs, timestamps or user text.
- Use lazy/virtualized lists, stable item identity and stable inputs where appropriate. Do not create
  needless closures or recompositions.
- Respect actual system bars, safe areas, keyboard insets and design-system bottom-button spacing, never
  fixed system-bar heights. The focused input and necessary actions remain visible and usable.
- Editable screens/sheets require closed, open and dismissed states in the UI contract with full-window
  keyboard design; follow rule RUNTIME-EVIDENCE for actual keyboard geometry. Bottom toolbar is
  dismissed/restored by default; a toolbar-visible alternative is permitted only where the platform rule
  allows it and the UI contract documents the reason, geometry and passing real-IME test.
- Editable sheets stay open on focus; expand above the keyboard and keep results scrollable. Use the
  native drag indicator only once. No generic close button unless explicitly required/approved; native
  scrim/swipe dismissal is default. Additional exit controls need a documented reason and stable
  identifier.

## Verification

Run the platform full-source gate. Isolated Content tests prove rendering/callbacks, not shipped
navigation, lifecycle or IME boundaries. Use RUNTIME-EVIDENCE and `ui-verification` for runtime assertions
and approved conformance; source checks alone cannot prove UX.
