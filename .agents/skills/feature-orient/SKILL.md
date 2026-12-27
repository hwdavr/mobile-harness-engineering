---
name: feature-orient
description: Orient to an approved feature's plans, the selected slice, and its stage state.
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
`UX/design-system/README.md`, `UI_contract.md`, and its Pen/reference mappings only when `affects_ui` is
true. The index is derived from the approved contract; it does not replace it.

---

## Execute

This is a gated spec-driven workflow: `intent.md` and the `specs/` deltas in `$FEATURE_DIR` (Specify) and `$FEATURE_DIR/implementation-plan.md` (Slices, Verification Strategy; Plan) are already user-approved; `tasks.md` holds the slice's outcome tasks (not approved). Orient to them — never re-open approved requirements or re-plan the slices. A changed block (its SHA-256 no longer matches the plan) is a blocker that returns to Specify.

Before making any changes or planning code, gather complete session and git context:

1. **Validate and select `FEATURE_DIR` first**: run `bash harness/scripts/check-feature-lifecycle.sh`, then read the Harness Feature Tracker in `docs/product/product.md`. Continue an `In Progress` product workspace, or select the approved `Awaiting implementation approval` product workspace. Stop if validation fails; never infer lifecycle state by scanning directories. Several rows may be `In Progress` at once (tracker lifecycle rules in `docs/product/product.md`): continue only the row this session was given (by the user or `HARNESS_FEATURE_ID`), never another session's. Run each parallel feature in its own worktree, set up with `bash harness/scripts/setup-worktree.sh`.
2. **Select the slice, then generate the context index**: read the selected slice's row in the plan's `## Slices` table, run `bash harness/scripts/print-context-index.sh --platform <android|ios> --feature-dir "$FEATURE_DIR" --slice "$FEATURE_ID"`, and retain its source hashes. Read only the `FR-*` / `AC-*` rows mapped to that slice, the selected user-story section, the slice's Acceptance Coverage rows in the plan's Verification Strategy, and its `## US-n` section in `$FEATURE_DIR/tasks.md`. A legacy workspace (with `feature_list.json`) reads its slice entry and `test-plan.md` instead.
3. **Read `$FEATURE_DIR/review.md`** only when its Evaluation names unresolved findings for the selected slice.
4. **Read active logs**: start with `python3 harness/scripts/record-stage.py "$FEATURE_DIR" --status` and only the selected slice's `## Slice` section of `$FEATURE_DIR/summary.md` (or the previous slice's, when this one has none yet); expand only when it names an unresolved dependency or blocker. Never load the whole summary.
5. **Run recent git history analysis** (`git log -n 5 --oneline`).
6. **Review prior knowledge** in `docs/knowledge/`:
   - Search titles and metadata for the selected feature area, affected components, and required-rule IDs first.
   - Open only matching ADRs, past bugs, and pitfalls; do not preload entire knowledge directories.
   - Record any relevant findings in the summary file's **Knowledge Artifacts** section so they are visible throughout the session.
7. **Select the next task & initialize summary**:
   - Run `python3 harness/scripts/lib/slice_plan.py status "$FEATURE_DIR"` and continue the `in_progress` slice, else take the highest-priority `not_started` one; then resume at its first unchecked task in `tasks.md`. Do not work on multiple slices in parallel. Slice status is derived from stage receipts (the Orient receipt starts it); never edit it.
   - Update the tracker row to `In Progress` and run `bash harness/scripts/check-feature-lifecycle.sh` again before continuing.
   - Add a `## Slice {feature_id}` section to `$FEATURE_DIR/summary.md` (the template's slice
     section; no separate slice file). Its stage rows are generated from receipts; never edit the
     Stage Progress table. Its **Context Provenance** cites the approved `implementation-plan.md`, `tasks.md`, the selected
     slice, and generated index hashes. Do not repeat Rule Applicability, scope, acceptance
     criteria, or slice metadata.
8. **Slice Check**: compare the approved plan with the code as it is now, before building. Write the
   four `### Slice Check` lines of the summary template; each cites a file, criterion, or state, and
   none repeats the plan.
   - **Plan still fits**: did an earlier slice or merge change code or an assumption this slice relies
     on? If the plan no longer fits, stop and amend it.
   - **Edge cases**: read the slice's criteria against the real code paths. A case the criteria already
     decide only needs a test; one that needs new behavior is a product decision, so stop and ask.
   - **Exit readiness**: can every state, device, account, journey, and test result the exit gates need
     be produced here? Name what cannot, and tell the user before building.
   - **Invariants**: which `INV-#` of `intent.md` this slice touches. A conflict stops the slice
     ([Stop and amend](../../workflows/sliced-lane-generator.md#stage-1--orient)).
