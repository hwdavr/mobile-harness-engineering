# Stage Profile — Complex Feature Generator

`record-stage.py` lists these rows once per slice in `feature_list.json` (Scope = slice id), after
the `harness-planning` rows.

| Stage | Status | Timestamp | Notes | Role |
|---|---|---|---|---|
| Orient | Pending | — | | orchestrator |
| Setup | Pending / N/A | — | Runtime readiness when required. | orchestrator |
| Verify Baseline | Pending | — | | orchestrator |
| Implement | Pending | — | Runs before Test. | implementer |
| Test | Pending | — | Post-implementation GREEN verification. | tester |
| Code Quality Fix | Pending | — | | implementer |
| Update State | Pending | — | | orchestrator |
| Clean Exit | Pending | — | | orchestrator |
| Install App To Device | Pending / N/A | — | Required for UI/instrumented/platform scope or explicit request. | orchestrator |

`Role` names who runs the stage ([delegation](../../../.agents/agents/delegation.md)): a role is a fresh
subagent for that stage; `orchestrator` is the main session, with no subagent.
