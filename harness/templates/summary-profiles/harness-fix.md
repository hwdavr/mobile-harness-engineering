# Stage Profile — Harness Fix

Legacy (before 2026-12-12). `harness-fix` now defines a definition of done and records no stages;
its evidence lives in `summary.md` `## Fix Pass`. These rows render only for a workspace that already
has `record-stage.py --fix` receipts (Scope = `fix`), and no gate requires them.

| Stage | Status | Timestamp | Notes |
|---|---|---|---|
| Fix Orient | Pending | — | Consolidated fix list in `summary.md` `## Fix Pass`. |
| Fix Setup & Verify Baseline | Pending | — | |
| Fix Findings | Pending | — | Per-finding status updated in both review reports. |
| Fix Re-verify | Pending | — | |
| Fix Finalize & Exit | Pending | — | Tracker routed to `To be human reviewed`. |
