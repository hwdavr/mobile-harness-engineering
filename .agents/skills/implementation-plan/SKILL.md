---
name: implementation-plan
description: Plan an approved change (Spec Kit /plan + /tasks + /analyze) - implementation-plan.md + tasks.md for a feature, implementation-plan.md alone for a bug fix; stop for approval.
---

# Skill — Implementation Plan (Plan + Tasks + Analyze)

## Purpose

Produce a reviewable plan before any code is written, in the dated workspace
`.scratch/<YYYY-MM-DD>-<feature-id>/`:

| Artifact | Bug fix (single lane) | Sliced lane (every rigorous-mode feature) |
|---|---|---|
| `implementation-plan.md` — HOW the code changes; canonical Rule Applicability | ✓ plus Root Cause & Reproduction, `## Verification` | ✓ plus `## Slices`, `## Verification Strategy`, platform contract |
| `tasks.md` — outcome tasks per slice, not approved | — | ✓ |

A feature is always sliced (one slice per `intent.md` user story, one or more). The single lane is
only for `bug-fixing` Fix Plans. No plan writes `test-plan.md`.

Approval covers decisions that stay true while the code is written: what each slice (or the fix)
proves and at which test layer. No plan or summary names test files or methods: the Test stage
writes rows in `summary.md` (a slice's section, or a bug fix's `## Tests`), which change without
re-approval, and tags each test with what it covers (`harness/scripts/lib/test_tags.py`).

## Load

- `harness/templates/implementation-plan-template.md`, plus `harness/templates/tasks-template.md`
  (sliced lane).
- Only the fragments whose trigger holds; skip the rest:

  | Trigger | Fragments |
  |---|---|
  | Bug-fixing lane | `harness/templates/implementation-plan-fragments/bug.md` |
  | Platform-bound change | `harness/templates/implementation-plan-fragments/platform.md` |
- `harness/templates/rule-applicability-template.md` (decision vocabulary and triggers).
- `intent.md` and the `specs/` deltas in the workspace, or for a bug the plan's Root Cause &
  Reproduction. For UI scope, the approved `UI_contract.md`, its Pen references,
  and the design-system Component Registry.
- rule `TEST-PRACTICES`. Load a conditional rule only when its row is `Required`, excepted,
  or newly triggered; rule `RUNTIME-EVIDENCE` only for platform, instrumented,
  journey, or UI claims; rule `SEC` when Required or excepted.

## Execute

### 1. Implementation plan — `implementation-plan.md`

Follow the template exactly. In particular:

- **Product Requirements**: one row for `intent.md` and one for every
  `specs/<capability>.md`; leave the SHA-256 column `<64 hex characters>` until approval. A bug
  restoring existing behavior writes one `none — restores FR-###` row naming the capability file.
  A rigorous refactor records approval for `intent.md` without an artifact hash. Reference existing
  capabilities by `docs/product/requirements/<capability>.md` in this section where applicable.
- **Rule Applicability** is the rules gate: decide all ten rows before Phase 0 and re-check them
  after Phase 1. A deviation is an `Exception — approved by <user/date>` row stating its boundary.
  Every `Required` row states its planned work and verification in its "Planned work and evidence"
  cell, and nowhere else; in the sliced lane also tag a task with the
  rule ID (`ARCH`, `IMPL`, `TEST` are standing rules, exempt). Do not add analytics events or logs
  only because a row exists.
- **Phase 0** resolves every `NEEDS RESEARCH` unknown (decision, rationale, alternatives).
- **Phase 1**: Design Decisions (ownership, new modules, boundaries, reuse; no file list), data model
  and migrations, API contract changes against `sharedContracts/openapi.yaml`, and UiState. A bug fix
  writes the fragment's Project Structure (every file the fix touches) instead of Design Decisions.
- **Data Needs gaps** (UI scope): resolve every gap listed in `UI_contract.md` `## Data Needs` under API
  Contract Changes or Data Model & Persistence, citing its state ID. A gap that would change approved
  behavior or a frame returns to `feature-specification`.
- **Do not repeat approved artifacts**: cite `FR-###`/`AC-###`, state and stage IDs instead of copying
  requirement text, UI states, or reused components; `specs/` and `UI_contract.md` own them. A needed
  component that is not registered is added to the design-system Component Registry with approval first.
- Classify each verification item as maintained regression or ephemeral exploration; temporary
  WireMock/device exploration belongs to `exploratory-qa` with `agent-device`, never to an
  `androidTest` class or CI dependency.

### 2. Sliced lane — Slices, Verification Strategy, platform contract

For a rigorous refactor, plan slices around independently verifiable regression outcomes. Map preserved behavior to
existing scenarios where applicable and use intent success criteria to cover
internal outcomes. Retain all applicable security checks.

