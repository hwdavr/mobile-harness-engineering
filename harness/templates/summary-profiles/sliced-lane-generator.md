# Stage Profile — Sliced-Lane Generator

`record-stage.py` lists these rows once per slice in the `implementation-plan.md` `## Slices` table
(Scope = slice id), after the `harness-planning` rows. A slice passes when its Update State row is
complete on every platform.

| Stage | Status | Timestamp | Notes | Role |
|---|---|---|---|---|
| Orient | Pending | — | | orchestrator |
| Setup | Pending / N/A | — | Runtime readiness when required. | orchestrator |
| Verify Baseline | Pending | — | | orchestrator |
| Implement | Pending | — | Exit gate: build, lint, source rules, and new-clone check on the finished slice. | orchestrator |
| Test | Pending | — | Exit gate: the slice's `### Tests` traced and green on the finished slice. | orchestrator |
| Code Quality Fix | Pending | — | Exit gate: lint, full source rules, coverage (hook after Test). | orchestrator |
| Update State | Pending | — | | orchestrator |
| Clean Exit | Pending | — | | orchestrator |

The slice is built in any order before Implement; Implement, Test and Code Quality Fix are exit gates
recorded on the finished source, and `check-slice-passing.py` requires all three on the current
`source_sha256`.

`Role` names who runs the stage ([delegation](../../../.agents/agents/delegation.md)): a role is a fresh
subagent for that stage; `orchestrator` is the main session, with no subagent.
