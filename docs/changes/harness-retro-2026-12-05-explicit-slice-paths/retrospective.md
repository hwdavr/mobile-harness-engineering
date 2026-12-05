# Retrospective — explicit slice paths blocked by ignore rules

## Incident

While recording the Home US-2 common commit, `commit-slice.py` failed with: `The following paths are ignored by one of your .gitignore files: .scratch`. The common repository intentionally ignores `.scratch/`, which hid the selected plan, stage receipts, and commit manifest.

Affected stage: sliced-lane-generator, US-2 Update State.

## Classification and root cause

Classification: `HARNESS_ENVIRONMENT`.

The commit helper accepted explicit reviewed paths but used ordinary `git add`. Git therefore rejected explicit workspace records when the repository ignore rule matched them.

## Invariant

Every explicitly selected slice path is eligible for the slice commit even when an ignore rule would hide it; no paths outside the explicit list are staged.

## Harness change

- `harness/scripts/commit-slice.py` now force-adds only the explicit path list before checking that those paths have changes.
- `harness/scripts/tests/slice-commit-contract-test.py` creates a repository that ignores `.scratch/`, proves the workspace file is ignored, and verifies the helper commits only that explicit file while preserving unrelated staged changes.

## Verification

- `python3 harness/scripts/tests/slice-commit-contract-test.py` — PASS, 1 contract test.
- The fixture proves unrelated staged `unrelated.txt` remains staged after the slice-only commit.

No application source changed; app builds, coverage, lint, and runtime checks were not relevant to this commit-helper repair.

## Remaining risk

The root `.gitignore` still excludes unselected `.scratch/` files. The helper bypasses ignore rules only for paths explicitly supplied by the caller, preserving the scoped commit boundary.
