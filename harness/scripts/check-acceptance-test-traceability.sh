#!/usr/bin/env bash
# Verifies that each acceptance Test ID maps to a concrete test method, an executable
# suite-scoped test command, and (where declared) a shared JSON scenario. Test paths, commands,
# and test-method rules come from the app's platform adapter (<app>/harness/platform_adapter.py).

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$SCRIPT_DIR/lib/platform.sh"
. "$SCRIPT_DIR/lib/sliced-plan.sh"
harness_platform_init "$@"; shift "$HARNESS_PLATFORM_SHIFT"
# Test sources live in the app; .scratch/ workspaces live in the common harness.
# A contract fixture sets HARNESS_PROJECT_ROOT to one directory that holds both.
PROJECT_ROOT="${HARNESS_PROJECT_ROOT:-$HARNESS_APP_ROOT}"
WORKSPACE_ROOT="${HARNESS_PROJECT_ROOT:-$HARNESS_COMMON_ROOT}"
FEATURE_DIR_INPUT="${1:-}"
MODE="${2:---evaluate}"
SLICE_ID="${3:-}"
BACKTICK=$(printf '\140')

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

usage() {
  echo "Usage: bash harness/scripts/check-acceptance-test-traceability.sh --platform <android|ios> <feature-directory> [--planning|--test|--evaluate] [US-N]" >&2
  exit 2
}

[ -n "$FEATURE_DIR_INPUT" ] || usage
case "$MODE" in
  --planning|--test|--evaluate) ;;
  *) usage ;;
esac

case "$FEATURE_DIR_INPUT" in
  /*)
    FEATURE_DIR="$FEATURE_DIR_INPUT"
    case "$FEATURE_DIR" in
      "$WORKSPACE_ROOT"/.scratch/*) ;;
      *) fail "feature directory must stay under .scratch/" ;;
    esac
    ;;
  *)
    FEATURE_DIR="${FEATURE_DIR_INPUT#./}"
    case "$FEATURE_DIR" in
      .scratch/*) ;;
      *) fail "feature directory must be under .scratch/" ;;
    esac
    FEATURE_DIR="$WORKSPACE_ROOT/$FEATURE_DIR"
    ;;
esac

case "$FEATURE_DIR" in
  *..*) fail "feature directory path must not contain '..'" ;;
esac

FEATURE_JSON="$FEATURE_DIR/feature_list.json"
CONTRACT="$FEATURE_DIR/test-plan.md"
[ -f "$CONTRACT" ] || fail "missing $CONTRACT"
if [ -f "$FEATURE_DIR/implementation-plan.md" ] && grep -Eq '^\*\*Lane\*\*:[[:space:]]*single([[:space:]]|$)' "$FEATURE_DIR/implementation-plan.md"; then
  exec python3 "$SCRIPT_DIR/check-single-lane-traceability.py" "$FEATURE_DIR" "$MODE" "$PROJECT_ROOT"
fi
[ -f "$FEATURE_JSON" ] || fail "missing $FEATURE_JSON"
acceptance_section=$(sliced_plan_section "$CONTRACT" "Acceptance Test Cases") || exit 1

# An acceptance row that claims opening or navigating to a route/destination
# exercises the production navigation graph. Such a claim can only be owned by
# the named production-journey acceptance test; a callback/stub test cannot
# satisfy the outcome (see harness-retro-2026-09-05-link-tap-route-evidence).
route_open_signal_pattern='open(s|ed|ing)?[[:space:]]+(the[[:space:]]+)?(existing[[:space:]]+)?(target[[:space:]]+)?(editor[[:space:]]+)?route|navigate(s|d)?[[:space:]]+to|open(s|ed|ing)?[[:space:]]+the[[:space:]]+(target|linked|note)'

HEADER='| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |'
grep -Fq "$HEADER" <<< "$acceptance_section" \
  || fail "test-plan.md must use the acceptance table with Test file and method, Shared scenario(s), and Exact command columns"

if [ -n "$SLICE_ID" ]; then
  jq -e --arg id "$SLICE_ID" 'any(.features[]?; .id == $id)' "$FEATURE_JSON" >/dev/null 2>&1 \
    || fail "feature_list.json has no slice $SLICE_ID"
fi

rows=$(
  awk -F'|' '
    function trim(value) { gsub(/^[[:space:]]+|[[:space:]]+$/, "", value); return value }
    /^\|[[:space:]]*Test ID[[:space:]]*\|[[:space:]]*Covers AC[[:space:]]*\|[[:space:]]*Test layer[[:space:]]*\|[[:space:]]*Test file and method[[:space:]]*\|[[:space:]]*Shared scenario\(s\)[[:space:]]*\|[[:space:]]*Setup and action[[:space:]]*\|[[:space:]]*Required assertions[[:space:]]*\|[[:space:]]*Exact command[[:space:]]*\|[[:space:]]*$/ {
      in_table = 1
      next
    }
    in_table && /^\|---/ { next }
    in_table && /^\|/ {
      id = trim($2)
      if (id ~ /^TC-US-[0-9]+-/) {
        print id "\t" trim($3) "\t" trim($4) "\t" trim($5) "\t" trim($6) "\t" trim($7) "\t" trim($8) "\t" trim($9)
      }
      next
    }
    in_table { in_table = 0 }
  ' <<< "$acceptance_section"
)

[ -n "$rows" ] || fail "test-plan.md has no parseable acceptance Test ID rows"

seen_ids=""
checked=0
while IFS=$'\t' read -r test_id covers_ac test_layer test_target scenarios setup assertions command; do
  [ -n "$test_id" ] || continue

  owner=$(printf '%s' "$test_id" | sed -n 's/^TC-\(US-[0-9][0-9]*\)-.*/\1/p')
  [ -n "$owner" ] || fail "$test_id must use the TC-US-N-* naming convention"
  if [ -n "$SLICE_ID" ] && [ "$owner" != "$SLICE_ID" ]; then
    continue
  fi

  if printf '%s\n' "$seen_ids" | grep -Fxq "$test_id"; then
    fail "$test_id is declared more than once in test-plan.md"
  fi
  seen_ids="$seen_ids
