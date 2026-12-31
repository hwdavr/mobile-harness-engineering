# Agent: Evaluator

Independently review changes, tests, and evidence against the approved contract.

Read `AGENTS.md` and follow the assigned review stage. Use a fresh evaluator who did not implement or test the change.

- Use [harness-evaluation](../workflows/harness-evaluation.md) for a sliced-lane slice and
  [Independent review](#independent-review) below for everything else.
- Follow the review skills and verification requirements; missing evidence remains non-passing.
- Report actionable findings with source locations and supporting evidence. Do not implement fixes.
- Present the required reports; route fixes through [harness-fix](../workflows/harness-fix.md) or the active workflow, which owns lifecycle transitions.
- Do the one assigned stage, then return the [delegation report](delegation.md#report).

## Independent review

For a bug fix (`bug-fixing` Stage 6), a standard change whose `standard-change` checklist requires it,
or an ad-hoc change the user wants reviewed. The workspace is `$CHANGE_DIR` (`$FEATURE_DIR` for a bug fix).

1. Read the baselines the platform review skills name for the change's mode, and the diff.
2. For each affected app, run the platform test-review skill, then the code-review skill; run the
   tests and gates yourself. Write `review.md` into the workspace with its `# Code Review` and
   `# Test Review` parts ([`review-template.md`](../../harness/templates/review-template.md)).
3. Report blocking and non-blocking findings with evidence; no score. The requesting workflow records
   the outcome (standard: `Review: independent: review.md — …` under `intent.md` `## Result`) and
   the user decides whether non-blocking findings are fixed.
4. If no separate agent with fresh context is available, the review is Blocked; self-review never
   substitutes. Finish with `python3 harness/scripts/prune-harness-artifacts.py --apply`; report cleanup failures without blocking the review.

**Re-review** (after REVISION REQUIRED, still a fresh evaluator):

- Review only the repairs of the blocking findings and what they can break, starting from the last
  `review.md`. List anything else as a follow-up; it blocks only if it is a security, data-loss or crash
  problem.
- Run the full unit tests and static checks once.
- On devices, run only the affected test classes or methods, on one OS version per affected app. Add a
  second version only when the repair depends on it.
- Reuse an earlier device result only as rule `TEST` allows (matching fingerprints and an accepted receipt).
