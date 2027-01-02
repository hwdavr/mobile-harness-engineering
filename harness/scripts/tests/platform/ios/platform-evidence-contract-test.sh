#!/usr/bin/env bash

set -e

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
REPO_ROOT="$COMMON_ROOT"
VALIDATOR="$REPO_ROOT/harness/scripts/check-platform-evidence.sh"
fixture_root=$(mktemp -d "${TMPDIR:-/tmp}/platform-evidence-test.XXXXXX")
trap 'rm -rf "$fixture_root"' EXIT

write_matrix() {
  local feature_dir="$1"
  local status="$2"
  {
    printf '%s\n' '# Platform Capability Matrix'
    printf '%s\n' '' '## Scope' '' '- Minimum API: 24' '- Target API: 34'
    printf '%s\n' '' '## Runtime Matrix' '' '| Runtime/API | Capability | Required behavior | Test ID / exact command | Environment evidence | Status |'
    printf '%s\n' '|---|---|---|---|---|---|' "| API 24 | capability | fallback | TC-US-REAL | fixture | $status |"
    printf '%s\n' '' '## Unsupported Environment Policy' '' 'Policy: fail_loudly. Missing environments must return non-zero or Blocked/Revise.'
  } > "$feature_dir/platform-capability-matrix.md"
}

write_contract() {
  local feature_dir="$1"
  {
    printf '%s\n' '# Sprint Contract' '' '## US-1: Platform behavior' '' '| Test ID | Covers AC | Test layer | Test file and method | Setup and action | Required assertions | Exact command |'
    printf '%s\n' '| TC-US-REAL | AC-US-1-01 | Instrumented UI | '"${UI_TEST_TARGET}"'/PlatformTest.swift#realBoundary | fixture | real result | xcodebuild test -project '"${APP_TARGET}"'.xcodeproj -scheme '"${APP_TARGET}"' -only-testing:'"${UI_TEST_TARGET}"'/PlatformTest/realBoundary |'
  } > "$feature_dir/test-plan.md"
}

write_feature_list() {
  local feature_dir="$1"
  {
    printf '%s\n' '{'
    printf '%s\n' '  "platform_validation": {'
    printf '%s\n' '    "required": true,'
    printf '%s\n' '    "capability_matrix": "platform-capability-matrix.md",'
    printf '%s\n' '    "unsupported_environment_policy": "fail_loudly",'
    printf '%s\n' '    "real_boundary_test_required": true,'
    printf '%s\n' '    "real_boundary_test_ids": ["TC-US-REAL"],'
    printf '%s\n' '    "real_boundary_test_files": ["'"${UI_TEST_TARGET}"'/PlatformTest.swift"],'
    printf '%s\n' '    "real_boundary_test_signal": "SpeechRecognizer"'
    printf '%s\n' '  },'
    printf '%s\n' '  "features": [{'
    printf '%s\n' '    "id": "US-1",'
    printf '%s\n' '    "acceptance_test_ids": ["TC-US-REAL"],'
    printf '%s\n' '    "evidence": [{'
    printf '%s\n' '      "test_id": "TC-US-REAL",'
    printf '%s\n' '      "exit_status": 0,'
    printf '%s\n' '      "executed_command": "xcodebuild test -project '"${APP_TARGET}"'.xcodeproj -scheme '"${APP_TARGET}"' -only-testing:'"${UI_TEST_TARGET}"'/PlatformTest/realBoundary"'
    printf '%s\n' '    }]'
    printf '%s\n' '  }]'
    printf '%s\n' '}'
  } > "$feature_dir/feature_list.json"
}

expect_failure() {
  local command_output
  local expected="$1"
  shift
  if command_output=$("$@" 2>&1); then
    echo "FAIL: validator unexpectedly accepted fixture" >&2
    exit 1
  fi
  printf '%s\n' "$command_output" | grep -Fq "$expected" || {
    echo "FAIL: validator did not report '$expected'." >&2
    printf '%s\n' "$command_output" >&2
    exit 1
  }
}

missing_matrix="$fixture_root/missing-matrix"
mkdir -p "$missing_matrix"
write_contract "$missing_matrix"
write_feature_list "$missing_matrix"
expect_failure "platform capability matrix is missing" bash "$VALIDATOR" "$missing_matrix" --planning

