---
name: product-documentation
description: Load approved product context, maintain requirement deltas, and reconcile verified delivery with living capability documentation for product exploration, behavior changes, and bug fixes.
---

# Product Documentation

The consumer root owns `docs/product/product.md` (approved scope, roadmap, capability index and lifecycle tracker), `docs/product/requirements/` (delivered behavior), and each change's dated `.scratch/` workspace (approved intent, deltas and evidence). Never write consumer records into the shared harness checkout. Follow `.gitignore` and rule `RETENTION` for records and raw evidence. Product approval does not authorize implementation or lifecycle transitions.

## Read relevant context

- Load the approved product sections relevant to the request: roadmap ID and outcome, platforms, dependencies, constraints and decisions. Follow applicable ADRs under `docs/knowledge/`. Do not load the full tracker for a fast change; the owning workflow decides when to select or transition tracked work.
- Read the full affected living capability files before specifying, fixing or reviewing behavior; trace applicable requirements against scope, source and verification.
- For product exploration, use `harness/templates/product-spec-template.md`. Persist only the approved proposal, with `**Product approval**: Approved — <approver>, <YYYY-MM-DD>`. Preserve stable roadmap IDs and the tracker block; initialize `requirements/README.md` and the empty tracker for a fresh product. The `product-explore` skill owns the approval stop.

## Maintain the change contract

- Use the owning workflow's intent and plan templates. Behavior changes have one `specs/<capability>.md` delta per affected capability (`harness/templates/spec-delta-template.md`). Preserve stable FR/AC IDs; behavior-preserving changes need no delta.
- Rigorous plans link the intent and deltas in `## Product Requirements` and record approval-time SHA-256 hashes where required. Rigorous refactors need intent approval without an artifact hash. Changed approved scope or hashed artifacts need re-approval through the owning workflow.
- Keep planned behavior in the roadmap and change record; living capability files state delivered behavior only. Never treat source presence, partial tests, or relocation as verified delivery.

## Reconcile verified delivery

- Before merging deltas, capture affected prior claims for any required reconciliation. After the owning workflow verifies the complete approved scope, run `python3 harness/scripts/archive-change.py "$CHANGE_DIR"` (or `"$FEATURE_DIR"` for rigorous work) when the workflow calls for it. It merges ADDED/MODIFIED/REMOVED requirements, links the workspace and archives the intent. Leave unverified or pending scope out of living requirements; arrange an approved follow-up if needed. Do not archive per slice before all slices pass.
- If the workflow uses a summary reconciliation table, follow `harness/templates/summary-template.md`: quote an exact concise prior excerpt in `Existing claim reviewed`, then its `Replace`, `Retire`, `Retain` or `Confirm unchanged` disposition, the requirement location and evidence. `Confirm unchanged` needs a reason. The table is a review trail, not a replacement for fixing stale capability text. Fast and standard changes retain evidence in `intent.md` instead of creating a duplicate summary.
- Keep the capability index current. Run `python3 harness/scripts/check-product-docs.py`; add `--summary <summary.md>` when reconciliation is required, and `--change-dir <workspace>` for a rigorous plan's Product Requirements links. Run `bash harness/scripts/check-feature-lifecycle.sh` after tracker edits. The owning workflow controls approvals, archive timing and tracker transitions. Validators prove structure and references; review semantic agreement with approved scope, source and executed evidence.
