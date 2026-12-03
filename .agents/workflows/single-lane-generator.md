---
description: Implement and verify an approved single-lane feature — orient, implementation, testing, UI verification, code quality, product docs, and install.
---

# Workflow: Single-Lane Generator

The orchestrator (the main session) runs this workflow. The Role column of the
[stage profile](../../harness/templates/summary-profiles/single-lane-generator.md) names who runs each
stage: the orchestrator for Orient, a fresh `implementer` for Implementation and Code Quality Fix, a fresh `tester` for Testing
and UI Verification, and the orchestrator for the rest. An `evaluator` reviews the result through
[feature-review](feature-review.md).
Delegate one fresh subagent per stage and follow [delegation](../agents/delegation.md).

Read and follow Product documentation flow (rule `PRODUCT-DOCS`).

## When to use

A single-lane feature (no user stories) whose plan package passed
[`harness-planning`](harness-planning.md) Stage 3:
`check-stage-artifacts.sh --platform <android|ios> harness-planning implementation-plan "$FEATURE_DIR"` exits 0. Sliced-lane
features use [`sliced-lane-generator`](sliced-lane-generator.md) instead.

Stages continue the numbering of `harness-planning` (Stages 1–3). `summary.md`'s Stage Progress
table is generated from receipts with the
[`single-lane-generator` stage profile](../../harness/templates/summary-profiles/single-lane-generator.md)
rows below the planning rows; never edit it. A stage gate records its stage when it passes; record
every other stage with `python3 harness/scripts/record-stage.py "$FEATURE_DIR" --stage "<Stage>"
--platform <android|ios> -- <verifying command>` (recorded only on exit 0), or `--evidence <path>`,
`--na "<reason>"`, `--blocked "<reason>"`. Write each stage's evidence lines in `summary.md`.

```text
Orient → Implementation → Testing → [UI Verification ↩] → Code Quality → Product Docs → Install
```

---

### Stage 4 — Orient

**INVOKE** `feature-orient` (its Single lane section): validate the lifecycle, confirm the approved
plan package, read `implementation-plan.md` and `test-plan.md`, and check stage status, recent
commits, and matching knowledge. Gate: record per platform with
`python3 harness/scripts/record-stage.py "$FEATURE_DIR" --stage Orient --platform <android|ios> --
bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> harness-planning implementation-plan "$FEATURE_DIR"`.
On failure record `--stage Orient --blocked "<reason>"`.

**Resuming:** a later session on the same feature runs the skill's read steps again before the first
open stage; it does not re-record Orient.

### Stage 5 — Implementation

**INVOKE** the platform `implementation` skill (`android-implementation` / `ios-implementation`). Implement the approved plan before testing; reuse the
registered components named in UI State Stages.
Gate: each affected app builds (`./gradlew assembleDebug` / `xcodebuild … build`) and all layer rules hold.
Record `--stage Implementation` per platform with the build as its command.

### Stage 6 — Testing

Select maintained regression tests for the approved change; a temporary WireMock journey runs
separately through `exploratory-qa` / `agent-device`. **INVOKE** the platform `testing` skill (`android-testing` / `ios-testing`); complete the
planned tests and verify them GREEN (no separate RED stage).

Gate: every selected test passes with a non-zero executed count; required instrumented boundaries
pass on the declared runtime. Record commands and counts in `summary.md`, then run
`check-stage-artifacts.sh --platform <android|ios> single-lane-generator testing "$FEATURE_DIR"` (records Testing),
`bash harness/scripts/check-journey-registry.sh --platform <android|ios> --validate`, and `--run-one <journey-id>` for each
affected registered journey. Rich-text appearance claims run
`bash harness/scripts/check-rendered-output-contract.sh --platform <android|ios>` for the named span-style test.
A failure caused by production code goes through the
[Test-fix loop](../agents/delegation.md#test-fix-loop).

### Stage 7 — UI Verification ↩ *(UI scope; otherwise record N/A)*

**INVOKE** `ui-verification`. For each `UI_contract.md` state: render the review capture at its
Viewport, run the structural check, present the capture beside the approved design, and record the
user's decision in `$FEATURE_DIR/ui_verification.json`. Changes requested → fix through the
[Test-fix loop](../agents/delegation.md#test-fix-loop) and repeat; after 3 loops stop and surface the differences. No screenshot golden is recorded or compared.
Gate: `check-stage-artifacts.sh --platform <android|ios> single-lane-generator ui-verification "$FEATURE_DIR"`.

### Stage 8 — Code Quality Fix

Recording UI Verification triggers this gate per platform (agent hook; see
`harness/scripts/lib/stage_gates.py`). When it records `Code Quality Fix` for every affected platform,
the stage is done: spawn no implementer. Otherwise **INVOKE** `code-quality-fix`. Gate: each affected
platform's format/static-analysis/lint commands (Android `ktlintCheck`, `detekt`, `lintDebug`; iOS
`swiftlint`) and all custom check scripts (including the UI-framework "Registered design-system
components" rule) exit 0. Record per platform with `python3 harness/scripts/run-stage-gate.py
"$FEATURE_DIR" --stage "Code Quality Fix" --platform <android|ios>`.

### Stage 9 — Product Document Update

Archive the change: merge its `specs/` deltas into the living capability files.

```bash
python3 harness/scripts/archive-change.py "$FEATURE_DIR" --dry-run   # review the merge
python3 harness/scripts/archive-change.py "$FEATURE_DIR"
```

It appends ADDED requirements, replaces MODIFIED ones in place, deletes REMOVED ones, and sets
`intent.md` to `Archived`. Archive only delivered, verified scope. Add a newly created capability
to the product index; otherwise update the index only where its summary is stale.

In `summary.md` add `## Product Requirement Reconciliation` with columns `Capability file`,
`Existing claim reviewed`, `Disposition` (`Replace`, `Retire`, `Retain`, `Confirm unchanged`),
`Current requirement location or retired status`, and `Evidence / qualification`.

```bash
python3 harness/scripts/check-product-docs.py --change-dir "$FEATURE_DIR" --summary "$FEATURE_DIR/summary.md"
bash harness/scripts/check-feature-lifecycle.sh
```

Record `--stage "Product Document Update"` with the `check-product-docs.py` command above as its
command. Set the tracker row to `Complete` only after these pass. Then apply rule `RETENTION` with
`python3 harness/scripts/prune-harness-artifacts.py --apply`; record the results its logs backed in `summary.md` before that.
A prune failure is reported, not blocking.

### Stage 10 — Install App To Device

When the feature affects UI, needs on-device/platform verification, or the user asks: install on
each affected platform (Android `./gradlew installDebug` on every connected device; iOS
`xcrun simctl install booted <App.app>`); record `--stage "Install App To Device"` per platform with
the install as its command, and device IDs in `summary.md`. Otherwise record `--na` with a
feature-specific reason. Failure or no connected device is `--blocked`.

---

## Rollback routes

| Failure | Return to |
|---|---|
| Behavior, scope, data, navigation, or state-inventory change | `harness-planning` Stage 1 (re-approval; the artifact hashes change) |
| Visual design feedback | `harness-planning` Stage 2 |
| Plan-only feedback or analyze inconsistency | `harness-planning` Stage 3 |
| Compilation error | Stage 5 |
| Conformance review changes requested or structural check fails | Stage 7 (fix in Stage 5) |
| Selected test, CI suite, or coverage failure | Stage 6 (fix the implementation if needed) |
| Quality check violation | Stage 8 (root cause; no suppressions) |
| Install failure or no device | Stage 10 |

## Human-in-the-loop confirmation points

1. The per-state conformance review in Stage 7.