$test_id"

  [ -n "$covers_ac" ] || fail "$test_id has no covered acceptance criterion"
  [ -n "$test_layer" ] || fail "$test_id has no test layer"
  [ -n "$setup" ] || fail "$test_id has no setup and action"
  [ -n "$assertions" ] || fail "$test_id has no required assertions"
  [ -n "$command" ] || fail "$test_id has no exact command"

  target=$(printf '%s' "$test_target" | sed "s/^$BACKTICK//; s/$BACKTICK$//")
  test_file="${target%%#*}"
  test_method="${target#*#}"
  [ "$test_file" != "$target" ] && [ -n "$test_method" ] \
    || fail "$test_id must declare Test file and method as $(harness_platform get ACCEPTANCE_TARGET_EXAMPLE)"
  harness_platform call acceptance_target_error "$test_id" "$test_file" || exit 1
  case "$test_file" in
    *..*|/*) fail "$test_id test file path must stay inside the repository" ;;
  esac
  printf '%s' "$test_method" | grep -Eq '^[A-Za-z_][A-Za-z0-9_]*$' \
    || fail "$test_id has an invalid $(harness_platform get LANGUAGE) test method '$test_method'"

  suite=$(basename "$test_file"); suite="${suite%.*}"
  command=$(printf '%s' "$command" | sed "s/^$BACKTICK//; s/$BACKTICK$//")
  harness_platform call acceptance_command_error "$test_id" "$test_file" "$test_method" "$command" || exit 1

  scenario_paths=$(printf '%s' "$scenarios" | grep -oE 'sharedContracts/test-scenarios/[A-Za-z0-9_.-]+\.json' || true)
  if [ -z "$scenario_paths" ]; then
    printf '%s' "$scenarios" | grep -Eq '^N/A[[:space:]]+—[[:space:]]+no API$' \
      || fail "$test_id Shared scenario(s) must list sharedContracts/test-scenarios/*.json or say 'N/A — no API'"
  fi

  jq -e --arg owner "$owner" --arg test_id "$test_id" '
    any(.features[]?; .id == $owner and ((.acceptance_test_ids // []) | index($test_id)))
  ' "$FEATURE_JSON" >/dev/null 2>&1 \
    || fail "$test_id is missing from $owner acceptance_test_ids in feature_list.json"

  signal_text="$setup $assertions"
  if printf '%s' "$signal_text" | grep -Eiq "$route_open_signal_pattern"; then
    journey_owner=$(jq -r --arg owner "$owner" '
      .features[]? | select(.id == $owner) | .production_journey.acceptance_test_id // empty
    ' "$FEATURE_JSON")
    [ "$test_id" = "$journey_owner" ] \
      || fail "$test_id claims an open/navigate-to-route outcome but is not the named production-journey owner ($owner.production_journey.acceptance_test_id)"
  fi

  if [ "$MODE" != "--planning" ]; then
    source_file="$PROJECT_ROOT/$test_file"
    [ -f "$source_file" ] || fail "$test_id declared test source is missing: $test_file"

    harness_platform call test_method_source_error "$PROJECT_ROOT" "$test_id" "$test_file" "$test_method" || exit 1
    method_source=$(harness_platform call test_method_source "$PROJECT_ROOT" "$test_file" "$test_method")
    bash "$SCRIPT_DIR/check-rendered-output-contract.sh" \
      --project-root "$PROJECT_ROOT" \
      --test-file "$source_file" \
      --test-method "$test_method" \
      --claim "$signal_text"
    while IFS= read -r scenario_path; do
      [ -n "$scenario_path" ] || continue
      { [ -f "$PROJECT_ROOT/$scenario_path" ] || [ -f "$WORKSPACE_ROOT/$scenario_path" ]; } \
        || fail "$test_id declared shared scenario is missing: $scenario_path"
      scenario_name=$(basename "$scenario_path")
      printf '%s' "$method_source" | grep -Fq "$scenario_name" \
        || fail "$test_id method $test_file#$test_method does not reference declared shared scenario $scenario_name"
    done <<EOF
$scenario_paths
EOF
  fi

  if [ "$MODE" = "--evaluate" ]; then
    evidence_commands=$(jq -r --arg owner "$owner" --arg test_id "$test_id" '
      .features[]
      | select(.id == $owner)
      | (.evidence // [])[]?
      | select(type == "object" and .test_id == $test_id and .exit_status == 0)
      | .executed_command // empty
    ' "$FEATURE_JSON")
    [ -n "$evidence_commands" ] || fail "$test_id has no successful evidence in feature_list.json"
    evidence_targets_suite=0
    while IFS= read -r evidence_command; do
      [ -n "$evidence_command" ] || continue
      if harness_platform call acceptance_evidence_matches "$test_file" "$test_method" "$evidence_command"; then
        evidence_targets_suite=1
      fi
    done <<EOF
$evidence_commands
EOF
    [ "$evidence_targets_suite" -eq 1 ] \
      || fail "$test_id has no successful evidence command scoped to $suite"
  fi

  checked=$((checked + 1))
done <<EOF
$rows
EOF

[ "$checked" -gt 0 ] || fail "no acceptance Test ID rows match the requested scope"
echo "PASS: $checked acceptance test row(s) have valid traceability in $MODE mode."
