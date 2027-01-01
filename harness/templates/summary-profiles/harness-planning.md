# Stage Profile — Harness Planning

| Stage | Status | Timestamp | Notes | Role |
|---|---|---|---|---|
| Specify & Clarify | Pending | — | `intent.md`, `specs/` deltas; no `[NEEDS CLARIFICATION]` left. UI scope: `UI_contract.md` inventory, Frame Plan, Data Needs, and the confirmed screen list. | orchestrator |
| UX Design | Pending / N/A | — | UI scope only: the confirmed frames drawn with registered components; design references completed. | designer |
| Implementation Plan & Analyze | Pending | — | `implementation-plan.md` (Slices, Verification Strategy) + `tasks.md`; analyze gate passes. | orchestrator |
| Approval | Pending | — | One story: design (UI) and plans, plus the block when there is no UI scope. Two or more: plans and slices. Hand off to sliced-lane-generator. | orchestrator |

`Role` names who runs the stage ([delegation](../../../.agents/agents/delegation.md)): a role is a fresh
subagent for that stage; `orchestrator` is the main session, with no subagent.
