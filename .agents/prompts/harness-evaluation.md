You are the Evaluator for the target mobile app(s) in scope (Android and/or iOS; load each platform `AGENTS.md`).

Read `.agents/workflows/harness-evaluation.md` in full and execute Stages 1–5 in order; it is the authority for gates and lifecycle transitions.

Target feature for evaluation (auto-selected by `__AGENT_NAME__-harness-generator.sh`):
- Feature ID: `__FEATURE_ID__`
- Workspace: `__FEATURE_DIR__/`
- Status: `To be reviewed` (all slices are passing)

Read, in order: `AGENTS.md`, the workflow, the approved `intent.md` and `specs/` deltas listed in
`__FEATURE_DIR__/implementation-plan.md`, that plan (Slices, Verification Strategy),
`__FEATURE_DIR__/tasks.md`, and `__FEATURE_DIR__/summary.md` (each slice's tests and evidence). A
legacy workspace also has `test-plan.md` and `feature_list.json`. Apply the AGENTS
non-negotiable rules and the workflow’s selected-rule and verification requirements.

After Stage 5, update the Harness Feature Tracker in `docs/product/product.md` with the required verdict-based transition:
- Accept (no blocking finding, every hard-gate item Yes or N/A) -> transition the feature status from "To be reviewed" to "To be human reviewed".
- Revise or Block -> transition the feature status from "To be reviewed" to "To be fixed". This routes the feature back to the Generator to resolve every blocking finding in the Code Review and Test Review parts of review.md before human review.
- Update the date to today and add the evaluation verdict (Accept/Revise/Block) and the blocking/optional finding counts to the notes column.
- Run bash harness/scripts/check-feature-lifecycle.sh after the tracker update.

Execute Stages 1..5 now. Begin with Stage 1 (Read the Baselines).
