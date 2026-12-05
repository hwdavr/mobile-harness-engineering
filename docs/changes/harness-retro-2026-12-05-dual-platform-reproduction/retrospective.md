# Retrospective — Multi-platform bug reproduction gate

## Incident

While reproducing the Home preview defects on Android and iOS, the bug-reproduction stage gate accepted only one generic test file in the shared `test-plan.md`. The Android gate therefore resolved the iOS path under the Android app root and failed. After a first-platform receipt was recorded, the second gate also rejected the generated summary because its generic gate note replaced the RED wording.

Raw failure output: `.scratch/2026-12-05-fix-home-preview-rendering/evidence/reproduction-gate-multi-platform-failure.log`.

## Classification and root cause

- **Primary classification**: `WORKFLOW_GAP`.
- **Root cause**: the bug test-plan fragment and `require_bug_reproduction_evidence` modeled one test path/result, despite bug-fix work spanning Android and iOS. The gate then redundantly required RED text in a generated summary note even though it had already validated a `FAILED`/`RED` result in the test plan.

## Invariant

One shared bug-fix plan must let each affected platform gate select and validate its own reproduction test; a completed first-platform receipt must not invalidate the other platform's RED evidence.

## Harness changes

- `harness/scripts/check-stage-artifacts.sh`: select platform-suffixed `File`, `Test name`, and `Run result` fields, with the prior unsuffixed format kept for single-platform fixes. The generated summary check now requires a completed Bug Reproduction row; RED/FAILED remains mandatory in the selected test-plan result.
- `harness/templates/test-plan-fragments/bug.md`: documents the single-platform and multi-platform reproduction field formats.
- `harness/scripts/tests/platform/android/bug-reproduction-stage-contract-test.sh`: verifies Android selection and then the iOS gate after the first gate has replaced the summary note; it also rejects a Pending reproduction row.
- `harness/scripts/tests/platform/ios/bug-reproduction-stage-contract-test.sh`: verifies platform-specific iOS selection.

The shared gate now selects the platform-specific evidence when it finds a label such as `File (ios):`; the Android contract test exercises a complete Android → iOS gate sequence.

## Verification

- `bash harness/scripts/tests/platform/android/bug-reproduction-stage-contract-test.sh` — PASS.
- `bash harness/scripts/tests/platform/ios/bug-reproduction-stage-contract-test.sh` — PASS.
- `bash -n harness/scripts/check-stage-artifacts.sh harness/scripts/tests/platform/android/bug-reproduction-stage-contract-test.sh harness/scripts/tests/platform/ios/bug-reproduction-stage-contract-test.sh` — PASS.
- `bash harness/scripts/check-stage-artifacts.sh --platform android bug-fixing bug-reproduction .scratch/2026-12-05-fix-home-preview-rendering` — PASS.
- `bash harness/scripts/check-stage-artifacts.sh --platform ios bug-fixing bug-reproduction .scratch/2026-12-05-fix-home-preview-rendering` — PASS.
- `bash harness/scripts/check-feature-lifecycle.sh` — PASS.
- `git diff --check` on the changed harness files — PASS.
- No production app source changed while repairing this workflow gap. The Home rendering defect remains in the application bug-fix plan pending user approval.

## Routed item and remaining risk

The Android and iOS application defects remain in `.scratch/2026-12-05-fix-home-preview-rendering/implementation-plan.md` and require the normal Fix Plan approval before implementation. Required real-runtime checks remain planned and must fail loudly if their devices or simulators are unavailable.
