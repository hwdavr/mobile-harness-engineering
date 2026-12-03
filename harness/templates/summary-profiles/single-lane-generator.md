# Stage Profile — Single-Lane Generator

`record-stage.py` lists these rows after the `harness-planning` rows when the workspace has no
`feature_list.json`.

| Stage | Status | Timestamp | Notes | Role |
|---|---|---|---|---|
| Orient | Pending | — | Plan package confirmed; plan and stage state read. | orchestrator |
| Implementation | Pending | — | Runs before Testing. | implementer |
| Testing | Pending | — | Post-implementation GREEN verification. | tester |
| UI Verification | Pending / N/A | — | Conformance review: captures at Viewport, structural checks, user approval. | tester |
| Code Quality Fix | Pending | — | | implementer |
| Product Document Update | Pending / N/A | — | Run `archive-change.py` to merge the `specs/` deltas into the capability files. | orchestrator |
| Install App To Device | Pending / N/A | — | Required for UI/instrumented/platform scope or explicit request. | orchestrator |

`Role` names who runs the stage ([delegation](../../../.agents/agents/delegation.md)): a role is a fresh
subagent for that stage; `orchestrator` is the main session, with no subagent.
