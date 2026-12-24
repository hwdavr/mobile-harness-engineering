---
name: impact-analysis
description: Map what an Android/iOS change touches before approval - code and its other users, every related requirement, contracts, existing tests, past pitfalls. Read-only; writes ## Impact.
---

# Impact Analysis

Find what a change touches **before** its contract is approved, so nothing surfaces only in the middle
of implementation. It is read-only and mode-neutral: the calling workflow names the contract the
findings go into (today the standard-mode `intent.md`). It records facts with references, never a plan,
task list, or file-by-file steps.

## Input

- The requested outcome (the user's words and anything already clarified).
- The change workspace and the affected app(s).

Rules `ARCH` and `TEST` and each affected platform `AGENTS.md` are already loaded (L1); load nothing else
up front.

## Procedure

Search; do not guess. A broad sweep may go to a read-only search subagent (fresh context, a cheaper
model is fine); only the recorded result counts.

1. **Anchors.** List what the request names or implies: screens, routes, entities and fields, string
   keys, API operations, analytics events, shared components. Each step below searches every anchor.
2. **Requirements, all of them.** Search every file in `docs/product/requirements/`, not only the
   target capability. Record the requirements the change targets (`<capability>.md#FR-###`/`AC-###`)
   and every **related** `<capability>.md#AC-###` that describes the same screen, entity, or flow and
   must not regress.
3. **Code, per affected app.** Record the entry points and the layers touched (UI, ViewModel, use case,
   repository, data), then the **other users** of what changes: call sites, shared components, routes,
   string keys, persisted data. Note where Android and iOS are built differently today.
   If configured, use [Graphify](../../../harness/tools/harness-tools.md#graphify) for scoped caller and
   dependency leads. Confirm the relevant edges in source and use native search for gaps.
   **Reuse:** for each component, use case, repository method, or helper the request implies,
   search each affected app for an existing one that already does the job (Graphify's reuse
   discovery when configured, otherwise native search) and confirm it in source. Record what to
   reuse or extend; a new one is justified only when nothing fits.
4. **Contracts.** Check whichever the anchors reach: `sharedContracts/openapi.yaml`,
   `docs/product/journey-registry.yaml`, analytics event definitions, the Component Registry in
   `UX/design-system/components.md`, and localized strings. Absent ones are `none`.
5. **Existing tests.** Say which of the touched behavior and related criteria tests already cover, and
   the gaps.
6. **Past knowledge.** Search `docs/knowledge/` (ADRs, past bugs, pitfalls) by anchor and open only
   matches.
7. **Sort the findings.**
   - Technical facts → `## Impact` below.
   - Product decisions the findings raise (behavior, scope, priority) → the contract's Open Questions,
     resolved through the router's [Clarify](../harness-router/SKILL.md#clarify) protocol.
   - A trigger of a higher mode → re-check [Choose the mode](../harness-router/SKILL.md#choose-the-mode).

Done when every anchor has been searched in the requirements and in the code of each affected app.

## Output — `## Impact`

Write this section into the contract the caller names. Link sources; never copy them. Name screens,
components, and requirements (`<capability>.md#AC-###`), not source or test files or functions: the
approved contract must stay true while the code is written. A subsection with nothing found says
`none — <reason>`.

```markdown
## Impact

- **Anchors**: <screens, routes, entities, strings, APIs, events>
- **Code**: <android: screens and components — role; other users> / <ios: …>
- **Reuse**: <existing components / use cases / helpers to reuse or extend, or none found — what was searched>
- **Related requirements (must not regress)**: <capability>.md#AC-###, …
- **Contracts**: <openapi / journey / analytics / components / strings, or none — reason>
- **Existing tests**: <behavior already covered; gaps>
- **Platform differences**: <how the apps differ today, or none>
- **Knowledge**: <docs/knowledge/… — lesson, or none found>
```

## Later in the change

When implementation reaches an area this sweep did not cover, rerun steps 1–7 for that area only and
append the findings. The calling workflow decides what a finding requires (continue, ask, or raise the
mode).
