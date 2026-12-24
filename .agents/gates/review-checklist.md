# Review Checklist

## Purpose
Platform-neutral checklist for reviewing any code change before it is considered complete. Review
each affected app against this list **and** its own `.agents/gates/review-checklist.md`, which names
the concrete APIs (string resources, color tokens, test identifiers, build/lint commands).

## Merge Approval

- [ ] A designated human reviewer has reviewed the report and explicitly approved the change before merge.
- [ ] Any rule exception cites the user's direct approval and its exact boundary.
- [ ] Every affected platform is reviewed; a change shipped to both apps is not complete with one reviewed.

---

## Layer Boundaries

- [ ] UI layer does not call repositories or data sources directly
- [ ] ViewModel does not import networking, persistence, or other data-layer types
- [ ] Domain layer has no UI-framework or OS SDK imports
- [ ] DTOs are not exposed outside the data layer
- [ ] No domain models are used directly in UI views without mapping to UI models (if formatting is needed)
- [ ] No fully-qualified type names used inline in **any** file — production **or** test code — reference types through imports

---

## State and UI

- [ ] Each modified screen renders from a single UI state
- [ ] All user-visible text uses the platform's localized string resources — no hardcoded strings
- [ ] All colors come from design-system tokens — no hardcoded color literals
- [ ] All interactive elements have a stable test identifier
- [ ] One-off events (navigation, toast, dialog) are one-off effects — not permanent UI-state fields
- [ ] Loading, success, empty, and error states are all handled in UI state

---

## Testing

- [ ] New use cases, ViewModels, and mappers have unit tests
- [ ] At least one integration test per new API endpoint; an on-device loopback boundary is valid when the shipped app process is part of the claim
- [ ] Shared JSON scenarios used — no inline API mock data in test cases or fixture-server contract payloads
- [ ] Loopback-boundary tests start the server before app launch, drive the shipped HTTP client, record redacted receipts, and fail closed on listener/setup failure
- [ ] Platform capability matrix exists and covers minimum, target, and important API boundaries
- [ ] Unsupported runtime/device/model/locale/permission conditions fail loudly; no skipped environment is recorded as pass
- [ ] Platform-bound behavior has a real on-device boundary test on each affected platform; fakes and off-device intent tests are supplemental only
- [ ] Navigation, saved-state, back-stack, destination-recreation, and post-return persistence behavior has a named production-entry on-device journey; content/ViewModel tests are supplemental only
- [ ] Rich-text/inline-formatting appearance claims assert the rendered text's style runs in the named test; model marks and device screenshots alone are supplemental
- [ ] UI states have an approved conformance review (capture at Viewport, structural check, registered components); no screenshot golden was recorded or compared
- [ ] Coverage ≥ 80% overall, ≥ 90% for new ViewModels/use cases (platform `check-coverage.sh`)
- [ ] All tests pass, and the platform full-source rules bundle passes, for every affected platform
- [ ] Rendering/generation tests assert semantic content (node labels, shapes, connectors), not just envelope tags (`<svg>`, `<html>`)

## Test Code Quality

- [ ] No fully-qualified type names in test files — use top-level imports
- [ ] No wildcard imports in test files
- [ ] Test file imports are sorted with no blank lines between them

---

## Scope Discipline

- [ ] No unrelated changes mixed into this diff
- [ ] No speculative refactoring of files not required by the task
- [ ] Build tool, plugin, and dependency versions not changed unless explicitly required
- [ ] No broad theming redesign or repository-wide package moves

---

## Security

- [ ] If a security boundary changed, the platform security rule was loaded and the review records its trust boundary, validation/failure behavior, and evidence; the platform AI/WebView evaluator and contract passed
- [ ] No secrets, API keys, or tokens hardcoded in source
- [ ] No PII (name, email, phone) logged
- [ ] Sensitive data not stored in plaintext
- [ ] No unsafe WebView or deep link handling introduced
- [ ] Auth/session behavior not weakened

---

## Build and Quality

- [ ] Each affected app's build, test, format, static-analysis, and lint commands pass (listed in its `AGENTS.md` and review checklist)
