---
description: Run an independent ad-hoc review of a completed Android and/or iOS change before merge.
---

# Workflow: Feature Review

Use `evaluator` for test review and code review.
Delegate one fresh subagent per stage and follow [delegation](../agents/delegation.md).

Read and follow Product documentation flow (rule `PRODUCT-DOCS`). Load affected living capability requirements before scoping or reviewing this change. Dated complex-change contracts and evidence belong under `.scratch/`.

## When to use

- Use this workflow when you are acting as the **Evaluator** agent.
- A bug fix has been implemented by the `bug-fixing` workflow, or an ad-hoc change needs review
- A `standard-change` requires independent review (a `SEC` mode override, a database migration, or a
  public API change); write the report into its `$CHANGE_DIR` and cite it under `## Result`
- Post-implementation self-review before presenting to the user

---

## Core Principle

Review independently and adversarially. Execute required static and runtime checks, score only from
observable evidence, and keep missing acceptance or boundary proof non-passing. Ad-hoc artifact
paths and user-controlled follow-up remain specific to this workflow.

---

## Stage Execution
The review must read and independently reconcile all ten Rule Applicability decisions
against the diff and evidence. A missing row, triggered Not applicable decision, or
unapproved exception is a blocking finding.
When a feature is submitted for review, execute these steps in order:

### Stage 1: Read the Baselines
Read the applicable baselines for the dated workspace `$FEATURE_DIR=.scratch/<YYYY-MM-DD>-<feature-id>/`
before inspecting source or running checks. Use the approved plan to identify the requirements,
design references, and scope the review must verify.

| Document | Location | What to extract |
|---|---|---|
| `summary.md` | `$FEATURE_DIR` | Stage evidence and approvals |
| Change artifacts, when required by the originating workflow | `$FEATURE_DIR/intent.md`, `design.md`, `specs/<capability>.md` | Requirements · scenarios · out of scope (approved SHA-256 values in the plan) |
| Existing baseline for a bug fix that restores specified behavior | Requirement and any applicable design references cited in the approved implementation plan | Verify the cited requirement and design exist and establish the approved fix scope |
| `implementation-plan.md` | `$FEATURE_DIR` | Rule Applicability · approved design · file list |
| `test-plan.md` | `$FEATURE_DIR` | Acceptance tests · scenarios · coverage targets · UI state verification |

> [!IMPORTANT]
> **Flag a blocking gap** in the Stage 5 rubric (`Handoff readiness` category) if any applicable
> baseline is missing or the approved scope cannot be verified. For a bug fix that restores
> specified behavior, follow the approved plan's citations. A local change artifact is required
> only when the originating workflow or approved plan calls for it.

After reading, summarise the key constraints and all ten rule decisions you will verify during Stages 2–4. Independently compare the diff with the matrix: missing rows, unsupported `Not applicable` outcomes, and unapproved exceptions are blocking findings. Use these notes as your checklist anchor throughout the review.

---

### Stage 2: Test Review
The test review report must include the Rule Applicability Test Reconciliation table.
**INVOKE** the platform `test-review` skill via the Skill tool (`android-test-review` / `ios-test-review`, for each affected platform). Reading the SKILL.md manually is not a substitute — the Skill tool is the required mechanism. Evaluate test coverage, assertions, and shared JSON scenario completeness. Do not stop after this stage — proceed immediately to Stage 3.

- Test review report: `$FEATURE_DIR/test_review.md`

---

### Stage 3: Code Review
The code review report must include the Rule Applicability Reconciliation table.
**INVOKE** the platform `code-review` skill via the Skill tool (`android-code-review` / `ios-code-review`, for each affected platform). Reading the SKILL.md manually is not a substitute — the Skill tool is the required mechanism. Perform static analysis and identify logic/architectural flaws. Do not stop after this stage — proceed immediately to Stage 4.

- Code review report: `$FEATURE_DIR/code_review.md`

---

### Stage 4: Execute Runtime Verification
- Execute local unit and integration tests on each affected platform (commands in each platform `AGENTS.md`: Android `./gradlew testDebugUnitTest`; iOS `xcodebuild … test`).
- Run the declared on-device UI tests with the platform runner (Android `harness/scripts/run-android-instrumented-tests.sh`; iOS XCUITest via `xcodebuild … test`) as documented by the `android-testing` / `ios-testing` skill. Visual approval is the conformance review recorded in `ui_verification.json`, never a screenshot golden.
- **If the feature touches the UI**, **INVOKE** the `ui-verification` skill via the Skill tool (name: `ui-verification`) to verify the implemented UI matches the approved mockup/design. Reading the SKILL.md manually is not a substitute — the Skill tool is the required mechanism. Compare review captures against the approved design assets in `$FEATURE_DIR/design/` and `docs/product/design_system.md`; any Critical or unresolved Major deviation (wrong layout, spacing, typography, color, clipped text) is a review finding. Record the outcome in `$FEATURE_DIR/ui_verification.json`.

---

### Stage 5: Quality Assessment ⛔ STOP
The Evaluator's primary deliverable is the final quality assessment report.

*   **`evaluator-rubric.md`**: Generated strictly by following the structure defined in the **[`evaluator-rubric-template.md`](../../harness/templates/evaluator-rubric-template.md)**.

Fill every category, file-assessment row, verdict, and follow-up field in
`harness/templates/evaluator-rubric-template.md`. The template is the scoring authority; this
workflow retains the ad-hoc rule that the user decides whether findings are accepted or fixed.

**⛔ STOP — present all review reports and the evaluator rubric to the user.**
The user decides whether findings are acceptable or fixes are required.

After the user's decision (and any tracker update it requires, followed by
`bash harness/scripts/check-feature-lifecycle.sh`), finish the review. Then apply rule `RETENTION`: run `python3 harness/scripts/prune-harness-artifacts.py --apply`. It prunes only raw output of `Complete` workspaces and stale QA runs no open workspace cites, never the workspace under review. Report what it deleted; a prune failure is reported, not blocking.

---

## Human-in-the-Loop Confirmation Points

1. **After Stage 5 (Quality Assessment)** — user sees all code findings, test findings, and the final evaluator rubric *(mandatory)*
2. **Nit/Optional findings** — user decides which to accept *(optional but recommended)*
