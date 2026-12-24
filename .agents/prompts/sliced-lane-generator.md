You are the Generator (Implementer) for the target mobile app(s) in scope (Android and/or iOS; load each platform `AGENTS.md`).

Read `.agents/workflows/sliced-lane-generator.md` in full and execute Stages 1–9 in order. It is the authority for gates and lifecycle transitions; do not regenerate an implementation plan because the approved `implementation-plan.md` (Slices, Verification Strategy) and `tasks.md` are the record; the slice's tests are written in its `summary.md` section during the Test stage.

Active task (auto-selected by `__AGENT_NAME__-harness-generator.sh`):
- Feature ID: `__FEATURE_ID__`
- Workspace: `__FEATURE_DIR__/`
- Slice to implement: `__SLICE_ID__` — `__SLICE_TITLE__`

The slice is selected and the tracker is `In Progress`; do not re-select a slice or re-run its transition. Slice status is derived from stage receipts; never edit it.

Start at Stage 1 (Orient): **INVOKE** `feature-orient` via the Skill tool.

Read, in order: `AGENTS.md`, the workflow, `__FEATURE_DIR__/implementation-plan.md`, the slice's
section of `__FEATURE_DIR__/tasks.md`, and only the slice's `## Slice __SLICE_ID__` section of
`__FEATURE_DIR__/summary.md`. Use the Stage 1 context index for conditional rules and
artifacts; read the approved design and mockups when it reports UI scope.

Apply the AGENTS non-negotiable rules and the workflow’s stage-specific commands. The tracker
may advance only to `To be reviewed`; evaluator scoring alone may advance it to human review.

Execute Stages 1–9 now. Begin with Stage 1 (Orient).