pending_runtime="$fixture_root/pending-runtime"
mkdir -p "$pending_runtime/${UI_TEST_TARGET}"
write_contract "$pending_runtime"
write_feature_list "$pending_runtime"
write_matrix "$pending_runtime" "Pending"
printf '%s\n' 'final class PlatformTest: XCTestCase { let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US")) }' > "$pending_runtime/${UI_TEST_TARGET}/PlatformTest.swift"
expect_failure "pending/unavailable/blocked/skipped" bash "$VALIDATOR" "$pending_runtime" --evaluate

deferred_slice="$fixture_root/deferred-slice"
mkdir -p "$deferred_slice"
write_contract "$deferred_slice"
write_feature_list "$deferred_slice"
write_matrix "$deferred_slice" "Planned"
jq '.features[0].acceptance_test_ids = []' "$deferred_slice/feature_list.json" > "$deferred_slice/feature_list.json.tmp"
mv "$deferred_slice/feature_list.json.tmp" "$deferred_slice/feature_list.json"
(cd "$deferred_slice" && bash "$VALIDATOR" . --evaluate --slice US-1) | \
  grep -Fq "slice US-1 does not own a declared real platform boundary test"

owner_missing_evidence="$fixture_root/owner-missing-evidence"
mkdir -p "$owner_missing_evidence/${UI_TEST_TARGET}"
write_contract "$owner_missing_evidence"
write_feature_list "$owner_missing_evidence"
write_matrix "$owner_missing_evidence" "Verified"
printf '%s\n' 'final class PlatformTest: XCTestCase { let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US")) }' > \
  "$owner_missing_evidence/${UI_TEST_TARGET}/PlatformTest.swift"
jq '.features[0].evidence = []' "$owner_missing_evidence/feature_list.json" > \
  "$owner_missing_evidence/feature_list.json.tmp"
mv "$owner_missing_evidence/feature_list.json.tmp" "$owner_missing_evidence/feature_list.json"
expect_failure "has no successful direct-runner evidence" bash "$VALIDATOR" "$owner_missing_evidence" --evaluate --slice US-1

fake_only="$fixture_root/fake-only"
mkdir -p "$fake_only/${UI_TEST_TARGET}"
write_contract "$fake_only"
write_feature_list "$fake_only"
write_matrix "$fake_only" "Verified"
printf '%s\n' 'final class PlatformTest: XCTestCase { let recognizer = FakeTranscriptRecognizer() }' > "$fake_only/${UI_TEST_TARGET}/PlatformTest.swift"
expect_failure "no real-platform signal" bash "$VALIDATOR" "$fake_only" --evaluate

# The signal is a grep -E pattern, not prose, and must be a valid pattern
prose_signal="$fixture_root/prose-signal"
mkdir -p "$prose_signal/${UI_TEST_TARGET}"
write_contract "$prose_signal"
write_feature_list "$prose_signal"
write_matrix "$prose_signal" "Verified"
printf '%s\n' 'final class PlatformTest: XCTestCase { let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US")) }' > \
  "$prose_signal/${UI_TEST_TARGET}/PlatformTest.swift"
jq '.platform_validation.real_boundary_test_signal = "SpeechRecognizer, system Back and destination return"' \
  "$prose_signal/feature_list.json" > "$prose_signal/feature_list.json.tmp"
mv "$prose_signal/feature_list.json.tmp" "$prose_signal/feature_list.json"
expect_failure "looks like prose" bash "$VALIDATOR" "$prose_signal" --evaluate
jq '.platform_validation.real_boundary_test_signal = "Speech(Recognizer"' \
  "$prose_signal/feature_list.json" > "$prose_signal/feature_list.json.tmp"
mv "$prose_signal/feature_list.json.tmp" "$prose_signal/feature_list.json"
expect_failure "not a valid grep -E pattern" bash "$VALIDATOR" "$prose_signal" --evaluate

