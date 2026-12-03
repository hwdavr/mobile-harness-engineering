# Harness Retrospective — Generator coverage gate and sliced-lane workflow cleanup

**Date**: 2026-12-03 · **Branch**: `harness/generator-coverage-gate` · **Approved by**: user, 2026-12-03
(file-scoped: `.agents/workflows/sliced-lane-generator.md`; option "drop 90%")

## Incident

A review of `single-lane-generator` and `sliced-lane-generator` found that the in-progress move of
`Code Quality Fix` to the harness-run gate (`harness/scripts/lib/stage_gates.py`, recorded by the
post-shell hook, after which the workflows say "spawn no implementer") dropped the coverage check.
`gate_commands()` ran only lint and `check-full-source-rules.sh`, while the `code-quality-fix` skill
also runs `check-coverage.sh`. A slice could record `Code Quality Fix` with coverage never measured.

`sliced-lane-generator.md` Stage 5 also required "ViewModel & Use Case **≥ 90%**", which no gate passes
to `check-coverage.sh --min-file`.

## Classification

`HARNESS_ENVIRONMENT` — a harness-run gate recorded a stage without running a check the stage defines.

## Invariant

`Code Quality Fix` is recorded complete only when lint, the full source-rule bundle, **and** the app's
coverage gate (`check-coverage.sh`, 80% overall) all exit 0 on the current source.

## Harness change

- `harness/scripts/lib/stage_gates.py` — `gate_commands()` adds, for `Code Quality Fix`:
  Android `./gradlew koverLog :app:koverXmlReportDebug` then
  `check-coverage.sh app/build/reports/kover/reportDebug.xml`; iOS a fresh
  `xcodebuild … test -enableCodeCoverage YES -resultBundlePath Build/stage-gate-coverage.xcresult`
  then `check-coverage.sh` on that bundle. These mirror the `code-quality-fix` skill.
- `harness/scripts/tests/stage-gate-hook-contract-test.py` — the fixture stubs `check-coverage.sh`;
  expected gate calls include the coverage commands; new
  `test_coverage_below_threshold_fails_code_quality` asserts a failing coverage check records nothing.
- `.agents/workflows/sliced-lane-generator.md` — rewritten in the single-lane format (2,594 → 1,575
  words): one stage-recording section, the reconciliation section merged into Stage 7, narration and
  the five repeated "Reading the SKILL.md manually…" lines removed (AGENTS.md owns that rule), the 90%
  claim dropped, Stage 5 points to the Stage 6 coverage gate, and title fixed. Every gate command,
  the Strict Verification Gate, and the platform-boundary, visual, and rendered-output rules are kept.
- `harness/templates/summary-profiles/sliced-lane-generator.md` — heading renamed from
  "Complex Feature Generator" to "Sliced-Lane Generator".

## Verification

| Command | Result |
|---|---|
| `python3 harness/scripts/tests/stage-gate-hook-contract-test.py` | exit 0 — `Ran 9 tests … OK` |
| `bash harness/scripts/tests/gate-failure-stop-contract-test.sh` | exit 0 |
| `bash harness/scripts/tests/description-routing-contract-test.sh` | exit 0 |
| `bash harness/scripts/tests/agent-routing-contract-test.sh` | exit 0 (run outside the agent sandbox; its `mktemp` is blocked inside it) |
| `bash harness/scripts/tests/rule-applicability-contract-test.sh` | exit 0 |
| `bash harness/scripts/tests/role-profile-contract-test.sh` | exit 0 |
| `bash harness/scripts/tests/sliced-lane-generator-artifacts-contract-test.sh` | exit 0 |
| `bash harness/scripts/tests/single-lane-generator-testing-stage-contract-test.sh` | exit 0 |
| `bash android/harness/scripts/tests/coverage-contract-test.sh` | exit 0 |
| `bash ios/harness/scripts/tests/coverage-contract-test.sh` | exit 0 |
| `bash harness/scripts/check-feature-lifecycle.sh` | exit 0 |
| `git diff --check` | exit 0 |

No app source changed. The real gate was not run against the Android or iOS apps, so the added
Kover and `xcodebuild` coverage commands are verified only through the stubbed contract test.

## Routed / out of scope

- The per-class 90% ViewModel/UseCase target was dropped by user decision; 80% overall is the only
  coverage rule.
- Copies of these files in `NotesTakingApp/.harness` and `FunPhotoEditor/android-agent-harness` are
  not updated here.

## Remaining risk

- On iOS the Code Quality Fix gate now runs the full test suite with coverage, which is slower; it
  shares `HARNESS_STAGE_GATE_TIMEOUT` (default 1500 s). A timeout fails the gate (exit 124, not a pass).
- During this session the project's hooks could not run (stale `CLAUDE_PROJECT_DIR`). The pre-edit
  and post-edit hooks were run by hand against each changed file.
