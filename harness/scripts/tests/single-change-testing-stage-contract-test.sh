#!/usr/bin/env bash
# Contract test for the bug-fixing Testing stage gate: a legacy workspace reads test-plan.md; the
# current layout (no test-plan.md) reads summary.md for the Production Journey Boundary.

set -euo pipefail

# Platform-neutral gate contract: runs once per app platform.
if [ -z "${HARNESS_PLATFORM:-}" ]; then
  for platform in android ios; do HARNESS_PLATFORM="$platform" bash "$0" "$@" || exit 1; done
  exit 0
fi
COMMON_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
APP_ROOT="$COMMON_ROOT/$HARNESS_PLATFORM"
export HARNESS_PLATFORM
REPO_ROOT="$COMMON_ROOT"
STAGE_CHECKER="$REPO_ROOT/harness/scripts/check-stage-artifacts.sh"
FIXTURE_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/single-change-testing-stage-contract.XXXXXX")"
trap 'rm -rf "$FIXTURE_ROOT"' EXIT

fail_test() {
  echo "FAIL: $1" >&2
  exit 1
}

expect_failure() {
  local fixture="$1"
  local expected="$2"
  local output
  local exit_code
  set +e
  output=$(HARNESS_PROJECT_ROOT="$fixture" bash "$STAGE_CHECKER" \
    bug-fixing testing "$fixture/.scratch/2026-11-09-fixture" 2>&1)
  exit_code=$?
  set -e
  [ "$exit_code" -ne 0 ] || fail_test "invalid fixture unexpectedly passed: $fixture"
  printf '%s\n' "$output" | grep -Fq "$expected" || {
    echo "$output" >&2
    fail_test "output did not contain expected text '$expected'"
  }
}

create_fixture() {
  local fixture="$1"
  local sui_decision="$2"
  local nav_decision="$3"
  local ws="$fixture/.scratch/2026-11-09-fixture"
  mkdir -p "$ws" "$fixture/docs/product/requirements"
  printf '%s\n' '# Capability' '' '## Requirements' '' 'None yet.' > "$fixture/docs/product/requirements/fixture.md"
  mkdir -p "$ws/specs"
  printf '%s\n' '# fixture — Stage gate fixture' '' '**Status**: Approved — user, 2026-11-09' > "$ws/intent.md"
  printf '%s\n' '## ADDED Requirements' '' '### Requirement: FR-001 Fixture behavior' \
    'The app SHALL validate the stage.' '' '#### Scenario: AC-001 Gate runs' \
    '- **WHEN** the gate runs' '- **THEN** it validates the stage' > "$ws/specs/fixture.md"
  printf '%s\n' '# Stage Summary' '' '**Type**: bugfix' > "$ws/summary.md"
  cat > "$ws/implementation-plan.md" <<EOF
# Implementation Plan

## Rule Applicability

| Rule ID | Rule | Default | Decision for this change | Trigger / rationale | Planned evidence |
|---|---|---|---|---|---|
| ARCH | Architecture | Always | Not applicable — fixture isolates the stage gate. | Isolated fixture. | None. |
| IMPL | Implementation | Always | Not applicable — fixture isolates the stage gate. | Isolated fixture. | None. |
| TEST | Testing | Always | Required | Stage-gate regression fixture. | This test plan. |
| SUI | UI | Conditional | $sui_decision | Isolated fixture. | UI contract when required. |
| L10N | Localization | Conditional | Not applicable — fixture isolates the stage gate. | Isolated fixture. | None. |
| NAV | Navigation | Conditional | $nav_decision | Isolated fixture. | Production journey when required. |
| API | API | Conditional | Not applicable — fixture isolates the stage gate. | Isolated fixture. | None. |
| OBS | Observability | Conditional | Not applicable — fixture isolates the stage gate. | Isolated fixture. | None. |
| ANL | Analytics | Conditional | Not applicable — fixture isolates the stage gate. | Isolated fixture. | None. |
| SEC | Security | Conditional | Not applicable — fixture isolates the stage gate. | Isolated fixture. | None. |
EOF

  cat > "$ws/test-plan.md" <<'EOF'
# Test Plan

Canonical decisions: [`implementation-plan.md#rule-applicability`](implementation-plan.md#rule-applicability).

## Rule Applicability Test Mapping

| Rule | Test / evidence |
|---|---|
| TEST | Focused test-stage contract fixture. |
EOF

  if [ "$sui_decision" = "Required" ]; then
    printf '%s\n' '| SUI | UI contract and rendered state tests. |' >> "$ws/test-plan.md"
  fi
  if [ "$nav_decision" = "Required" ]; then
    printf '%s\n' '| NAV | Production-entry journey boundary. |' >> "$ws/test-plan.md"
  fi
}

VALID="$FIXTURE_ROOT/valid"
create_fixture "$VALID" "Not applicable — logic-only fixture." "Not applicable — no navigation."
HARNESS_PROJECT_ROOT="$VALID" bash "$STAGE_CHECKER" bug-fixing testing "$VALID/.scratch/2026-11-09-fixture" >/dev/null ||
  fail_test "valid logic-only legacy bug-fix Testing artifacts did not pass"

MISSING_TEST_MAPPING="$FIXTURE_ROOT/missing-test-mapping"
create_fixture "$MISSING_TEST_MAPPING" "Not applicable — logic-only fixture." "Not applicable — no navigation."
python3 - "$MISSING_TEST_MAPPING/.scratch/2026-11-09-fixture/test-plan.md" <<'PY'
from pathlib import Path
import sys
path = Path(sys.argv[1])
path.write_text("\n".join(line for line in path.read_text().splitlines() if not line.startswith("| TEST |")) + "\n")
PY
expect_failure "$MISSING_TEST_MAPPING" "missing the required TEST evidence mapping"

# Current layout: no test-plan.md; tests and the journey boundary live in summary.md.
CURRENT="$FIXTURE_ROOT/current-layout"
create_fixture "$CURRENT" "Not applicable — logic-only fixture." "Not applicable — no navigation."
rm "$CURRENT/.scratch/2026-11-09-fixture/test-plan.md"
HARNESS_PROJECT_ROOT="$CURRENT" bash "$STAGE_CHECKER" bug-fixing testing "$CURRENT/.scratch/2026-11-09-fixture" >/dev/null ||
  fail_test "a current-layout bug fix without test-plan.md did not pass Testing"

CURRENT_NAV="$FIXTURE_ROOT/current-layout-nav"
create_fixture "$CURRENT_NAV" "Not applicable — logic-only fixture." "Required"
rm "$CURRENT_NAV/.scratch/2026-11-09-fixture/test-plan.md"
expect_failure "$CURRENT_NAV" "summary.md requires a '## Production Journey Boundary' section"

MISSING_UI_CONTRACT="$FIXTURE_ROOT/missing-ui-contract"
create_fixture "$MISSING_UI_CONTRACT" "Required" "Not applicable — no navigation."
expect_failure "$MISSING_UI_CONTRACT" "no 'UI_contract.md'"

MISSING_NAV_BOUNDARY="$FIXTURE_ROOT/missing-nav-boundary"
create_fixture "$MISSING_NAV_BOUNDARY" "Not applicable — logic-only fixture." "Required"
expect_failure "$MISSING_NAV_BOUNDARY" "requires a '## Production Journey Boundary' section"

echo "PASS: bug-fixing Testing requires (legacy) test-plan mappings, the UI contract when UI applies, and production journey details (test-plan.md or summary.md) when navigation applies."
