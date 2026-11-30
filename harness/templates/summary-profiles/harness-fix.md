# Stage Profile — Harness Fix

`record-stage.py --fix` records these rows (Scope = `fix`); they appear once a fix pass records its
first stage. `check-evaluation-fix-contract.sh --fix` requires all six Complete or N/A.

| Stage | Status | Timestamp | Notes |
|---|---|---|---|
| Fix Orient | Pending | — | Consolidated fix list in `summary.md` `## Fix Pass`. |
| Fix Setup & Verify Baseline | Pending | — | |
| Fix Findings | Pending | — | Per-finding status updated in both review reports. |
| Fix Re-verify | Pending | — | |
| Fix Finalize & Exit | Pending | — | Tracker routed to `To be human reviewed`. |
| Fix Install App To Device | Pending / N/A | — | Required for UI/instrumented/platform scope or explicit request. |
