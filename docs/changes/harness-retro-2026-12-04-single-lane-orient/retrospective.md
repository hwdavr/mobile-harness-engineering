# Harness retrospective: the single lane starts with Orient

Date: 2026-12-04

## Incident

- **Trigger:** the user asked why the sliced lane has an Orient stage (`feature-orient`) and the single lane does not, then asked for one at the start of the single lane, with the stage numbers kept in order.
- **Observed gap:** `.agents/workflows/single-lane-generator.md` started at "Stage 4 — Implementation". A single-lane feature resumed in a new session had no step telling the agent to re-read the approved plan and the stage receipts before continuing.
- **Affected stage:** the start of `single-lane-generator`.

## Classification and root cause

`WORKFLOW_GAP`. The orient steps (lifecycle check, plan confirmation, stage status, git history, knowledge search) were attached only to the sliced lane. In the single lane they were implied by running straight after `harness-planning` in the same session, which does not hold once a session ends.

## Invariant

A single-lane feature cannot record Implementation while Orient is open. The stage-order check (`stage_progress.order_problems`) rejects "'Orient' is Pending but the later stage 'Implementation' is Complete".

## Harness change

| File | Change |
|---|---|
| `harness/templates/summary-profiles/single-lane-generator.md` | New first row: `Orient`, role `orchestrator` (the same role as in the sliced lane). |
| `.agents/workflows/single-lane-generator.md` | New "Stage 4 — Orient": invoke `feature-orient` (Single lane section), recorded per platform with the planning entry check `check-stage-artifacts.sh … harness-planning implementation-plan` as its command. A resumed session reruns the read steps without re-recording. Later stages renumbered 5–10; the flow line, rollback table and confirmation point now use the new numbers. |
| `.agents/skills/feature-orient/SKILL.md` | The description covers both lanes. New "Single lane" section: steps 1, 3–6 apply; the slice steps 2 and 7 do not; read `implementation-plan.md` and `test-plan.md` in full; leave the tracker to the workflows; cite plan paths and hashes under `## Context Provenance`. |
| `android/.agents/skills/android-ui-layer/SKILL.md` | "`single-lane-generator` Stage 4" → "`single-lane-generator` Implementation stage", so it names the stage, not its number. |

**Instruction files** approved by the user on 2026-12-04 ("Make the number in order also", replying to the proposal that listed the three files).

**Regression tests:**
- `stage-progress-contract-test.sh`: recording Implementation with Orient open fails `--check` with the Orient order message, and recording Orient clears it. The status-bar count is now 11 rows.
- `agent-delegation-contract-test.sh`: the single-lane roles include `Orient: orchestrator`.
- `gate-failure-stop-contract-test.sh`: Orient comes before Implementation, which comes before Testing.

**Existing workspaces:**
- `.scratch/2026-11-30-sample-tabs` (Complete) would have failed the order check. Its Orient was recorded `N/A — completed before the single-lane Orient stage existed (added 2026-12-04)`, and its summary was re-rendered.
- `.scratch/2026-12-02-home-content` (Planning) was re-rendered and now shows Orient as Pending.
- `.scratch/2026-11-30-onboarding-authentication` (sliced) is unchanged.

## Verification

- Pass: `stage-progress`, `agent-delegation`, `gate-failure-stop`, `role-profile`, `feature-lifecycle`, `single-lane-generator-testing-stage`, `description-routing`, `instruction-change-approval`, `context-index`, `claude-hooks`, `codex-hooks`, `stage-gate-hook`.
- `record-stage.py --check` passes on all three real workspaces; `check-feature-lifecycle.sh` is valid.
- `instruction-budget-contract-test.sh` still fails with the same pre-existing Android L1 count (24,126 bytes against 24,000); this change does not touch L1 files.
- No app source changed, so the app build, unit, coverage and lint gates were not run.

## Routed items

- The Android submodule edit needs its own commit in the Android repo, and then a pointer update here.

## Remaining risk

- `print-context-index.sh` requires `--slice`, so the single-lane Orient reads the whole plan rather than a generated index. That is acceptable because a single-lane plan is one unit of work.
- Single-lane Orient adds one orchestrator stage per feature. Its cost is the reads it asks for, which the Implementation stage needed anyway.