- **Vertical slices** (`## Slices`, one row per `intent.md` user story): each feature slice must pass the test
  "After this slice ships alone, a user can observe <delta> through the existing entry point
  <screen or action already in the app>." Merge any horizontal slice into the story that first makes
  it user-visible. Order by priority; put the riskiest foundation first only when it is itself vertical.
  - **Visual verification** is Yes on exactly one slice, the last one that affects UI; it owns the
    conformance review of every `UI_contract.md` state.
  - **Journey required** is Yes when any AC of the slice crosses a destination, back stack, saved
    state, recreation, or post-return persistence boundary; `NAV: Required` needs at least one Yes.
- **Verification Strategy**:
  - `### Acceptance Coverage` has one row per user story and test layer (or `Out of scope — <reason>`)
    and lists IDs only: every ADDED/MODIFIED `FR-###`/`AC-###` and every `SC-###` exactly once. Each In scope
    `AC-###` gets one primary automated test in its slice; a fallback, error, boundary, or
    compatibility outcome gets its own AC.
  - In a rigorous refactor, keep all intent success criteria in scope. For each in-scope regression
    scenario or intent criterion, require a test in its slice. Use `<capability>#AC-###` or
    `intent#SC-###` in the slice's Tests table and in the test comment.
  - Each affected API endpoint is verified by at least one integration test using a shared JSON
    scenario; say so in the coverage row's layer.
  - Name no test files, methods, or commands here.
- **Platform Capability & Environment Contract**: `- **Platform-bound**: No — <reason>`, or for a
  platform-bound change the [`platform.md`](../../../harness/templates/implementation-plan-fragments/platform.md)
  fragment: real boundary test IDs, a `Real boundary signal` that is a case-insensitive
  `grep -E` pattern of identifiers in each real-boundary test source (for example
  `MainActivity|GLOBAL_ACTION_BACK`, never a sentence), and the Platform Capability Matrix.

### 3. Sliced lane — `tasks.md`

Follow [`tasks-template.md`](../../../harness/templates/tasks-template.md): one `## US-n — <title>`
section per slice, in the Slices order; outcome tasks `- [ ] T### [RULE] <outcome> (AC-###)` with no
file paths. Shared prerequisites go in the first slice, final checks (quality gates, Product
Document Update) in the last. `tasks.md` is not approved; tasks may be re-split while the approved
scope stays the same.

### 2–3. Bug fix — `## Verification`

The bug fragment's `## Verification` replaces Slices, Verification Strategy, and `tasks.md`: the
reproduction test that turns GREEN, related existing tests, each new regression outcome and its
layer, and, for UI bugs, the `UI_contract.md` states the fix touches. Name no other test files,
methods, or commands; the Testing stage writes the rows in `summary.md` (`## Tests`,
`## Production Journey Boundary` when `NAV` is Required) and tags the tests. No screenshot
golden or `TC-*-VIS` row.

### 4. Analyze

```bash
bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> harness-planning analyze .scratch/<YYYY-MM-DD>-<feature-id>
```

(`bug-fixing analyze` for bugs.) Fix every inconsistency at its source: a requirement gap returns to
`feature-specification`; a design gap returns to UX Design; plan and test gaps are fixed here.
The passing `analyze` gate records the stage; add its evidence in `summary.md`.

## Approval — ⛔ MANDATORY STOP

Present the package and wait for explicit approval. Do not create or edit source files before it.

- **One story**: one review covers `implementation-plan.md` (Slices, Verification Strategy, platform
  contract) and, for UI scope, the visual design; the specification and screen list were approved
  earlier. Without UI scope it also covers `intent.md` and the `specs/` deltas. `tasks.md` is shown but
  not approved.
- **Two or more stories**: the specification and any design were approved earlier; this review covers
  `implementation-plan.md` (Slices, Verification Strategy, platform contract); `tasks.md` is shown
  but not approved.
- **Bug fix**: the Fix Plan (`implementation-plan.md`), as `bug-fixing` describes.

Feedback routing: visual feedback → UX Design (design artifacts only); behavior, scope, data,
navigation, or state-inventory changes → `feature-specification`; plan-only feedback stays here.

On approval:

1. Set the `intent.md` **Status** to `Approved — <user>, <YYYY-MM-DD>` (one story without UI scope; otherwise it is already approved, and a bug fix has no `intent.md`) and set the plan **Status** to Approved. Apply [product-docs-start](../product-docs-start/SKILL.md) for artifact hashes in Product Requirements (`python3 harness/scripts/tests/change_fixture.py "$FEATURE_DIR"` prints the rows). These fields are the approval record.
2. Move the tracker and run `bash harness/scripts/check-feature-lifecycle.sh`:
   - **Feature**: `Awaiting implementation approval`, then stop. The generator picks up the
     row, moves it to `In Progress`, and starts the first slice without receipts
     (`python3 harness/scripts/lib/slice_plan.py status "$FEATURE_DIR"`). Do not set
     `In Progress` yourself.
3. Run the post-approval gate:
   `bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> <workflow> implementation-plan .scratch/<YYYY-MM-DD>-<feature-id>`.

**APPROVED →** a bug fix continues in `bug-fixing`. A feature ends the session: tell the user
to start the generator (`bash harness/scripts/<agent>-harness-generator.sh`, the scheduled
launcher, or "Read `.agents/workflows/sliced-lane-generator.md`").
