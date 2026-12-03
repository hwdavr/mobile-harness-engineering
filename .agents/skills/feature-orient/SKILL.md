---
name: feature-orient
description: Orient to an approved feature's plans and stage state — the selected slice in the sliced lane, the whole plan in the single lane.
---

# Skill — Feature Orient

Follow rule `PRODUCT-DOCS`. Read affected `docs/product/requirements/<capability>.md` files and update those same files for behavior changes. Keep dated change contracts/evidence in `.scratch/`. New specs include `## Product Requirements` with capability links, changed requirements, and approval-time SHA-256 hashes. Completion reconciles verified behavior or records `Confirmed unchanged` for an already-correct bug contract.

## Purpose

Gather complete session, requirement, and git context, establishing a single source of truth for the active feature scope.

---

## Load

At a new session, load L1: the platform `AGENTS.md` and the platform architecture rule (`android-architecture.md` / `ios-architecture.md` in each affected app) (skip if already loaded this session).
rule `TEST` is auto-loaded as a system rule — do not re-read.

After selecting the slice, run `bash harness/scripts/print-context-index.sh
--platform <android|ios> --feature-dir "$FEATURE_DIR" --slice "$FEATURE_ID"`. Load the exact paths in
`rule_context.files`; do not translate rule IDs into a second hand-maintained list. During the
Test stage load `stage_context.testing`. The index includes the platform security rule when
the approved `SEC` decision is Required or excepted. Load
`docs/product/design_system.md`, `UI_contract.md`, and its Pen/reference mappings only when `affects_ui` is
true. The index is derived from the approved contract; it does not replace it.

---

## Execute

This is a gated spec-driven workflow: `intent.md`, `design.md`, and the `specs/` deltas in `$FEATURE_DIR` (Specify) and `$FEATURE_DIR/implementation-plan.md`, `test-plan.md`, `tasks.md`, and `feature_list.json` (Plan) are already user-approved. Orient to them — never re-open approved requirements or re-plan the slices. A changed block (its SHA-256 no longer matches the plan) is a blocker that returns to Specify.

Before making any changes or planning code, gather complete session and git context:

1. **Validate and select `FEATURE_DIR` first**: run `bash harness/scripts/check-feature-lifecycle.sh`, then read the Harness Feature Tracker in `docs/product/product.md`. Continue an `In Progress` product workspace, or select the approved `Awaiting implementation approval` product workspace. Stop if validation fails; never infer lifecycle state by scanning directories or start a second feature while one is `In Progress`.
2. **Select the slice, then generate the context index**: read the selected slice in `$FEATURE_DIR/feature_list.json`, run `bash harness/scripts/print-context-index.sh --platform <android|ios> --feature-dir "$FEATURE_DIR" --slice "$FEATURE_ID"`, and retain its source hashes. Read only the `FR-*` / `AC-*` rows mapped to that slice, the selected user-story section, and the matching rows in the feature block(s) under `## Planned changes` and the slice's `### US-n` acceptance tests and Spec Coverage Matrix rows in `$FEATURE_DIR/test-plan.md`.
3. **Read `$FEATURE_DIR/evaluator-rubric.md`** only when it names unresolved findings for the selected slice.
4. **Read active logs**: start with `python3 harness/scripts/record-stage.py "$FEATURE_DIR" --status` and the latest `## Slice` section of `$FEATURE_DIR/summary.md` (or session logs); expand only when it names an unresolved dependency or blocker.
5. **Run recent git history analysis** (`git log -n 5 --oneline`).
6. **Review prior knowledge** in `docs/knowledge/`:
   - Search titles and metadata for the selected feature area, affected components, and required-rule IDs first.
   - Open only matching ADRs, past bugs, and pitfalls; do not preload entire knowledge directories.
   - Record any relevant findings in the summary file's **Knowledge Artifacts** section so they are visible throughout the session.
7. **Select the next task & initialize summary**:
   - Review `$FEATURE_DIR/feature_list.json` and select the highest-priority incomplete task (status `not_started`). Do not work on multiple tasks in parallel.
   - Update its status in `$FEATURE_DIR/feature_list.json` to `in_progress`, update the tracker row to `In Progress`, and run `bash harness/scripts/check-feature-lifecycle.sh` again before continuing.
   - Add a `## Slice {feature_id}` section to `$FEATURE_DIR/summary.md` (the template's slice
     section; no separate slice file). Its stage rows are generated from receipts; never edit the
     Stage Progress table. Its **Context Provenance** cites the approved `implementation-plan.md`, `test-plan.md`, `feature_list.json`, selected
     slice, and generated index hashes. Do not repeat Rule Applicability, scope, acceptance
     criteria, or feature-list metadata.

### Single lane

A single-lane feature (no `feature_list.json`) has no slices. Run steps 1, 3, 4, 5, and 6 above;
skip steps 2 and 7. Instead:

- Confirm the plan package: `bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> harness-planning implementation-plan "$FEATURE_DIR"` exits 0 for each affected platform.
- Read `implementation-plan.md` (including `#rule-applicability`) and `test-plan.md` in full, and
  load the conditional rules whose decision is `Required` or an approved exception. Load the design
  system and `UI_contract.md` only when the plan affects UI.
- Do not change the tracker row; the workflows own its transitions.
- Add `## Context Provenance` to `summary.md` citing the approved `implementation-plan.md` and
  `test-plan.md` paths and the SHA-256 hashes the plan records; do not repeat their content.