# A second runtime needs a version-specific reason on the minimum-runtime row; one runtime needs none
write_two_runtime_matrix() {
  local feature_dir="$1" reason_header="$2" min_reason="$3"
  {
    printf '%s\n' '# Platform Capability Matrix' '' '## Scope' '' '- Minimum API: 24' '- Target API: 34'
    printf '%s\n' '' '## Runtime Matrix' '' "| Runtime/API | Capability | Required behavior |$reason_header Test ID | Status |"
    if [ -n "$reason_header" ]; then
      printf '%s\n' '|---|---|---|---|---|---|' "| API 34 | capability | behavior | — | TC-US-REAL | Planned |" \
        "| API 24 | capability | behavior | $min_reason | TC-US-REAL | Planned |"
    else
      printf '%s\n' '|---|---|---|---|---|' "| API 34 | capability | behavior | TC-US-REAL | Planned |" \
        "| API 24 | capability | behavior | TC-US-REAL | Planned |"
    fi
    printf '%s\n' '' '## Unsupported Environment Policy' '' 'Policy: fail_loudly.'
  } > "$feature_dir/platform-capability-matrix.md"
}
two_runtime="$fixture_root/two-runtime"
mkdir -p "$two_runtime"
write_contract "$two_runtime"
write_feature_list "$two_runtime"
write_two_runtime_matrix "$two_runtime" "" ""
expect_failure "needs a 'Version-specific reason'" bash "$VALIDATOR" "$two_runtime" --planning
write_two_runtime_matrix "$two_runtime" " Version-specific reason |" "—"
expect_failure "needs a 'Version-specific reason'" bash "$VALIDATOR" "$two_runtime" --planning
write_two_runtime_matrix "$two_runtime" " Version-specific reason |" "animator setting is read through a settings fallback below API 26"
(cd "$two_runtime" && bash "$VALIDATOR" . --planning) | grep -Fq "PASS"

# required: false — the common case — needs no matrix artifact; the JSON
# declaration plus an explicit reason is the whole contract
not_platform="$fixture_root/not-platform"
mkdir -p "$not_platform"
write_contract "$not_platform"
write_feature_list "$not_platform"
jq '.platform_validation = {"required": false, "unsupported_environment_policy": "fail_loudly", "reason": "standard SwiftUI and SwiftData on-device only"}' \
  "$not_platform/feature_list.json" > "$not_platform/feature_list.json.tmp"
mv "$not_platform/feature_list.json.tmp" "$not_platform/feature_list.json"
(cd "$not_platform" && bash "$VALIDATOR" . --planning) | grep -Fq "explicitly not required"
(cd "$not_platform" && bash "$VALIDATOR" . --evaluate)

# required: false without a reason must fail at the JSON level
not_platform_no_reason="$fixture_root/not-platform-no-reason"
mkdir -p "$not_platform_no_reason"
write_contract "$not_platform_no_reason"
write_feature_list "$not_platform_no_reason"
jq '.platform_validation = {"required": false, "unsupported_environment_policy": "fail_loudly"}' \
  "$not_platform_no_reason/feature_list.json" > "$not_platform_no_reason/feature_list.json.tmp"
mv "$not_platform_no_reason/feature_list.json.tmp" "$not_platform_no_reason/feature_list.json"
expect_failure "must explain why platform validation is not required" bash "$VALIDATOR" "$not_platform_no_reason" --planning

# legacy workspaces that already shipped a matrix for a non-platform feature still pass
not_platform_legacy="$fixture_root/not-platform-legacy-matrix"
mkdir -p "$not_platform_legacy"
write_contract "$not_platform_legacy"
write_feature_list "$not_platform_legacy"
write_matrix "$not_platform_legacy" "Planned"
jq '.platform_validation.required = false | .platform_validation.reason = "standard SwiftUI and SwiftData on-device only"' \
  "$not_platform_legacy/feature_list.json" > "$not_platform_legacy/feature_list.json.tmp"
mv "$not_platform_legacy/feature_list.json.tmp" "$not_platform_legacy/feature_list.json"
(cd "$not_platform_legacy" && bash "$VALIDATOR" . --evaluate)

# platform-bound features must still declare the matrix field
platform_missing_matrix_field="$fixture_root/platform-missing-matrix-field"
mkdir -p "$platform_missing_matrix_field"
write_contract "$platform_missing_matrix_field"
write_feature_list "$platform_missing_matrix_field"
jq 'del(.platform_validation.capability_matrix)' \
  "$platform_missing_matrix_field/feature_list.json" > "$platform_missing_matrix_field/feature_list.json.tmp"
mv "$platform_missing_matrix_field/feature_list.json.tmp" "$platform_missing_matrix_field/feature_list.json"
expect_failure "capability_matrix is required" bash "$VALIDATOR" "$platform_missing_matrix_field" --planning

valid="$fixture_root/valid"
mkdir -p "$valid/${UI_TEST_TARGET}"
write_contract "$valid"
write_feature_list "$valid"
write_matrix "$valid" "Verified"
printf '%s\n' 'final class PlatformTest: XCTestCase { let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US")) }' > "$valid/${UI_TEST_TARGET}/PlatformTest.swift"
(cd "$valid" && bash "$VALIDATOR" . --evaluate)

