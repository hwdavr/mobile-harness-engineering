---
name: product-docs-start
description: Read approved product context and set up a change's requirement deltas before routing, specifying, planning or fixing. Not for closing a change.
---

# Product Docs: Start

The consumer root owns `docs/product/product.md` (approved scope, roadmap, capability index and lifecycle tracker), `docs/product/requirements/` (delivered behavior), and each change's dated `.scratch/` workspace (approved intent, deltas and evidence). Never write consumer records into the shared harness checkout. Follow `.gitignore` and rule `TEST` for records and raw evidence. Product approval does not authorize implementation or lifecycle transitions.

## Read relevant context

- Load the approved product sections relevant to the request: roadmap ID and outcome, platforms, dependencies, constraints and decisions. Follow applicable ADRs under `docs/knowledge/`. Do not load the full tracker for a fast change; the owning workflow decides when to select or transition tracked work.
- Read the full affected living capability files before specifying, fixing or reviewing behavior; trace applicable requirements against scope, source and verification.
- For product exploration, use `harness/templates/product-spec-template.md`. Persist only the approved proposal, with `**Product approval**: Approved — <approver>, <YYYY-MM-DD>`. Preserve stable roadmap IDs and the tracker block; initialize `requirements/README.md` and the empty tracker for a fresh product. The `product-explore` skill owns the approval stop.

## Maintain the change contract

- Use the owning workflow's intent and plan templates. Behavior changes have one `specs/<capability>.md` delta per affected capability (`harness/templates/spec-delta-template.md`). Preserve stable FR/AC IDs; behavior-preserving changes need no delta.
- Rigorous plans link the intent and deltas in `## Product Requirements` and record approval-time SHA-256 hashes where required. Rigorous refactors need intent approval without an artifact hash. Changed approved scope or hashed artifacts need re-approval through the owning workflow.
- Keep planned behavior in the roadmap and change record; living capability files state delivered behavior only. Never treat source presence, partial tests, or relocation as verified delivery.
