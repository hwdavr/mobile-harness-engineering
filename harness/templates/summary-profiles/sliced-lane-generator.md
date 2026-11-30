# Stage Profile — Complex Feature Generator

`record-stage.py` lists these rows once per slice in `feature_list.json` (Scope = slice id), after
the `harness-planning` rows.

| Stage | Status | Timestamp | Notes |
|---|---|---|---|
| Orient | Pending | — | |
| Setup | Pending / N/A | — | Runtime readiness when required. |
| Verify Baseline | Pending | — | |
| Implement | Pending | — | Runs before Test. |
| Test | Pending | — | Post-implementation GREEN verification. |
| Code Quality Fix | Pending | — | |
| Update State | Pending | — | |
| Clean Exit | Pending | — | |
| Install App To Device | Pending / N/A | — | Required for UI/instrumented/platform scope or explicit request. |