# A base class declared beside the test may hold the signal; an unrelated sibling file may not
inherited="$fixture_root/inherited-signal"
cp -R "$valid" "$inherited"
printf '%s\n' 'final class PlatformTest: JourneyTestCase {}' > "$inherited/${UI_TEST_TARGET}/PlatformTest.swift"
printf '%s\n' 'class JourneyTestCase: XCTestCase { let recognizer = SFSpeechRecognizer() }' > "$inherited/${UI_TEST_TARGET}/JourneyTestCase.swift"
(cd "$inherited" && bash "$VALIDATOR" . --evaluate)
printf '%s\n' 'final class PlatformTest: XCTestCase {}' > "$inherited/${UI_TEST_TARGET}/PlatformTest.swift"
expect_failure "no real-platform signal" bash "$VALIDATOR" "$inherited" --evaluate

unscoped_runner="$fixture_root/legacy-runner"
cp -R "$valid" "$unscoped_runner"
sed 's|-only-testing:'"${UI_TEST_TARGET}"'/PlatformTest/realBoundary||' \
  "$unscoped_runner/test-plan.md" > "$unscoped_runner/sprint-contract.tmp"
mv "$unscoped_runner/sprint-contract.tmp" "$unscoped_runner/test-plan.md"
jq '.features[0].evidence[0].executed_command = "xcodebuild test -project '"${APP_TARGET}"'.xcodeproj -scheme '"${APP_TARGET}"'"' \
  "$unscoped_runner/feature_list.json" > "$unscoped_runner/feature_list.json.tmp"
mv "$unscoped_runner/feature_list.json.tmp" "$unscoped_runner/feature_list.json"
expect_failure "must run with xcodebuild test -only-testing:${UI_TEST_TARGET}/<Class>" bash "$VALIDATOR" "$unscoped_runner" --evaluate

# two slices that each own a real boundary test: a slice is judged only on its own test, the
# full-feature evaluation still requires both, and a slice with no evidence of its own still fails
two_owners="$fixture_root/two-owners"
mkdir -p "$two_owners/${UI_TEST_TARGET}"
write_contract "$two_owners"
write_feature_list "$two_owners"
write_matrix "$two_owners" "Verified"
printf '%s\n' 'final class PlatformTest: XCTestCase { let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US")) }' > \
  "$two_owners/${UI_TEST_TARGET}/PlatformTest.swift"
printf '%s\n' '| TC-US-2-REAL | AC-US-2-01 | Instrumented UI | '"${UI_TEST_TARGET}"'/LaterPlatformTest.swift#laterBoundary | fixture | real result | xcodebuild test -project '"${APP_TARGET}"'.xcodeproj -scheme '"${APP_TARGET}"' -only-testing:'"${UI_TEST_TARGET}"'/LaterPlatformTest/laterBoundary |' >> "$two_owners/test-plan.md"
jq '.platform_validation.real_boundary_test_ids += ["TC-US-2-REAL"]
  | .platform_validation.real_boundary_test_files += ["'"${UI_TEST_TARGET}"'/LaterPlatformTest.swift"]
  | .features += [{"id": "US-2", "acceptance_test_ids": ["TC-US-2-REAL"], "evidence": []}]' \
  "$two_owners/feature_list.json" > "$two_owners/feature_list.json.tmp"
mv "$two_owners/feature_list.json.tmp" "$two_owners/feature_list.json"
(cd "$two_owners" && bash "$VALIDATOR" . --evaluate --slice US-1) | grep -Fq "real platform boundary evidence are present"
expect_failure "TC-US-2-REAL has no successful direct-runner evidence" bash "$VALIDATOR" "$two_owners" --evaluate
expect_failure "TC-US-2-REAL has no successful direct-runner evidence" bash "$VALIDATOR" "$two_owners" --evaluate --slice US-2

