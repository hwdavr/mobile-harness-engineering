---
name: ios-testing
description: Implement unit, integration, and UI tests according to the test plan.
---

# Skill — iOS Testing

Write and run the approved tests of a change. Rule `TEST` owns layer selection, coverage, and evidence;
this skill adds the iOS steps. It writes tests and does not review them. `<App>` is `app_target` in
`harness/app.json`.

## Load

- Rule `TEST-PRACTICES`.
- `ios-ui-test` and rule `RUNTIME-EVIDENCE` for UI, navigation, platform, or other runtime claims.
- `shared-json-scenarios` only when an API endpoint or shared fixture is in scope.
- `ui-verification` for appearance, and rule `SEC` for a security boundary.
- Sliced lane: the slice's Acceptance Coverage and `## Slices` rows in the plan. Bug fix: the plan's `## Verification`.

## Execute

1. **List the tests first.** Sliced lane: the slice's `### Tests` table in `summary.md`, one primary test
   per In scope `AC-###` at the layer the plan names, plus the named production-entry journey when
   Journey required is Yes. Bug fix: `## Tests`, reproduction test first.
   Every `Required` Rule Applicability row has test, static-check, or review evidence.
2. **Decide the runtime before choosing commands.** Use XCUITest only when simulator runtime or real
   rendering is required. If the runtime is unavailable, record `Blocked` or `Revise`; never substitute
   a unit or fake test.
3. **Write the tests** and tag each with what it covers (`harness/scripts/lib/test_tags.py`). A test target
   that owns a loopback server starts it before `XCUIApplication.launch()`, drives the shipped
   `URLSession` client, asserts redacted request receipts and decoded results, and fails if setup is unavailable.
4. **Choose what to run** by what the change can affect:
   - **Every change**: the unit tests and the UI test classes of the changed screens.
   - **Shared code** (a shared test or screen base, navigation, design system, saving): also the main journeys.
   - **Before a release or a large merge**: the full UI suite, with the approval the iOS `AGENTS.md`
     requires, and the Reduce Motion tests on a simulator with that setting on.

   Review capture tests (`*ReviewCaptureTests`) run when that screen's design changes and before a release.
   Report a test left out of a run as not run, never as passed.
5. **Run them.** Reuse one build per source and build configuration; run the approved set on the final revision.

   ```bash
   set -euo pipefail
   destination="platform=iOS Simulator,id=${SIMULATOR_UDID:?Set the simulator UDID}"
   test_args=(-project <App>.xcodeproj -scheme <App> -destination "$destination" -derivedDataPath Build)
   python3 harness/scripts/check-test-simulator.py "$destination"
   xcodebuild build-for-testing "${test_args[@]}"
   xcodebuild test-without-building "${test_args[@]}" \
     -only-testing:"${UI_TEST_SELECTOR:?Set Target/Class or Target/Class/method}" \
     -test-timeouts-enabled YES -default-test-execution-time-allowance 180 \
     -maximum-test-execution-time-allowance 180 -resultBundlePath "${UI_RESULT_BUNDLE:?Set a unique result path}"

   xcodebuild test "${test_args[@]}" -only-testing:<App>Tests \
     -enableCodeCoverage YES -resultBundlePath "${UNIT_RESULT_BUNDLE:?Set a unique result path}"
   bash harness/scripts/check-coverage.sh "$UNIT_RESULT_BUNDLE"
   ```

   Adjust the 180-second allowance to observed durations, and give the whole command its own deadline. A
   timeout fails the run: keep its log and partial result, and isolate the test before repeating its suite.
   For a declared motion state, set, verify, and restore it on the selected simulator. Use
   `--exclude-target` only for a third-party target that appears in the `.xcresult` report.
6. **Keep the results.** Put the final runs' `.xcresult` in `$FEATURE_DIR/evidence/test-results/ios/`, where
   the gates look for each tagged test. Record the command, selectors, simulator UDID, motion state,
   elapsed time, exit code, test count, and coverage in `summary.md`.
7. **Check traceability**, sliced lane, from the common root:

   ```bash
   bash harness/scripts/check-acceptance-test-traceability.sh --platform ios "$FEATURE_DIR" --evaluate "$FEATURE_ID"
   ```

   For a required journey also run `check-journey-test-contract.sh --platform ios` with the tagged
   test's file, method, and production entry point.

## Done When

- [ ] Every selected command exits 0 with a non-zero test count
- [ ] The coverage check passes, with `--min-file` for each new ViewModel or use case
- [ ] Each new or changed endpoint has integration tests for the six cases in rule `TEST`, using shared JSON scenarios
- [ ] Every required runtime boundary passed on the declared simulator, or is `Blocked`/`Revise`
- [ ] The traceability check passes for the selected slice

A failure caused by production code goes back to implementation. After 2 rounds of test revision, report
the failure to the user.
