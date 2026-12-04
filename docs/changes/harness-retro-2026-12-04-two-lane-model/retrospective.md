# Harness Retro — Two-lane model, PR (b): retire the single lane for features

**Date**: 2026-12-04 · **Branch**: `harness/quick-change-risk-lane` · **Proposal**:
[`harness-2026-12-04-two-lane-model/proposal.md`](../harness-2026-12-04-two-lane-model/proposal.md) (approved)

## Incident

The harness had three ways to deliver a feature: quick change, the single lane, and the sliced lane.
The single lane overlapped both. A low-risk feature now fits quick change (PR (a) added the `screen`
kind), and a riskier feature is just as well served by a one-slice sliced package. The single lane
cost about 180k tokens of instruction context per feature, against about 30k for quick change.

## Classification

`WORKFLOW_GAP`: the lane choice in `feature-specification` was based on story count, not risk.

## Invariant

Every feature that goes through `harness-planning` is a sliced-lane package with one or more user
stories. `**Lane**: single` is allowed only in a single-change plan: a bug fix (`**Type**: bugfix`
or a `-fix-` workspace) or an API contract update (`**Type**: api`). The analyze gate
(`check-spec-plan-consistency.py`) enforces this.

## Harness change

- **Workflows and skills**:
  - `harness-planning`: a one-story feature gets one approval after Stage 3; two or more stories keep three approvals. The handoff always goes to `sliced-lane-generator`.
  - `feature-specification`: always write `## User Scenarios`. A change that does not split has one story, `US-1`.
  - `implementation-plan`: "Single lane" is now "single-change plan (bug fix, API update)".
  - `feature-orient`: dropped its Single-lane section.
  - `harness-router` and `AGENTS.md`: routing rows updated.
  - `feature-review`: scoped to bug fixes and ad-hoc changes.
  - `quick-change`, `bug-fixing`, `planner`, `evaluator`, `artifact-retention`, `testing-runtime-evidence`: wording only.
  - `single-lane-generator.md`: deleted.
- **App repos** (android, ios): skills, `ios/.agents/gates/ci-checks.md`, and adapter comments now say "single-change plan". The `single_lane_*` adapter functions stay, because bug-fix plans use them.
- **Scripts**:
  - `check-spec-plan-consistency.py`: rejects `Lane: single` on a feature and accepts a sliced lane with one story.
  - `lib/stage_progress.py`: a feature without `feature_list.json` shows only the planning rows.
  - `check-stage-artifacts.sh`: `api-contract-update testing|ui-verification` is now its own case; the `single-lane-generator` cases are gone.
  - `harness-generator-common.sh`, `check-feature-lifecycle.sh`, `lib/harness_platform.py`: wording.
- **Templates**: the single-lane profile is deleted. The plan, test-plan, summary, tasks, nav-journey, sliced, and harness-planning templates and profile have new wording. The `docs/product/product.md` lifecycle rule now covers single-change workspaces.
- **Regression tests**:
  - `spec-plan-consistency`: a feature declaring the single lane fails, with or without `**Type**: feature`. A one-slice feature passes. Bug-fix and API single-change plans pass.
  - `stage-progress`: a feature shows planning rows only.
  - `single-lane-generator-testing-stage` is renamed to `api-contract-update-testing-stage`, which keeps the Testing gate covered.
  - The `agent-delegation`, `stage-artifacts-lanes` (both apps), `rule-applicability`, `stage-gate-hook`, and `ime-state-boundary` (both apps) fixtures now use bug-fix or API workspaces, or the sliced lane.
  - `run-evals`: its fixture was re-rendered (stages 1/4).

## Verification

- `bash harness/scripts/tests/<each>-contract-test.sh` and `python3 harness/scripts/tests/<each>-contract-test.py`: all pass.
- `bash harness/scripts/tests/run-platform-gate-tests.sh`: everything passes except android `journey-registry-contract-test.sh`. That test needs a built APK (`output-metadata.json`) and runs none of the files this change touches.
- `bash harness/scripts/check-feature-lifecycle.sh`: pass. `git diff --check`: clean.

## Routed / not changed

- `sliced-lane-generator.md` still describes itself as a "complex" feature slice. It was not on the approved file list, so it is unchanged; a one-word description fix needs its own approval.
- `check-single-lane-traceability.py` and `single-lane-cross-platform-contract-test.py` keep their names, because bug-fix plans still use them.
- PR (a) had pushed the android L1 instruction budget 147 bytes over its limit. Shorter `AGENTS.md` routing rows bring it back under.

## Remaining risk

A legacy single-lane feature that is still active would fail the analyze gate and need a re-plan as
one slice. None is in flight: `sample-tabs` is Complete, and active rows are the only ones checked.

## Follow-up — harness-router is the only lane chooser

**Incident**: the user noted that `quick-change.md` spent much of its text on choosing a lane, while
`harness-router` should be the entry point. Lane criteria were repeated in the router (two tables),
`quick-change.md` (low-risk screen definition, entry check), `AGENTS.md`, `harness-planning.md`,
`feature-specification`, `context-management`, `design-to-ui`, and `android-ui-layer`; quick change
even said "Do not load the router scope check".

**Classification**: `WORKFLOW_GAP` (duplicate ownership of one decision).

**Invariant**: a lane is chosen only in `harness-router` § Choose the lane; every other file links to
it, and quick change only re-checks the choice and its kind's limits.

**Changes** (approved by the user, 2026-12-04):
- `harness-router`: new `## Choose the lane` — device-reproduced defects → `bug-fixing`; any risk
  trigger → Feature Delivery; otherwise `quick-change` with one kind; it owns the low-risk new screen
  definition and the current-state check for UI requests. Both route tables point to it.
- `quick-change.md`: entered from the router; low-risk screen definition and the both-apps rule moved
  to the router; the entry check's first item is "the router's choice still holds"; any failure
  returns to the router. Kinds table, record, stages, and gates unchanged.
- `AGENTS.md`: one row "Feature, enhancement, or UI change (lane chosen by risk) → harness-router".
- `harness-planning.md`, `feature-specification`, `context-management` (also drops the nonexistent
  `workflows/api-contract-update.md` route), `design-to-ui`, `android-ui-layer`: point to the router.
- `description-routing-contract-test.sh`: asserts the router owns the section, quick change no longer
  defines the low-risk screen or skips the router, and no file restates the quick-change entry check
  as a routing criterion. Checked against HEAD: the old wording matches the forbidden patterns.

**Unchanged**: `quick-change-intent-template.md` `## Entry Check` and `check-quick-change.sh` — the
record of the decision, not the decision.

**Verification**: 80 contract tests, 79 pass; android `journey-registry-contract-test.sh` needs a
built APK (unrelated). `check-feature-lifecycle.sh` valid; `git diff --check` clean.

**Remaining risk**: `description-routing-contract-test.sh` line 106 checks
`.agents/skills/android-ui-layer/SKILL.md`, which does not exist (the skill lives under `android/`),
so that `direct lane` check passes vacuously; pre-existing, left for a separate fix.
