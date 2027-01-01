---
description: Rigorous mode — plan a high-risk or uncertain feature: specify, design, plan, and approve; then hand off to the sliced-lane generator, one slice per user story.
---

# Workflow: Harness Planning (rigorous mode)

The main session runs Specify and Implementation Plan itself; one `designer` runs UX Design until its gates pass.
For UX Design: Delegate one fresh subagent per stage and follow [delegation](../agents/delegation.md).

Invoke [product-docs-start](../skills/product-docs-start/SKILL.md) for affected requirements and change contracts.

## When to use

A feature or enhancement that [`harness-router`](../skills/harness-router/SKILL.md#choose-the-mode)
routes to Rigorous mode (security, a change a revert cannot undo, auth-gating navigation or a deep
link, complex concurrency or architecture, or unresolved behavior; size alone never qualifies), or one
escalated here from `quick-change` or `standard-change`, reusing its `intent.md` and deltas. Ordinary
features, large ones included, use `standard-change`; bugs use `bug-fixing`.

This workflow writes no application code. It ends at approval and hands off to
[`sliced-lane-generator`](sliced-lane-generator.md).

## Behavior-preserving refactors

When the router selects Rigorous for a refactor, declare `**Mode**: rigorous` and
`**Kind**: refactor` in `intent.md`. Use the same stages, plan approval, and
independent review. No spec delta is needed for behavior-preserving work.

Declare `**UI scope**: Yes — <affected screens>` when a refactor can affect rendered UI,
including when the intended appearance and states stay the same. Run Stage 2 and follow
[`ux-design`](../skills/ux-design/SKILL.md#reuse-approved-design-references) to reuse approved
references. Plan conformance verification for the affected states.

## Core principle

No code before an approved plan. Every stage skill is invoked through the available skill
mechanism; if the Skill tool is unavailable, read the complete `SKILL.md`, follow it, and record
that once in stage evidence. Approval evidence lives on disk, never in memory.

**Workspace**: `FEATURE_DIR=.scratch/<YYYY-MM-DD>-<feature-id>/` — one per feature, never versioned.

```text
Specify & Clarify → [UI contract + data check] → ⛔ → [UX Design] → ⛔ → Implementation Plan & Analyze → ⛔ → sliced-lane-generator
```

Every feature is a sliced-lane package: one slice per user story, one or more stories.

| | One story (one slice) | Two or more stories |
|---|---|---|
| Approvals | UI: block + screen list; then design + plans. No UI: one, after Stage 3 | Block (+ screen list for UI); design (UI); plans + slices |
| Artifacts | `implementation-plan.md` (Slices, Verification Strategy), `tasks.md`, `summary.md` with a `## Slice <ID>` section per slice holding its tests and evidence (+ `UI_contract.md`) | same |
| Execution | [`sliced-lane-generator`](sliced-lane-generator.md) / `harness-evaluation` / `harness-fix` | same |

`summary.md`'s Stage Progress table is generated from receipts by `harness/scripts/record-stage.py`
with the [`harness-planning` stage profile](../../harness/templates/summary-profiles/harness-planning.md)
for Stages 1–3; never edit it. Each stage gate below records its stage when it passes;
a stage with no UI scope records `--na`. Execution stages follow the selected generator.

---

### Stage 1 — Specify & Clarify

**INVOKE** `feature-specification`. It writes `intent.md` (including the user stories) and any
`specs/<capability>.md` behavior deltas, resolves every `[NEEDS CLARIFICATION]`, decides the lane, and creates
the workspace, `summary.md`, and the tracker row.

Gate: `bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> harness-planning specify "$FEATURE_DIR"`.

**UI scope**: then **INVOKE** `ux-design` steps 1–2 in the main session. They write
`$FEATURE_DIR/UI_contract.md`: every state, viewport = design frame size, controls, fixtures, IME
behavior, the Frame Plan (new, generated, and reused frames, with the total), and Data Needs (the source
of everything a state shows or submits, and each gap). Design references and reused components may be
`Pending`. Draw nothing in this stage. Gate:
`check-stage-artifacts.sh --platform <android|ios> harness-planning ui-contract "$FEATURE_DIR"`.

UI scope, or two or more stories: ⛔ STOP for specification approval. For UI scope the same approval
confirms the screen list and the data gaps. One story without UI scope: continue; approval comes at Stage 3.

### Stage 2 — UX Design *(UI scope; otherwise record N/A)*

**INVOKE** `ux-design` steps 3–4. Input: the approved `UI_contract.md` (**Screen list** `Confirmed`), the
`intent.md` UI scope, stories, and navigation, supplied visual inputs, and
`UX/design-system/README.md` with its `components.md` (Component Registry) and `business-knowledge.md`.

1. Draw only the frames in the confirmed Frame Plan. A frame to add or remove goes back to the user.
2. **INVOKE** `ui-design-tool` with that contract; it drives the tool set in `UX/design-tool.json`
   (pen.dev, OpenPencil or Claude Design). Follow the `ux-design` common-component reuse rule; record each state's design node,
   export, and reused components. Gate:
   `check-stage-artifacts.sh --platform <android|ios> harness-planning ux-design "$FEATURE_DIR"`.

Two or more stories: ⛔ STOP for design approval. One story: continue; the design is approved with
the plan at Stage 3. Visual feedback updates only design artifacts; a behavior or state-inventory change returns
to Stage 1.

For OpenPencil, the designer returns the verified candidate and its hashes in the
[approval handoff](../skills/ui-design-tool/references/openpencil.md#promote-after-approval).
After explicit approval, the main session runs mechanical promotion and checks the final exports
using that handoff. Route further visual feedback to the designer.

### Stage 3 — Implementation Plan & Analyze ⛔ STOP FOR APPROVAL

**INVOKE** `implementation-plan`. It writes `implementation-plan.md` (Slices, Verification Strategy,
platform contract) and `tasks.md`, resolves every Data Needs gap in its API and data design, runs the `analyze` gate, presents the
package, and on approval records the artifact SHA-256 values as specified by the `product-docs-start` skill, sets Status, moves the tracker, and runs:

```bash
bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> harness-planning implementation-plan "$FEATURE_DIR"
```

This command records the `Approval` stage when it exits 0; never mark it by hand.

---

## Hand-off

Planning is complete only when the Stage 3 gate exits 0. Then stop and have the user start a fresh session
for [`sliced-lane-generator`](sliced-lane-generator.md), which reads the workspace from disk; the tracker stays at
`Awaiting implementation approval` and the generator executes the slices.

## Rollback routes

| Failure | Return to |
|---|---|
| Behavior, scope, data, navigation, state-inventory, or Frame Plan change | Stage 1 for re-approval |
| Visual design feedback | Stage 2 |
| Plan-only feedback or analyze inconsistency | Stage 3 |

## Human-in-the-loop confirmation points

1. **One story, no UI**: one approval after Stage 3 (block + plans and the slice).
2. **One story with UI**: block and screen list after Stage 1; design, plans, and the slice after Stage 3.
3. **Two or more stories**: block (and screen list for UI) after Stage 1, design after Stage 2 (UI), plans and
   slices after Stage 3.
