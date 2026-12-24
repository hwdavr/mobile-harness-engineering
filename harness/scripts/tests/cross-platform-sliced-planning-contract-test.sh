#!/usr/bin/env bash
set -euo pipefail

SCRIPTS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FIXTURE="$(mktemp -d "${TMPDIR:-/tmp}/sliced-cross-platform.XXXXXX")"
trap 'rm -rf "$FIXTURE"' EXIT
export HARNESS_PROJECT_ROOT="$FIXTURE"
DIR="$FIXTURE/.scratch/2026-12-01-cross-platform"
mkdir -p "$DIR"

ANDROID_FILE=app/src/androidTest/java/example/PickerJourneyTest.kt
IOS_FILE=NotesTakingAppiOSUITests/PickerJourneyTests.swift
ANDROID_COMMAND='bash harness/scripts/run-android-instrumented-tests.sh --class example.PickerJourneyTest#returnsToEditor'
IOS_COMMAND='xcodebuild test -only-testing:NotesTakingAppiOSUITests/PickerJourneyTests/testReturnsToEditor'
ACCEPTANCE_HEADER='| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |'
JOURNEY_HEADER='| User story | Journey required | Journey reason | Journey acceptance test ID | Production entry point | Planned test file and method | User actions | Return boundary | Post-return assertion |'

write_platform() {
  local platform="$1" source="$2" method="$3" command="$4" entry="$5"
  cat <<EOF
## Acceptance Test Cases — $platform

### US-1 — Picker return

$ACCEPTANCE_HEADER
|---|---|---|---|---|---|---|---|
| TC-US-1-01 | AC-001 | Instrumented UI | $source#$method | N/A — no API | Select an item and return to the editor. | Item is visible after return. | $command |

## Production Journey Planning Contract — $platform

$JOURNEY_HEADER
|---|---|---|---|---|---|---|---|---|
| US-1 | Yes | Picker returns to editor. | TC-US-1-01 | $entry | $source#$method | Select an item. | Picker closes. | Item is visible after return. |

EOF
}

write_fixture() {
  {
    write_platform android "$ANDROID_FILE" returnsToEditor "$ANDROID_COMMAND" MainActivity
    write_platform ios "$IOS_FILE" testReturnsToEditor "$IOS_COMMAND" ContentView
  } > "$DIR/test-plan.md"

  cat > "$DIR/feature_list.json" <<EOF
{
  "platform_validation": {
    "required": true,
    "unsupported_environment_policy": "fail_loudly",
    "capability_matrix": "platform-capability-matrix.md",
    "real_boundary_test_required": true,
    "real_boundary_test_ids": ["TC-US-1-01"],
    "real_boundary_test_files": ["$ANDROID_FILE"],
    "real_boundary_test_signal": "MainActivity|XCUIApplication",
    "platform_targets": {"android": ["$ANDROID_FILE"], "ios": ["$IOS_FILE"]}
  },
  "features": [{
    "id": "US-1",
    "acceptance_test_ids": ["TC-US-1-01"],
    "production_journey": {
      "required": true,
      "reason": "Picker returns to editor.",
      "acceptance_test_id": "TC-US-1-01",
      "production_entry_point": "MainActivity",
      "test_file": "$ANDROID_FILE",
      "test_method": "returnsToEditor",
      "user_actions": "Select an item.",
      "return_boundary": "Picker closes.",
      "post_return_assertion": "Item is visible after return.",
      "platform_targets": {
        "android": {"production_entry_point": "MainActivity", "test_file": "$ANDROID_FILE", "test_method": "returnsToEditor"},
        "ios": {"production_entry_point": "ContentView", "test_file": "$IOS_FILE", "test_method": "testReturnsToEditor"}
      }
    },
    "evidence": [
      {"test_id": "TC-US-1-01", "exit_status": 0, "executed_command": "$ANDROID_COMMAND"},
      {"test_id": "TC-US-1-01", "exit_status": 0, "executed_command": "$IOS_COMMAND"}
    ]
  }]
}
EOF

  cat > "$DIR/platform-capability-matrix.md" <<'EOF'
# Platform Capability Matrix

Minimum API 24, target API 34. Missing runtimes fail loudly.

## Runtime Matrix

| Runtime | Status |
|---|---|
| API 24 | Complete |
| iOS 18 | Complete |

## Unsupported Environment Policy

Missing platform evidence exits nonzero.
EOF
  mkdir -p "$FIXTURE/$(dirname "$ANDROID_FILE")" "$FIXTURE/$(dirname "$IOS_FILE")"
  printf '%s\n' 'MainActivity' > "$FIXTURE/$ANDROID_FILE"
  printf '%s\n' 'XCUIApplication' > "$FIXTURE/$IOS_FILE"
}

expect_failure() {
  local expected="$1" output
  shift
  if output=$("$@" 2>&1); then
    printf 'FAIL: unexpectedly accepted fixture, wanted %s\n' "$expected" >&2
    exit 1
  fi
  if ! grep -Fq "$expected" <<< "$output"; then
    printf '%s\nFAIL: missing diagnostic %s\n' "$output" "$expected" >&2
    exit 1
  fi
}

write_fixture
for platform in android ios; do
  bash "$SCRIPTS/check-journey-planning-contract.sh" --platform "$platform" "$DIR"
  bash "$SCRIPTS/check-acceptance-test-traceability.sh" --platform "$platform" "$DIR" --planning
  bash "$SCRIPTS/check-platform-evidence.sh" --platform "$platform" "$DIR" --evaluate --slice US-1
done

jq 'del(.features[0].production_journey.platform_targets.ios)' "$DIR/feature_list.json" > "$DIR/modified.json"
mv "$DIR/modified.json" "$DIR/feature_list.json"
expect_failure "production journey platform target for ios" \
  bash "$SCRIPTS/check-journey-planning-contract.sh" --platform ios "$DIR"

write_fixture
jq 'del(.platform_validation.platform_targets.ios)' "$DIR/feature_list.json" > "$DIR/modified.json"
mv "$DIR/modified.json" "$DIR/feature_list.json"
expect_failure "real boundary test files for ios" \
  bash "$SCRIPTS/check-platform-evidence.sh" --platform ios "$DIR" --planning

write_fixture
sed 's/^## Acceptance Test Cases — ios$/## Unavailable iOS acceptance/' "$DIR/test-plan.md" > "$DIR/modified.md"
mv "$DIR/modified.md" "$DIR/test-plan.md"
expect_failure "missing '## Acceptance Test Cases — ios'" \
  bash "$SCRIPTS/check-acceptance-test-traceability.sh" --platform ios "$DIR" --planning

write_fixture
jq '.features[0].evidence |= map(select(.executed_command | contains("android-instrumented")))' \
  "$DIR/feature_list.json" > "$DIR/modified.json"
mv "$DIR/modified.json" "$DIR/feature_list.json"
expect_failure "has no successful direct-runner evidence" \
  bash "$SCRIPTS/check-platform-evidence.sh" --platform ios "$DIR" --evaluate --slice US-1

echo "PASS: sliced validators select and require evidence for the requested platform."
