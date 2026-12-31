# Runtime Testing Evidence Rules — Android

Follow common RUNTIME-EVIDENCE.

## Runtime Selection and Execution
Use `createComposeRule` for isolated rendering; `createAndroidComposeRule<ProductionActivity>` or shipped
graph for production-bound behavior. Use stable semantics and `waitUntil`/`waitForIdle`. Execute instrumented
tests via `harness/scripts/run-android-instrumented-tests.sh`, not Gradle connected tasks.

## IME Window Boundary
Launch production Activity with shipped manifest, no `setContent` replacement. Tap actual input, wait for
nonzero IME/root WindowInsetsCompat, assert window-coordinate geometry and restoration; retain tagged
runner XML.

## UI Conformance Evidence
Follow Android `ui-verification`: JVM `*ReviewCaptureTest` under `app/src/test/java/<package>/roborazzi/`
with `@Config` qualifiers and `-Proborazzi.test.record=true`; production capture at exact viewport.
Structural Compose semantics/instrumented tests;
`recordRoborazziDebug`/`verifyRoborazziDebug`/`verifyAndRecordRoborazziDebug`, `captureToImage` and ADB
screencaps are not acceptance evidence.

## Rendered Rich-Text Evidence
Assert AnnotatedString spans through `SemanticsProperties.Text` and review capture; then for the named method:

```bash
bash harness/scripts/check-rendered-output-contract.sh --platform android
```
