---
description: Resolve evaluator findings for a complex feature whose evaluation verdict is Revise or Block.
---

# Workflow: Harness Fix

Entered from [`harness-router`](../skills/harness-router/SKILL.md) when the feature's tracker row is
`To be fixed`, which [`harness-evaluation`](harness-evaluation.md) sets on a `Revise` or `Block`
verdict. It defines **what** must be true before the fix pass is complete, not the order in which the
agent gets there. One `implementer` agent may fix, test, and debug; it may hand work to a `tester`
subagent when that helps, and it is never blocked because a subagent mechanism is unavailable.

**Scope**: the blocking findings in `$FEATURE_DIR/review.md` (a legacy workspace keeps
`evaluator-rubric.md`, `code_review_<id>.md`, and `test_review_<id>.md`) — numbered Required
Findings, `REVISION REQUIRED` or `FAIL` rows, and failed hard-gate items. `## Optional Findings` stay
with the user for human review. Add no new scope; do not select a slice, change slice state, re-plan,
or run the [`sliced-lane-generator`](sliced-lane-generator.md) stages.

Load once: root `AGENTS.md`, each affected platform `AGENTS.md`, rules `ARCH` and `TEST`,
`review.md`, each slice's `### Tests` and `### Test Evidence` in `summary.md`, and the plan's Platform
Capability Matrix when the feature is platform-bound. Follow rule `PRODUCT-DOCS`. The platform
`*-implementation` and `*-testing` skills are capabilities to use when they fit; when the runtime has
no skill tool, read the `SKILL.md` and apply it.

## Definition of done

The fix pass is complete only when every item holds on every affected platform. Each item is met by
executed evidence recorded under `summary.md` `## Fix Pass`; a confidence statement or an unexecuted
plan meets nothing.

1. **Findings**: each blocking finding has a root-cause fix and an in-report status, indented under
   the Code Review finding and in the Test Review `## Fix Status Overlay`:
   `> **Fix Status:** Fixed ✅ — <change> (commit <sha>; verified: <command>, exit 0; YYYY-MM-DD)`,
   `Unresolved ⚠️ — <last error, reason>`, or `Won't fix — <reason>` only for a documented false
   positive the user approved. The Code Review `## Verdict` carries
   `> **Fix Pass:** <n>/<m> findings fixed; <k> unresolved (YYYY-MM-DD).` and the Test Review a
   `## Fix Pass Summary`. A finding is resolved only when its report status matches `## Fix Pass`.
2. **Regression**: a behavior defect gets a test at the lowest layer that shows it, run as `RED:`
   before the fix and `GREEN:` after it. Rule `IMPL`: no stubs, TODOs, or no-op branches.
3. **Acceptance**: `bash harness/scripts/check-acceptance-test-traceability.sh --platform <app> "$FEATURE_DIR" --evaluate`
   exits 0, and every slice's acceptance command still passes. Reuse a result only when
   `bash harness/scripts/check-evidence-receipt.sh <receipt.json> --source <hash> --build-config <hash> --command <hash> --runtime <hash>`
   validates it; otherwise rerun it. All slices remain `passing`.
4. **Gates**: from each app root, `bash harness/scripts/check-full-source-rules.sh` on the full tree
   and the platform build, unit-test, lint, and coverage commands in its `AGENTS.md` (coverage ≥ 80%
   overall; ≥ 90% for ViewModel and use case). No suppressions, baselines, or rule exclusions.
5. **Runtime evidence**: a platform-bound feature passes
   `bash harness/scripts/check-platform-evidence.sh --platform <app> "$FEATURE_DIR" --evaluate`. A fix
   that changes appearance reruns `ui-verification` for the affected states with the user's approval
   and passes `bash harness/scripts/check-visual-evidence-contract.sh --platform <app> "$FEATURE_DIR" --evaluate`.
   A missing device, runtime, or capture is Blocked, never passed.
6. **Rules**: Reconcile all Rule Applicability rows again. A rule newly triggered by a fix is recorded
   in the specification and in both review parts.
7. **Product docs**: the [Product Requirements Reconciliation](#product-requirements-reconciliation)
   below passes.

Close: commit the fix; `bash harness/scripts/check-evaluation-fix-contract.sh --platform <app> "$FEATURE_DIR" --fix`
exits 0 for each affected app; move the tracker row in `docs/product/product.md` from `To be fixed` to
`To be human reviewed`, with today's date and the note "Fix pass applied; <n>/<m> findings fixed.";
run `bash harness/scripts/check-feature-lifecycle.sh`. Show the user the updated `review.md` and
`## Fix Pass`.

## Failures and escalation

- A failing check: find the root cause, repair it within scope, and rerun that check and every check
  the repair affects. Nothing restarts. A failing required gate keeps the fix pass incomplete.
- Stop and report to the user when the same check still fails after three repair attempts, a finding
  needs a change of agreed behavior or scope, or a required device, service, or tool is unavailable.
  Mark the finding `Unresolved ⚠️` in the report and in `## Fix Pass`; the user decides whether to
  accept the residual risk or require another fix pass. A harness defect goes to
  `harness-retrospective`.

## Product Requirements Reconciliation

Before closing this change, read each affected capability file in full and reconcile its existing claims in place against the delivered behavior and verification. Replace or retire stale statements instead of appending a dated proposal beside them. Preserve unverified scope and pending review. Record each affected prior claim in the summary's `## Product Requirement Reconciliation` table with columns `Capability file`, `Existing claim reviewed`, `Disposition` (`Replace`, `Retire`, `Retain`, or `Confirm unchanged`), `Current requirement location or retired status`, and `Evidence / qualification`. Quote an exact, concise prior excerpt; the checker rejects a replaced/retired excerpt that remains or a retained/unchanged excerpt that is absent. For an already-correct bug contract, use `Confirm unchanged` and explain why. Run `python3 harness/scripts/check-product-docs.py --summary "$FEATURE_DIR/summary.md"` and the lifecycle validator; for new change specs also use `--change-dir <active-workspace>`. Relocation never renews approvals or runtime evidence.

```text
Status: harness-fix · <item and result>
Done: <evidence>
Next: <user or agent> — <one action, or none>
```
