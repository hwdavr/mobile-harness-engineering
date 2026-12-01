# Stage Profile — Harness Planning

| Stage | Status | Timestamp | Notes | Role |
|---|---|---|---|---|
| Specify & Clarify | Pending | — | `intent.md`, `design.md`, `specs/` deltas; no `[NEEDS CLARIFICATION]` left. | planner |
| UX Design | Pending / N/A | — | UI scope only: UI contract inventory, Pen design with registered components. | planner |
| Implementation Plan & Analyze | Pending | — | `implementation-plan.md` + `test-plan.md` (+ `tasks.md`/`feature_list.json` when sliced); analyze gate passes. | planner |
| Approval | Pending | — | Single lane: one approval of block, design, and both plans; continue with single-lane-generator. Sliced lane: hand off to sliced-lane-generator. | orchestrator |

`Role` names who runs the stage ([delegation](../../../.agents/agents/delegation.md)): a role is a fresh
subagent for that stage; `orchestrator` is the main session, with no subagent.
