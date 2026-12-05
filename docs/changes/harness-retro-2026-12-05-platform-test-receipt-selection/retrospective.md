# Retrospective — platformless Test receipt selection

## Incident

During US-2 Update State, `check-slice-passing.py` rejected both platforms with `android source changed since Test was recorded` and the equivalent iOS message. The recorded platform fingerprints still matched the current app source, but a later aggregate Test receipt at `.scratch/2026-12-04-home-recent-previews/evidence/stage-receipts.jsonl` had no platform or source fingerprint and was selected as the newest receipt.

Affected stage: sliced-lane-generator, US-2 Update State.

## Classification and root cause

Classification: `HARNESS_ENVIRONMENT`.

`fresh_test_problem()` selected receipts whose platform was either the requested platform or empty. A platformless aggregate receipt therefore superseded a valid platform-specific Test receipt and appeared stale because it lacked `source_sha256`.

## Invariant

A platform's slice-passing decision uses only the newest complete Test receipt recorded for that exact platform; an aggregate receipt cannot replace or invalidate it.

## Harness change

- `harness/scripts/check-slice-passing.py` now selects receipts with an exact platform match.
- `harness/scripts/tests/slice-passing-contract-test.py` covers a later aggregate receipt and confirms that a platformless receipt alone cannot satisfy the Android requirement.

## Verification

- `python3 harness/scripts/tests/slice-passing-contract-test.py` — PASS, 7 tests.
- `python3 harness/scripts/check-slice-passing.py --platform android .scratch/2026-12-04-home-recent-previews US-2` — PASS: fresh Test evidence, every acceptance row proven, boundary and visual evidence accepted.
- iOS equivalent — PASS.
- `bash harness/scripts/check-feature-lifecycle.sh` — PASS: 4 features, 1 in progress.

No app source changed; app build, coverage, lint, and runtime checks were not relevant to this validator-only repair. Existing app Test and Code Quality evidence remains unchanged.

## Remaining risk

Platformless Test receipts remain useful for aggregate stage progress, but they cannot be used as platform evidence in the strict slice-passing gate.
