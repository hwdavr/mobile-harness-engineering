---
name: product-docs-close
description: Reconcile verified delivery with the living requirements, archive the change and run the product document checks. Not for planning.
---

# Product Docs: Close

Run from the consumer root after verification. Read each affected `docs/product/requirements/<capability>.md` in full first. Never write consumer records into the shared harness checkout.

- Before merging deltas, capture affected prior claims for any required reconciliation. After the owning workflow verifies the complete approved scope, run `python3 harness/scripts/archive-change.py "$CHANGE_DIR"` (or `"$FEATURE_DIR"` for rigorous work) when the workflow calls for it. It merges ADDED/MODIFIED/REMOVED requirements, links the workspace and archives the intent. Leave unverified or pending scope out of living requirements; arrange an approved follow-up if needed. Do not archive per slice before all slices pass.
- If the workflow uses a summary reconciliation table, follow `harness/templates/summary-template.md`: quote an exact concise prior excerpt in `Existing claim reviewed`, then its `Replace`, `Retire`, `Retain` or `Confirm unchanged` disposition, the requirement location and evidence. `Confirm unchanged` needs a reason. The table is a review trail, not a replacement for fixing stale capability text. Fast and standard changes retain evidence in `intent.md` instead of creating a duplicate summary.
- Keep the capability index current. Run `python3 harness/scripts/check-product-docs.py`; add `--summary <summary.md>` when reconciliation is required, and `--change-dir <workspace>` for a rigorous plan's Product Requirements links. Run `bash harness/scripts/check-feature-lifecycle.sh` after tracker edits. The owning workflow controls approvals, archive timing and tracker transitions. Validators prove structure and references; review semantic agreement with approved scope, source and executed evidence.
