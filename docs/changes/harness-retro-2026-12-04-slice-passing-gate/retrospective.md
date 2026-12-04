# Harness Retrospective — Slice Passing Gate (2026-12-04)

## Incident

- **Trigger:** trimming `sliced-lane-generator` for stronger models. Stage 7's Strict Verification Gate
  was a paragraph that listed four checks but no single command, so it was trusted to the agent.
- **Observed evidence:** `.scratch/2026-11-30-onboarding-authentication/feature_list.json` marks
  US-1 and US-2 `passing` (tracker: `To be reviewed`), yet its `evidence` arrays hold successful
  entries for 1 of US-1's 34 acceptance tests (`TC-US-1-13`) and 2 of US-2's
  (`TC-US-2-01`, `TC-US-2-15`). The new gate reports, per platform:
  `FAIL: TC-US-1-01 has no successful evidence in feature_list.json` and
  `android source changed since Test was recorded at 2026-12-02T13:22:57+08:00`.
- **Affected stage:** sliced-lane Stage 7 — Update State.

## Classification

`HARNESS_ENVIRONMENT`. Every check the gate named existed, but nothing ran them together before a
slice became `passing`, so the prose gate could be skipped without any command failing.

## Invariant

A slice may be set to `passing` only when its Test receipt was recorded on the app's current
`source_sha256` and the traceability (`--evaluate`), platform-evidence, and — for its owner —
visual-evidence checkers all exit 0.

## Harness change

| Layer | Change |
|---|---|
| Gate script | New `harness/scripts/check-slice-passing.py --platform <p> <workspace> <slice>`: Test freshness from stage receipts, then the three existing checkers; every check runs, all failures listed. |
| Workflow | `sliced-lane-generator.md` Stage 7: the Strict Verification Gate paragraph is one line naming the script, plus the 3-retry limit (user-approved trim, 2026-12-04). |
| CI gate | `.agents/gates/ci-checks.md` § Evidence receipts runs the new contract test. |
| Regression test | New `harness/scripts/tests/slice-passing-contract-test.py` (6 cases): pass; visual owner runs the conformance check; source change after Test fails; another slice's Test receipt does not count; failing checkers are all listed; unknown slice exits 2. |

## Verification

| Command | Result |
|---|---|
| `python3 harness/scripts/tests/slice-passing-contract-test.py` | OK (6 tests) |
| Same test with the freshness check disabled | FAILED (1) — the test catches it |
| `check-slice-passing.py` on `onboarding-authentication` US-1, android and ios | exit 1, failures listed above |
| Lane, routing, delegation, lifecycle, and product-docs contract tests | all exit 0 |
| `bash harness/scripts/check-feature-lifecycle.sh`; `git diff --check` | exit 0 |

No app source changed, so app build, lint, and coverage gates were not relevant.

## Routed items

- `onboarding-authentication` is `To be reviewed` without per-Test-ID evidence. Not changed here;
  its evaluator review (`harness-evaluation`) or a re-run of Stage 7 must resolve it.
- `harness-fix.md` has its own evidence-reuse steps; aligning it with this gate needs separate
  instruction-file approval.

## Remaining risk

- The gate trusts `feature_list.json` evidence entries written by the agent; it proves each entry's
  command is scoped to the right suite and exited 0, not that the run happened.
- Nothing runs the gate automatically yet; an agent can still edit `status` without it.