# Workspaces planned on or after 2026-12-08: the platform contract and capability matrix live in
# implementation-plan.md; the slice's tests and evidence live in its summary.md section.
write_slice_layout() {
  local feature_dir="$1" status="$2"
  mkdir -p "$feature_dir/$(dirname "${UI_TEST_TARGET}/PlatformTest.swift")"
  printf '%s\n' 'final class PlatformTest: XCTestCase { let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US")) }' > "$feature_dir/${UI_TEST_TARGET}/PlatformTest.swift"
  cat > "$feature_dir/implementation-plan.md" <<MD
# Implementation Plan

## Slices

| Slice | Title | Priority | Depends on | Independent test | Affects UI | Visual verification | Journey required | Journey reason |
|---|---|---|---|---|---|---|---|---|
| US-1 | Platform behavior | 1 | none | Real recognizer result | No | No | No | Same screen |

## Platform Capability & Environment Contract

- **Platform-bound**: Yes — speech recognizer
- **Real boundary tests**: TC-US-1-01
- **Real boundary test files**: ios: ${UI_TEST_TARGET}/PlatformTest.swift
- **Real boundary signal**: SpeechRecognizer

### Platform Capability Matrix

- Platform: fixture; boundary: speech recognizer
- Minimum API: 24; Target API: 34

#### Runtime Matrix

| Runtime/API | Capability under test | Required behavior | Test ID | Status |
|---|---|---|---|---|
| API 24 | recognizer | fallback | TC-US-1-01 | $status |

#### Unsupported Environment Policy

- Policy: \`fail_loudly\`. A missing device gives a non-zero result and marks the slice \`Blocked\`.
MD
  printf '%s\n' '# Tasks' '' '## US-1 — Platform behavior' '' '- [ ] T001 Recognizer result reaches the note' > "$feature_dir/tasks.md"
  cat > "$feature_dir/summary.md" <<MD
# Summary

## Slice US-1

### Tests

| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |
|---|---|---|---|---|---|---|---|
| TC-US-1-01 | AC-001 | Instrumented UI | \`${UI_TEST_TARGET}/PlatformTest.swift#realBoundary\` | N/A — no API | fixture | real result | \`xcodebuild test -project ${APP_TARGET}.xcodeproj -scheme ${APP_TARGET} -only-testing:${UI_TEST_TARGET}/PlatformTest/realBoundary\` |

### Test Evidence

| Test ID | Executed command | Exit status | Result |
|---|---|---|---|
| TC-US-1-01 | \`xcodebuild test -project ${APP_TARGET}.xcodeproj -scheme ${APP_TARGET} -only-testing:${UI_TEST_TARGET}/PlatformTest/realBoundary\` | 0 | 1 test passed |
MD
}
slice_layout="$fixture_root/slice-layout"
write_slice_layout "$slice_layout" "Verified"
bash "$VALIDATOR" "$slice_layout" --planning | grep -Fq "planned real-boundary test contract are present"
(cd "$slice_layout" && bash "$VALIDATOR" . --evaluate --slice US-1) | grep -Fq "real platform boundary evidence are present"
(cd "$slice_layout" && bash "$VALIDATOR" . --evaluate) | grep -Fq "real platform boundary evidence are present"
write_slice_layout "$slice_layout" "Pending"
expect_failure "pending/unavailable/blocked/skipped runtime evidence" bash "$VALIDATOR" "$slice_layout" --evaluate
write_slice_layout "$slice_layout" "Verified"
python3 - "$slice_layout/summary.md" <<'PY'
import re, sys
p = sys.argv[1]; s = open(p).read()
open(p, "w").write(re.sub(r"(?ms)^### Test Evidence\n.*", "", s))
PY
expect_failure "TC-US-1-01 has no successful direct-runner evidence" bash "$VALIDATOR" "$slice_layout" --evaluate
write_slice_layout "$slice_layout" "Verified"
python3 - "$slice_layout/implementation-plan.md" <<'PY'
import re, sys
p = sys.argv[1]; s = open(p).read()
open(p, "w").write(re.sub(r"(?ms)^### Platform Capability Matrix\n.*", "", s))
PY
expect_failure "needs '### Platform Capability Matrix'" bash "$VALIDATOR" "$slice_layout" --planning
python3 - "$slice_layout/implementation-plan.md" <<'PY'
import re, sys
p = sys.argv[1]; s = open(p).read()
open(p, "w").write(re.sub(r"(?ms)^- \*\*Platform-bound\*\*:.*", "- **Platform-bound**: No — local text editing only\n", s))
PY
bash "$VALIDATOR" "$slice_layout" --planning | grep -Fq "explicitly not required: local text editing only"

echo "PASS: platform evidence validator accepts reason-only non-platform features, defers non-owning slices, scopes owning slices to their own boundary tests, and rejects missing matrices, unavailable runtimes, fake-only tests, and boundary owners without evidence."
