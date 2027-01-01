---
name: android-testing
description: Implement planned Android unit, integration, and instrumented UI tests.
---

# Skill — Android Testing

Write and run the approved tests of a change. Rule `TEST` owns layer selection, coverage, and evidence;
this skill adds the Android steps. It writes tests and does not review them. Ephemeral QA belongs to
`exploratory-qa`.

## Load

- Rule `TEST-PRACTICES`.
- Rule `RUNTIME-EVIDENCE` for instrumented UI, navigation, platform, or other runtime claims.
- `shared-json-scenarios` only when an API endpoint or shared fixture is in scope.
- `ui-verification` for appearance, and rule `SEC` for a security boundary.
- Sliced lane: the slice's Acceptance Coverage and `## Slices` rows in the plan. Bug fix: the plan's `## Verification`.

## Execute

1. **List the tests first.** Sliced lane: the slice's `### Tests` table in `summary.md`, one primary test
   per In scope `AC-###` at the layer the plan names, plus the named production-entry journey when
   Journey required is Yes. Bug fix: `## Tests`, reproduction test first.
   Every `Required` Rule Applicability row has test, static-check, or review evidence.
2. **Decide the runtime before choosing commands.** Compose interaction, navigation, lifecycle, SDK or
   device behavior, permissions, and loopback boundaries need an instrumented test. If the runtime is
   unavailable, record `Blocked` or `Revise`; never substitute a JVM or fake test.
3. **Write the tests** and tag each with what it covers (`harness/scripts/lib/test_tags.py`).
4. **Run only the selected tests**, including existing ones the change affects:

   ```bash
   ./gradlew :app:testDebugUnitTest --tests '<fully.qualified.TestClass>'
   ANDROID_SERIAL=<serial> bash harness/scripts/run-android-instrumented-tests.sh --class <Class>[#method]
   ```

   Never run Gradle's connected-test task: it uninstalls the app and deletes its data. Repository-wide
   tests and coverage belong to the later gate.
5. **Keep the results.** Copy the JUnit XML (`app/build/test-results/` and the instrumented runner's
   report) to `$FEATURE_DIR/evidence/test-results/android/`, where the gates look for each tagged test.
   Record the command, exit code, and executed test count in `summary.md`.
6. **Check traceability**, sliced lane, from the common root:

   ```bash
   bash harness/scripts/check-acceptance-test-traceability.sh --platform android "$FEATURE_DIR" --evaluate "$FEATURE_ID"
   ```

   For a required journey also run `check-journey-test-contract.sh --platform android` with the tagged
   test's file, method, and production entry point.

## Done When

- [ ] Every selected command exits 0 with a non-zero test count
- [ ] Each new or changed endpoint has integration tests for the six cases in rule `TEST`, using shared JSON scenarios
- [ ] Every required instrumented boundary passed on the declared runtime, or is `Blocked`/`Revise`
- [ ] The traceability check passes for the selected slice

A failure caused by production code goes back to implementation. After 2 rounds of test revision, report
the failure to the user.
