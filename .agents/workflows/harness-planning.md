---
description: Rigorous mode — plan a high-risk or uncertain feature: specify, design, plan, and approve; then hand off to the sliced-lane generator, one slice per user story.
---

# Workflow: Harness Planning (rigorous mode)

Use a fresh `planner` for each of Specify and Implementation Plan, and a fresh `designer` for UX Design.
Delegate one fresh subagent per stage and follow [delegation](../agents/delegation.md).

Read and follow Product documentation flow (rule `PRODUCT-DOCS`). The living
requirement file is the specification; plans and evidence live in the dated workspace.

## When to use

A feature or enhancement that [`harness-router`](../skills/harness-router/SKILL.md#choose-the-mode)
routes to Rigorous mode (security, destructive migration, breaking contract, root navigation,
complex concurrency or architecture, several user stories, or unresolved behavior), or one escalated
here from `quick-change` or `standard-change`, reusing its `intent.md` and deltas. Ordinary features
use `standard-change`; bugs use `bug-fixing`.

This workflow writes no application code. It ends at approval and hands off to
[`sliced-lane-generator`](sliced-lane-generator.md).

## Core principle

No code before an approved plan. Every stage skill is invoked through the available skill
mechanism; if the Skill tool is unavailable, read the complete `SKILL.md`, follow it, and record
that once in stage evidence. Approval evidence lives on disk, never in memory.

**Workspace**: `FEATURE_DIR=.scratch/<YYYY-MM-DD>-<feature-id>/` — one per feature, never versioned.

```text
Specify & Clarify → [UX Design] → Implementation Plan & Analyze → ⛔ Approval → sliced-lane-generator
```

Every feature is a sliced-lane package: one slice per user story, one or more stories.

| | One story (one slice) | Two or more stories |
|---|---|---|
| Approvals | One: block + design + plans, after Stage 3 | Block; design (UI); plans + slices |
| Artifacts | `implementation-plan.md`, `test-plan.md`, `tasks.md`, `feature_list.json`, `summary.md` with a `## Slice <ID>` section per slice (+ `UI_contract.md`) | same |
| Execution | [`sliced-lane-generator`](sliced-lane-generator.md) / `harness-evaluation` / `harness-fix` | same |

`summary.md`'s Stage Progress table is generated from receipts by `harness/scripts/record-stage.py`
with the [`harness-planning` stage profile](../../harness/templates/summary-profiles/harness-planning.md)
for Stages 1–3; never edit it. Each stage gate below records its stage when it passes;
a stage with no UI scope records `--na`. Execution stages follow the selected generator.

---

### Stage 1 — Specify & Clarify

**INVOKE** `feature-specification`. It writes `intent.md`, `design.md`, and one
`specs/<capability>.md` delta per affected capability in the workspace, resolves every `[NEEDS CLARIFICATION]`, decides the lane, and creates
the workspace, `summary.md`, and the tracker row.

Gate: `bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> harness-planning specify "$FEATURE_DIR"`.
Two or more stories: ⛔ STOP for specification approval. One story: continue; approval comes at Stage 3.

### Stage 2 — UX Design *(UI scope; otherwise record N/A)*

**INVOKE** `ux-design`. Input: the `design.md` Screen States and navigation, supplied visual inputs, and
`docs/product/design_system.md` with its Component Registry.

1. Write `$FEATURE_DIR/UI_contract.md` (every state, viewport = design frame size, controls, fixtures,
   IME behavior; design references and reused components may be `Pending`). Gate:
   `check-stage-artifacts.sh --platform <android|ios> harness-planning ui-contract "$FEATURE_DIR"`.
2. **INVOKE** `ui-design-tool` with that contract; it drives the tool set in `UX/design-tool.json`
   (pen.dev or OpenPencil). Follow the `ux-design` common-component reuse rule; record each state's design node,
   export, and reused components. Gate:
   `check-stage-artifacts.sh --platform <android|ios> harness-planning ux-design "$FEATURE_DIR"`.

Two or more stories: ⛔ STOP for design approval. One story: continue; the design is approved with
the plans. Visual feedback updates only design artifacts; a behavior or state-inventory change returns
to Stage 1.

### Stage 3 — Implementation Plan & Analyze ⛔ STOP FOR APPROVAL

**INVOKE** `implementation-plan`. It writes `implementation-plan.md`, `test-plan.md`, `tasks.md`,
and `feature_list.json`, runs the `analyze` gate, presents the
package, and on approval records the artifact SHA-256 values, sets Status, moves the tracker, and runs:

```bash
bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> harness-planning implementation-plan "$FEATURE_DIR"
```

This command records the `Approval` stage when it exits 0; never mark it by hand.

---

## Hand-off

Planning is complete only when the Stage 3 gate exits 0. Then continue in
[`sliced-lane-generator`](sliced-lane-generator.md); the tracker stays at
`Awaiting implementation approval` and the generator executes the slices.

## Rollback routes

| Failure | Return to |
|---|---|
| Behavior, scope, data, navigation, or state-inventory change | Stage 1 (re-approval; the artifact hashes change) |
| Visual design feedback | Stage 2 |
| Plan-only feedback or analyze inconsistency | Stage 3 |

## Human-in-the-loop confirmation points

1. **One story**: one approval after Stage 3 (block + design + plans and the slice).
2. **Two or more stories**: block after Stage 1, design after Stage 2, plans and slices after Stage 3.
