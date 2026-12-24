#!/usr/bin/env bash

set -euo pipefail
# Platform-neutral gate contract: runs once per app platform.
if [ -z "${HARNESS_PLATFORM:-}" ]; then
  for platform in android ios; do HARNESS_PLATFORM="$platform" bash "$0" "$@" || exit 1; done
  exit 0
fi
COMMON_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
APP_ROOT="$COMMON_ROOT/$HARNESS_PLATFORM"
export HARNESS_PLATFORM
. "$COMMON_ROOT/harness/scripts/lib/platform.sh"

PROJECT_ROOT="$COMMON_ROOT"
WORKFLOW_DIR="$HARNESS_COMMON_ROOT/.agents/workflows"

fail_test() {
  echo "FAIL: $1" >&2
  exit 1
}

for workflow in sliced-lane-generator.md harness-fix.md; do
  workflow_path="$WORKFLOW_DIR/$workflow"
  [ -f "$workflow_path" ] || fail_test "missing workflow: $workflow_path"
  if rg -n -i "do not stop the pipeline|continue to the next item|proceed to the next stage" "$workflow_path"; then
    fail_test "$workflow still allows a failed gate to advance the pipeline"
  fi
done

require_before() {
  local workflow="$1"
  local earlier="$2"
  local later="$3"
  local earlier_line later_line
  earlier_line=$(grep -n -m 1 -F "$earlier" "$WORKFLOW_DIR/$workflow" | cut -d: -f1 || true)
  later_line=$(grep -n -m 1 -F "$later" "$WORKFLOW_DIR/$workflow" | cut -d: -f1 || true)
  [ -n "$earlier_line" ] && [ -n "$later_line" ] && [ "$earlier_line" -lt "$later_line" ] \
    || fail_test "$workflow must place '$earlier' before '$later'"
}

rg -Fq 'Every required stage gate is a hard stop.' "$WORKFLOW_DIR/sliced-lane-generator.md" \
  || fail_test "generator workflow does not define hard-stop gate semantics"
rg -q -e 'workflow must stop (before the next stage|the pipeline)' "$WORKFLOW_DIR/sliced-lane-generator.md" \
  || fail_test "generator workflow does not stop after failed verification"
rg -Fq 'A failing required gate keeps the fix pass incomplete.' "$WORKFLOW_DIR/harness-fix.md" \
  || fail_test "fix workflow does not keep a failed gate from completing the fix pass"
rg -Fq 'Mark the finding `Unresolved ⚠️`' "$WORKFLOW_DIR/harness-fix.md" \
  || fail_test "fix workflow does not stop and surface an unresolvable finding"

require_before sliced-lane-generator.md "### Stage 3 — Verify Baseline" "### Stage 4 — Build the slice"
require_before sliced-lane-generator.md "### Stage 4 — Build the slice" "### Stage 5 — Exit gates"
require_before sliced-lane-generator.md "1. **Implement**" "2. **Test**"
require_before sliced-lane-generator.md "2. **Test**" "3. **Code Quality Fix**"
require_before sliced-lane-generator.md "check-acceptance-test-traceability.sh" "### Stage 6 — Update State"
rg -Fq 'bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> sliced-lane-generator orient "$FEATURE_DIR" "$FEATURE_ID"' "$WORKFLOW_DIR/sliced-lane-generator.md" \
  || fail_test "generator Stage 1 does not validate the selected slice summary"
require_before harness-fix.md "check-acceptance-test-traceability.sh" "Close: commit the fix"
require_before ../skills/bug-fixing/SKILL.md "### Stage 1 — Root Cause & Reproduction" "### Stage 3 — Implementation"

TESTING_SKILL="$APP_ROOT/.agents/skills/${HARNESS_PLATFORM}-testing/SKILL.md"
# RED reproduction is owned by the bug-fixing skill's Root Cause & Reproduction stage, not the platform testing skill.
BUG_SKILL="$HARNESS_COMMON_ROOT/.agents/skills/bug-fixing/SKILL.md"
rg -Fq 'Do not change application code in this' "$BUG_SKILL" \
  || fail_test "bug-fixing Bug Reproduction must forbid application code changes"
rg -Fq 'must exit non-zero with an assertion failure that matches the root cause' "$BUG_SKILL" \
  || fail_test "bug-fixing Bug Reproduction must require an observed RED failure"
if rg -Fq '`bug-fixing`' "$TESTING_SKILL"; then
  fail_test "${HARNESS_PLATFORM}-testing must not be a bug-fixing stage"
fi
if rg -Fq 'Test-First Authoring' "$TESTING_SKILL" || rg -Fq 'bug fixes and new behavior' "$TESTING_SKILL"; then
  fail_test "${HARNESS_PLATFORM}-testing still imposes feature-level TDD"
fi

echo "PASS: failed generator and fix gates stop the pipeline."
