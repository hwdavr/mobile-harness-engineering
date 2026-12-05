#!/usr/bin/env bash

set -euo pipefail

# Ported from the ios app: exercises the common gate with --platform ios.
COMMON_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../../.." && pwd)"
APP_ROOT="$COMMON_ROOT/ios"
export HARNESS_PLATFORM=ios
# iOS target names come from ios/harness/platform_adapter.py; this test never hardcodes them.
APP_TARGET="$(python3 "$COMMON_ROOT/harness/scripts/lib/harness_platform.py" ios get APP_TARGET)"
UNIT_TEST_TARGET="$(python3 "$COMMON_ROOT/harness/scripts/lib/harness_platform.py" ios get UNIT_TEST_TARGET)"
UI_TEST_TARGET="$(python3 "$COMMON_ROOT/harness/scripts/lib/harness_platform.py" ios get UI_TEST_TARGET)"
: "${APP_TARGET:?}" "${UNIT_TEST_TARGET:?}" "${UI_TEST_TARGET:?}"
export APP_TARGET UNIT_TEST_TARGET UI_TEST_TARGET
PROJECT_ROOT="$COMMON_ROOT"
STAGE_CHECKER="$PROJECT_ROOT/harness/scripts/check-stage-artifacts.sh"

fail_test() {
  echo "FAIL: $1" >&2
  exit 1
}

assert_rejected() {
  local fixture="$1"
  local expected="$2"
  local output
  local status

  set +e
  output=$(HARNESS_PROJECT_ROOT="$fixture" bash "$STAGE_CHECKER" bug-fixing bug-reproduction "$fixture/.scratch/2026-11-09-fix-bug" 2>&1)
  status=$?
  set -e
  [ "$status" -ne 0 ] || fail_test "invalid fixture unexpectedly passed: $fixture"
  printf '%s\n' "$output" | rg -Fq "$expected" ||
    fail_test "invalid fixture did not report '$expected': $output"
}

TEMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/bug-reproduction-stage-contract.XXXXXX")"
trap 'rm -rf "$TEMP_ROOT"' EXIT

VALID_DOCS="$TEMP_ROOT/valid"
MISSING_SECTION_DOCS="$TEMP_ROOT/missing-section"
PASSING_RESULT_DOCS="$TEMP_ROOT/passing-result"
MISSING_FILE_DOCS="$TEMP_ROOT/missing-file"
RENDERED_FALSE_PASS_DOCS="$TEMP_ROOT/rendered-false-pass"
RENDERED_VALID_DOCS="$TEMP_ROOT/rendered-valid"
IME_ACCEPTANCE_ONLY_DOCS="$TEMP_ROOT/ime-acceptance-only"
IME_REPRODUCTION_DOCS="$TEMP_ROOT/ime-reproduction"
MULTI_PLATFORM_DOCS="$TEMP_ROOT/multi-platform"
mkdir -p "$VALID_DOCS/${UI_TEST_TARGET}" \
  "$MISSING_SECTION_DOCS" "$PASSING_RESULT_DOCS" "$MISSING_FILE_DOCS" \
  "$RENDERED_FALSE_PASS_DOCS/${UI_TEST_TARGET}" \
  "$RENDERED_VALID_DOCS/${UNIT_TEST_TARGET}" \
  "$IME_ACCEPTANCE_ONLY_DOCS/${UI_TEST_TARGET}" \
  "$IME_REPRODUCTION_DOCS/${UI_TEST_TARGET}"

ensure_workspace() {
  mkdir -p "$(dirname "$1")"
  [ -f "$(dirname "$1")/implementation-plan.md" ] ||
    printf '%s\n' '# Implementation Plan' '' '## Root Cause & Reproduction' > "$(dirname "$1")/implementation-plan.md"
}

create_summary() {
  local output="$1"
  ensure_workspace "$output"
  printf '%s\n' \
    '# Summary' \
    '' \
    '| Stage | Status | Timestamp | Notes |' \
    '|---|---|---|---|' \
    '| Bug Reproduction | ✅ Complete (RED) | 2026-09-05 00:00 | focused test failed as expected |' \
    > "$output"
}

create_spec() {
  local output="$1"
  ensure_workspace "$output"
  local result="$2"
  local file="$3"
  printf '%s\n' \
    '# Test Plan' \
    '' \
    '## Reproduction Test' \
    '' \
    '- Test name: `reproducesSelectionBug`' \
    "- File: \`$file\`" \
    "- Run result: $result" \
    > "$output"
}

