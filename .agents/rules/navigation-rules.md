# Navigation Rules

Common contract for NAV; platform files supply framework mechanics.

- Typed routes (constants/sealed types/enums), never inline raw strings. Pass simple
  serializable/hashable IDs and fetch objects at destinations, not complex payloads.
- Required arguments are non-optional; optional arguments have explicit defaults.
- Define back-stack semantics: detail pushes; login removed after successful auth; tab switches avoid
  duplicate destinations. Verify intended UX.
- One-off effects from ViewModel or ViewModel-owned navigation state consumed by screen; no boolean
  destination flags in UI state.
- Declare deep links beside their route, validate all untrusted arguments (SEC), exercise on real runtime.
- Routes reachable in tests using deterministic seed data or direct helpers where needed; production
  journey claims follow RUNTIME-EVIDENCE, never substituted by direct helpers.

Run the platform navigation checker through full-source gate and the affected registered journeys where
required.
