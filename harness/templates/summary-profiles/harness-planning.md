# Stage Profile — Harness Planning

| Stage | Status | Timestamp | Notes | Role |
|---|---|---|---|---|
| Specify & Clarify | Pending | — | `intent.md`, `design.md`, `specs/` deltas; no `[NEEDS CLARIFICATION]` left. | planner |
| UX Design | Pending / N/A | — | UI scope only: UI contract inventory, Pen design with registered components. | designer |
| Implementation Plan & Analyze | Pending | — | `implementation-plan.md` + `test-plan.md` (+ `tasks.md`/`feature_list.json` when sliced); analyze gate passes. | planner |
| Approval | Pending | — | One story: one approval of block, design, and plans. Two or more: plans and slices. Hand off to sliced-lane-generator. | orchestrator |

`Role` names who runs the stage ([delegation](../../../.agents/agents/delegation.md)): a role is a fresh
subagent for that stage; `orchestrator` is the main session, with no subagent.