create_summary "$VALID_DOCS/.scratch/2026-11-09-fix-bug/summary.md"
printf '%s\n' 'import XCTest' 'final class ReproductionTest: XCTestCase { func testReproducesSelectionBug() {} }' \
  > "$VALID_DOCS/${UI_TEST_TARGET}/ReproductionTest.swift"
create_spec "$VALID_DOCS/.scratch/2026-11-09-fix-bug/test-plan.md" 'FAILED (expected)' \
  ''"${UI_TEST_TARGET}"'/ReproductionTest.swift'

HARNESS_PROJECT_ROOT="$VALID_DOCS" bash "$STAGE_CHECKER" \
  bug-fixing bug-reproduction "$VALID_DOCS/.scratch/2026-11-09-fix-bug" >/dev/null ||
  fail_test "valid RED reproduction evidence did not pass"

mkdir -p "$MULTI_PLATFORM_DOCS/${UNIT_TEST_TARGET}"
create_summary "$MULTI_PLATFORM_DOCS/.scratch/2026-11-09-fix-bug/summary.md"
printf '%s\n' 'import Testing' 'struct IOSReproductionTests { @Test func reproducesIOSSelectionBug() {} }' \
  > "$MULTI_PLATFORM_DOCS/${UNIT_TEST_TARGET}/IOSReproductionTest.swift"
cat > "$MULTI_PLATFORM_DOCS/.scratch/2026-11-09-fix-bug/test-plan.md" <<EOF
# Test Plan

## Reproduction Test

