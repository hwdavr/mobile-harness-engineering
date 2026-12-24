---
name: code-quality-fix
description: Run static analysis, formatting, lint checks, and fix violations.
---

# Skill — Code Quality Fix

## Purpose

Run all static check suites, lint rules, and custom compliance rules. Resolve all violations. Fix root causes — do not suppress rules.

---

## Load

Read the approved Rule Applicability matrix from the active specification or generated
complex-slice context index, then load a conditional rule only when its decision is
`Required` or an approved exception. Do not re-read the matrix from a summary file.

---

## Principles

- Minimum code that solves the problem — nothing speculative.
- Touch only what you must. Don't "improve" adjacent code or formatting.
- Every changed line should trace directly to the user's request.
- Surgical changes over large refactors.

---

## Execute

### 1. Run All Quality Checks
Read the active specification's Rule Applicability matrix first. Run the baseline checks
below and the checks needed for every `Required` row; retain explicit non-applicable
and exception rationales. Do not add analytics or logs merely to change a decision.

Execute the baseline checks from **each affected app root** (`android/`,
`ios/`). Each app's `*-code-quality-checks` skill explains its individual checks.

**Android**
```bash
./gradlew assembleDebug
./gradlew ktlintCheck
./gradlew detekt
./gradlew lintDebug
bash harness/scripts/check-full-source-rules.sh
./gradlew koverLog :app:koverXmlReportDebug
bash harness/scripts/check-coverage.sh app/build/reports/kover/reportDebug.xml
```

**iOS**

Use the app's configured Xcode project, scheme, and destination. Run
`harness/scripts/check-test-simulator.py` with that destination, then run the app's
`xcodebuild test` command with `-only-testing:<unit-test-target>` and code coverage enabled.
Read `UNIT_TEST_TARGET` from the iOS platform adapter. Set `coverage_result` to the path of the
resulting `.xcresult`.

```bash
swiftlint
bash harness/scripts/check-full-source-rules.sh
bash harness/scripts/check-coverage.sh "$coverage_result"
```

Generate the coverage report in this stage so the coverage checker reads evidence from the
current source and test state. iOS coverage comes from the unit-test target only: the checker excludes
views, design system, previews and UI-test support, and UI tests are verified in Stage 5. The Testing skill runs only related tests; repository-wide
coverage is checked here.

`check-full-source-rules.sh` is each app's mandatory bundle — it runs the architecture, UI
framework (Compose / SwiftUI), and localization AST checkers over all sources, scans test roots
for assertion quality, runs navigation checks, and aggregates every result. A non-zero result
blocks the stage, including for pre-existing violations. Do not substitute a changed-file scan.
On Windows, the Android app also provides `harness\scripts\check-full-source-rules.cmd`.

Additionally check for dummy code (must return zero matches). For iOS, set `app_source_dir`
from the platform adapter's `MAIN_SOURCE_DIR`:
```bash
grep -rn "TODO()\|NotImplementedError\|// dummy\|// placeholder\|// stub" app/src/main/ ../../sharedContracts/   # Android app root
grep -rn "fatalError.*TODO\|#warning.*stub\|// dummy\|// placeholder\|// stub" "$app_source_dir"            # iOS app root
```

### 2. Auto-Fix Formatting Issues
Android `./gradlew ktlintFormat`; iOS `swiftlint --fix`.

### 3. Diagnose and Fix Violations
For any remaining failures or warnings:
- Analyze the platform static-analysis and lint reports (Android `detekt` / Android Lint; iOS `swiftlint` / Xcode build output).
- Review architecture, UI-framework, localization, and navigation check outputs.
- **Duplication gate** (when jscpd is installed): add `--jscpd-gate --jscpd-report` to the Code
  Quality Fix command ([jscpd guide](../../../harness/tools/harness-tools.md#jscpd)). It fails on
  clones added since the Verify Baseline commit, renamed copies included. Remove them at the root,
  never with ignore patterns. An unavoidable clone needs user approval recorded in `summary.md`.
  Without jscpd, record `jscpd gate: missing (not run)`, never PASS. Similar functions and
  complexity in the report are advisory leads.
- Fix root causes, do not suppress rules.

### 4. Record Results
If the harness already recorded `Code Quality Fix` for this platform on the current source (its hook runs the gate after the stage before it), stop: nothing to record. Otherwise **record** the stage once all checks pass with 0 violations: `python3 harness/scripts/run-stage-gate.py "$FEATURE_DIR" --stage "Code Quality Fix" --platform <android|ios> [--slice <FEATURE_ID>]`; it reruns every lint and source-rule check and records only when all exit 0. Write notes in `summary.md` (the slice's `## Slice <ID>` section in the sliced lane); never edit the Stage Progress table.

---

## Done When

For every affected platform:
- [ ] Build passes — exit code 0
- [ ] Formatting / static analysis / lint pass (Android `ktlintCheck`, `detekt`, `lintDebug`; iOS `swiftlint`) — exit code 0
- [ ] `bash harness/scripts/check-full-source-rules.sh` from the app root — exit code 0
- [ ] Fresh coverage report passes the platform `check-coverage.sh` — exit code 0
- [ ] No dummy code found
- [ ] Every Rule Applicability decision has required check/review evidence or its approved rationale
- [ ] Summary updated and marked complete

**APPROVED →** Return to the active workflow file and proceed to the next stage defined there.
