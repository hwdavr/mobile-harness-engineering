# Runtime Testing Evidence Rules

Common contract for RUNTIME-EVIDENCE: load on UI, gestures, navigation/back stack, saved/restored state,
post-return persistence, rendering, OS SDK, device, model, locale, permission or visual claims. Platform
files name test APIs and runners.

## Runtime Selection and Execution

Classify ephemeral versus maintained testing per TEST. Exploratory QA uses `agent-device` and
`.qa-artifacts/`; does not require new app tests. For maintained acceptance:
- Prefer simulator/emulator; physical device only when no suitable virtual runtime. Stable test
  identifiers, real gestures and observable waits (no fixed sleep).
- Production entry/graph for navigation, lifecycle, saved state or post-return claims; isolated component
  hosts prove only rendering/callbacks.
- No live production backend. Deterministic local fixtures: start loopback server before launch,
  validated local URL through DI/launch, redacted method/path/status receipts and teardown. Listener
  failure, missing URL, zero requests or live fallback blocks evidence.

## Platform-Bound Evidence

OS-owned boundaries (input/selection, system services, permission, hardware, storage, accessibility,
motion settings) require a real on-device test per affected platform of the shipped adapter and
observable platform result, plus deterministic off-device tests. Fake adapters/callbacks, seam
instantiation and intent-only assertions are supplemental. An unavailable required device, model, locale,
permission, SDK/service or runtime must fail or be Blocked/Revise, never pass by warning/skip.
Test target runtime; additionally test minimum runtime only for version-specific behavior/path, document
reason in capability matrix (`check-platform-evidence.sh`).

## IME Window Boundary

Editable input requires full-window closed/open/dismissed coverage and declared layout policy (SUI, UI
contract). Real production-entry test follows actual route, taps real input, waits for settled software
keyboard, asserts input/panel/results/actions in window coordinates against keyboard top, dismisses and
asserts restoration. Tag `keyboard-open:`/`keyboard-dismiss:` and retain runner reports under
`evidence/test-results/<platform>/` (`test-plan-fragments/ime.md`). Static images, prefilled query, focus
clearing, host fixtures and configuration-only assertions cannot prove real IME geometry.

## Production Journey Boundary

Launch shipped entry/graph, perform real gestures through stable IDs, cross declared return boundary and
assert visible post-return result. Direct ViewModel calls, internal state changes, callbacks and
content-only tests supplement only. Register shipped journeys in `docs/product/journey-registry.yaml`;
during bug-fix or API-update testing, run each affected one from the repo root:

```bash
bash harness/scripts/check-journey-registry.sh --platform <android|ios> --run-one <journey-id>
```

Use `--run-all` only when the workflow requires the full registry.

## UI Conformance Evidence

UI appearance is approved by a conformance review, never by a screenshot golden; use `ui-verification`.
For each `UI_contract.md` state: deterministic native capture at approved viewport, fixture, theme,
locale and font scale. Never resize a capture or an export to make them match. Also required: structural
assertions for required IDs, order, visibility, clipping and contract tolerance (default 4pt/dp and 5%
size); verify registered components/wrappers; user approval per state in `ui_verification.json`. Pixel
similarity/recorded goldens cannot establish acceptance. Device screenshots supplement review unless the
approved platform capture procedure uses them; device tests prove interactions and boundary behavior.

## Rendered Rich-Text Evidence

Rendered styles (bold, italic, underline, strikethrough, code, monospace) require actual style-run
assertions through platform semantics/accessibility plus review capture. Model marks, toolbar state, raw
text and nonempty PNG are supplemental. Execute `check-rendered-output-contract.sh` for the named method
where provided.