- File (android): \`app/src/test/java/example/AndroidReproductionTest.kt\`
- Test name (android): \`reproducesAndroidSelectionBug\`
- Run result (android): FAILED — expected pre-fix output
- File (ios): \`${UNIT_TEST_TARGET}/IOSReproductionTest.swift\`
- Test name (ios): \`reproducesIOSSelectionBug\`
- Run result (ios): FAILED — expected pre-fix output
EOF
HARNESS_PROJECT_ROOT="$MULTI_PLATFORM_DOCS" bash "$STAGE_CHECKER" \
  --platform ios bug-fixing bug-reproduction "$MULTI_PLATFORM_DOCS/.scratch/2026-11-09-fix-bug" >/dev/null ||
  fail_test "iOS gate did not select the iOS reproduction fields from a multi-platform plan"

create_rendered_spec() {
  local output="$1"
  ensure_workspace "$output"
  local file="$2"
  printf '%s\n' \
    '# Test Plan' \
    '' \
    '## Reproduction Test' \
    '' \
    '- Test name: `markedTextIsRendered`' \
    "- File: \`$file\`" \
    '- Run result: RED (expected — rendered appearance is unchanged)' \
    > "$output"
}

create_summary "$RENDERED_FALSE_PASS_DOCS/.scratch/2026-11-09-fix-bug/summary.md"
create_rendered_spec "$RENDERED_FALSE_PASS_DOCS/.scratch/2026-11-09-fix-bug/test-plan.md" \
  ''"${UI_TEST_TARGET}"'/ReproductionTest.swift'
printf '%s\n' \
  '' \
  '' \
  'import XCTest' \
  'import XCTest' \
  '' \
  'final class ReproductionTest: XCTestCase {' \
  '  @Test' \
  '  func markedTextIsRendered() {' \
  '    let marks = ["bold"]' \
  '    XCTAssertTrue(marks.contains("bold"))' \
  '  }' \
  '}' \
  > "$RENDERED_FALSE_PASS_DOCS/${UI_TEST_TARGET}/ReproductionTest.swift"
assert_rejected "$RENDERED_FALSE_PASS_DOCS" \
  "must assert the rendered attributed-string styles"

create_summary "$RENDERED_VALID_DOCS/.scratch/2026-11-09-fix-bug/summary.md"
create_rendered_spec "$RENDERED_VALID_DOCS/.scratch/2026-11-09-fix-bug/test-plan.md" \
  ''"${UNIT_TEST_TARGET}"'/ReproductionRenderedTests.swift'
mkdir -p "$RENDERED_VALID_DOCS/${UNIT_TEST_TARGET}"
printf '%s\n' \
  '' \
  '' \
  'import XCTest' \
  '' \
  'final class ReproductionRenderedTests: XCTestCase {' \
  '  @Test' \
  '  func markedTextIsRendered() {' \
  '    let text = try! AttributedString(markdown: "**bold** tail")' \
  '    XCTAssertTrue(text.runs.contains { $0.inlinePresentationIntent == .stronglyEmphasized })' \
  '  }' \
  '}' \
  > "$RENDERED_VALID_DOCS/${UNIT_TEST_TARGET}/ReproductionRenderedTests.swift"
HARNESS_PROJECT_ROOT="$RENDERED_VALID_DOCS" bash "$STAGE_CHECKER" \
  bug-fixing bug-reproduction "$RENDERED_VALID_DOCS/.scratch/2026-11-09-fix-bug" >/dev/null ||
  fail_test "valid rendered RED reproduction evidence did not pass"

create_summary "$IME_ACCEPTANCE_ONLY_DOCS/.scratch/2026-11-09-fix-bug/summary.md"
create_spec "$IME_ACCEPTANCE_ONLY_DOCS/.scratch/2026-11-09-fix-bug/test-plan.md" 'FAILED (expected)' \
  ''"${UI_TEST_TARGET}"'/ReproductionTest.swift'
printf '%s\n' \
  '' \
  '## Acceptance Criteria' \
  '' \
  '- The control remains visible while the software keyboard is open.' \
  >> "$IME_ACCEPTANCE_ONLY_DOCS/.scratch/2026-11-09-fix-bug/test-plan.md"
printf '%s\n' 'import XCTest' 'final class ReproductionTest: XCTestCase { func testReproducesSelectionBug() {} }' \
  > "$IME_ACCEPTANCE_ONLY_DOCS/${UI_TEST_TARGET}/ReproductionTest.swift"
HARNESS_PROJECT_ROOT="$IME_ACCEPTANCE_ONLY_DOCS" bash "$STAGE_CHECKER" \
  bug-fixing bug-reproduction "$IME_ACCEPTANCE_ONLY_DOCS/.scratch/2026-11-09-fix-bug" >/dev/null ||
  fail_test "non-IME reproduction was incorrectly classified from an IME acceptance criterion"

create_summary "$IME_REPRODUCTION_DOCS/.scratch/2026-11-09-fix-bug/summary.md"
create_spec "$IME_REPRODUCTION_DOCS/.scratch/2026-11-09-fix-bug/test-plan.md" 'FAILED (expected)' \
  ''"${UI_TEST_TARGET}"'/ImeReproductionTest.swift'
printf '%s\n' '- Defect type: IME keyboard occlusion' \
  >> "$IME_REPRODUCTION_DOCS/.scratch/2026-11-09-fix-bug/test-plan.md"
printf '%s\n' 'import XCTest' 'final class ReproductionTest: XCTestCase { func testReproducesSelectionBug() {} }' \
  > "$IME_REPRODUCTION_DOCS/${UI_TEST_TARGET}/ImeReproductionTest.swift"
assert_rejected "$IME_REPRODUCTION_DOCS" \
  'IME reproduction must declare Test name and Production activity'

create_summary "$MISSING_SECTION_DOCS/.scratch/2026-11-09-fix-bug/summary.md"
printf '%s\n' '# Spec' > "$MISSING_SECTION_DOCS/.scratch/2026-11-09-fix-bug/test-plan.md"
assert_rejected "$MISSING_SECTION_DOCS" "missing a '## Reproduction Test' section"

create_summary "$PASSING_RESULT_DOCS/.scratch/2026-11-09-fix-bug/summary.md"
create_spec "$PASSING_RESULT_DOCS/.scratch/2026-11-09-fix-bug/test-plan.md" 'PASSED' \
  ''"${UI_TEST_TARGET}"'/ReproductionTest.swift'
assert_rejected "$PASSING_RESULT_DOCS" "must record FAILED or RED evidence"

create_summary "$MISSING_FILE_DOCS/.scratch/2026-11-09-fix-bug/summary.md"
create_spec "$MISSING_FILE_DOCS/.scratch/2026-11-09-fix-bug/test-plan.md" 'RED (expected)' \
  ''"${UI_TEST_TARGET}"'/MissingTest.swift'
assert_rejected "$MISSING_FILE_DOCS" "reproduction test file does not exist"

echo "PASS: bug-reproduction stage gate scopes IME boundaries to the reproduction defect and rejects missing, passing, or absent test artifacts."
