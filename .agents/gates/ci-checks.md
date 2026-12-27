# CI Checks

## Purpose
Defines the minimum set of checks that must pass before a change is considered ready to merge.
Checks are split into **common** checks (this repo) and **platform** checks (each app repo). A change
passes only when the common checks and the platform checks of **every affected platform** pass.

---

## Platform Checks (run in each affected app)

Each app owns its full gate list in its own `.agents/gates/ci-checks.md`, run from that app's root:

| Check | Android (`android/`) | iOS (`ios/`) |
|-------|----------------------------------------|----------------------------|
| Build | `./gradlew assembleDebug` | `xcodebuild … build` |
| Unit + integration tests | `./gradlew testDebugUnitTest` | `xcodebuild … test` |
| Coverage (80% overall, 90% new ViewModels/use cases) | `check-coverage.sh` on Kover XML | `check-coverage.sh` on `.xcresult` |
| Formatting / static analysis / lint | ktlint, detekt, Android Lint | SwiftLint |
| Full source rules bundle (architecture, UI framework, localization, navigation, assertions, AI/security) | `bash harness/scripts/check-full-source-rules.sh` | `bash harness/scripts/check-full-source-rules.sh` |
| On-device UI tests (when UI or navigation changed): affected journeys and the changed screens' test classes | `run-android-instrumented-tests.sh --class …` | `xcodebuild … test -only-testing:…` |

Run a full UI suite only when there is a need, and only after the user approves that run. Say why it is needed and roughly how long it takes.

A platform check that a common workflow names but the app does not provide is recorded as
**missing (not run)**; it is never PASS.

### Workflow gates (common scripts, run from this repo root once per affected platform)

The workflow gates live in this repo's `harness/scripts/` and take `--platform <android|ios>`. Each
app's facts (test paths, runner commands, source checker) live in `<app>/harness/platform_adapter.py`.

| Check | Command |
|-------|---------|
| Stage artifacts, acceptance-test traceability, evaluation/fix lifecycle | `check-stage-artifacts.sh`, `check-acceptance-test-traceability.sh`, `check-evaluation-fix-contract.sh` |
| Platform capability evidence (when a platform boundary is in scope) | `check-platform-evidence.sh` |
| UI conformance / keyboard state (when UI is in scope) | `check-visual-evidence-contract.sh`, `check-keyboard-mockup-contract.sh`, `check-ui-contract.py` |
| Production journeys | `check-journey-registry.sh` |
| Fast and standard records (quick-change scope) | `check-quick-change.sh` |

Their contract tests: `bash harness/scripts/tests/run-platform-gate-tests.sh` (per-platform fixtures)
plus the platform-neutral gate tests below, which run once per platform.

---

## Common Checks (run from this repo root)

### 1. Spec ↔ plan consistency
```bash
bash harness/scripts/check-spec-plan-consistency.sh "$FEATURE_DIR"
bash harness/scripts/tests/spec-plan-consistency-contract-test.sh
```
**Must pass.** Every lane works in one `.scratch/<YYYY-MM-DD>-<feature-id>/` workspace; the plan must
match the approved intent/design/specs hashes.

### 2. Feature lifecycle
```bash
bash harness/scripts/check-feature-lifecycle.sh
bash harness/scripts/tests/feature-lifecycle-contract-test.sh
bash harness/scripts/tests/standard-change-contract-test.sh   # execution modes, standard lifecycle
```
**Must pass** before selecting tracked work and after every tracker transition.

### 3. Evidence receipts
```bash
bash harness/scripts/tests/evidence-receipt-contract-test.sh
python3 harness/scripts/tests/stage-gate-hook-contract-test.py
python3 harness/scripts/tests/slice-passing-contract-test.py
```
**Must pass.** Reused evidence is accepted only through `check-evidence-receipt.sh`; a reused Verify Baseline only through an unchanged `source_sha256` (`lib/stage_gates.py`). A slice is set to `passing` only through `check-slice-passing.py`, which needs a Test receipt on the current `source_sha256`.

### 4. Product docs and change archive
```bash
python3 harness/scripts/tests/product-docs-contract-test.py
bash harness/scripts/tests/archive-change-contract-test.sh
```
**Must pass** when product docs, the archive step, or the tracker format change.

### 5. Design tooling (when Pen / OpenPencil / Claude Design artifacts change)
```bash
bash harness/scripts/tests/pen-export-log-contract-test.sh
python3 harness/scripts/tests/openpencil-preservation-contract-test.py
python3 harness/scripts/tests/design-layout-adapter-contract-test.py
python3 harness/scripts/tests/claude-design-adapter-contract-test.py   # needs Chromium and openpencil's fonts; outside the sandbox
python3 harness/scripts/tests/claude-design-gate-contract-test.py
```
The two slowest run only when `harness/scripts/design_adapters/`, `check-ui-contract.py` or `harness/scripts/lib/design_*.py` changes:
```bash
python3 harness/scripts/tests/design-check-contract-test.py
python3 harness/scripts/tests/design-variants-contract-test.py   # live case needs openpencil; outside the sandbox
```

### 6. QA regression registry (when exploratory QA promotes a regression)
```bash
bash harness/scripts/tests/qa-regression-registry-contract-test.sh
```

### 7. Instruction and routing contracts (when `.agents/`, `AGENTS.md`, or templates change)
```bash
bash harness/scripts/tests/agent-routing-contract-test.sh
bash harness/scripts/tests/description-routing-contract-test.sh
bash harness/scripts/tests/instruction-budget-contract-test.sh
bash harness/scripts/tests/instruction-change-approval-contract-test.sh
bash harness/scripts/tests/plan-template-fragments-contract-test.sh
bash harness/scripts/tests/clean-state-checklist-contract-test.sh
python3 harness/scripts/tests/api-mocking-routing-contract-test.py
bash harness/scripts/tests/context-index-contract-test.sh
```
**Must pass.** Instruction changes also require the approval rule in `AGENTS.md`.

### 8. Generators and artifact retention (when generator or retention scripts change)
```bash
bash harness/scripts/tests/auto-harness-generator-contract-test.sh
bash harness/scripts/tests/generator-lane-selection-contract-test.sh
bash harness/scripts/tests/worktree-setup-contract-test.sh
bash harness/scripts/tests/prune-harness-artifacts-contract-test.sh
bash harness/scripts/tests/visual-target-prompt-contract-test.sh
bash harness/scripts/tests/test_wiremock_jar_resolution.sh
```

### 9. Secrets and dependencies
```bash
python3 harness/scripts/check-secrets.py                                # before every push
python3 harness/scripts/check-dependencies.py --platform <android|ios>  # when a dependency file changes
```
**Must pass.** They need `gitleaks` and network access to `api.osv.dev`; a check that cannot run is a failure.
Their contract tests: `secrets-contract-test.py`, `dependencies-contract-test.py`.
