#!/usr/bin/env bash
# Verifies that each acceptance Test ID maps to a concrete test method, an executable
# suite-scoped test command, and (where declared) a shared JSON scenario. Test paths, commands,
# and test-method rules come from the app's platform adapter (<app>/harness/platform_adapter.py).
#
# --evaluate also requires successful evidence for every test, and lists every test without it.
# Naming slices checks those slices against the app's current source. Without a slice ID, a finished
# sliced feature is checked against the app commit its slices recorded (lib/slice_plan.py finished_commit).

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
SLICE_IDS="${*:3}"
BACKTICK=$(printf '\140')

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

usage() {
  echo "Usage: bash harness/scripts/check-acceptance-test-traceability.sh --platform <android|ios> <feature-directory> [--planning|--test|--evaluate] [US-N ...]" >&2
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
    # Callers may pass a symlink-resolved path (check-stage-artifacts.sh uses `pwd -P`).
    WORKSPACE_ROOT_REAL="$(cd "$WORKSPACE_ROOT" 2>/dev/null && pwd -P || printf '%s' "$WORKSPACE_ROOT")"
    case "$FEATURE_DIR" in
      "$WORKSPACE_ROOT"/.scratch/*|"$WORKSPACE_ROOT_REAL"/.scratch/*) ;;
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

if [ -f "$FEATURE_DIR/implementation-plan.md" ] && grep -Eq '^\*\*Lane\*\*:[[:space:]]*single([[:space:]]|$)' "$FEATURE_DIR/implementation-plan.md"; then
  # Bug fix: acceptance rows in summary.md ## Tests (a legacy workspace: test-plan.md).
  [ -f "$FEATURE_DIR/test-plan.md" ] || [ -f "$FEATURE_DIR/summary.md" ] || fail "missing $FEATURE_DIR/summary.md"
  exec python3 "$SCRIPT_DIR/check-single-lane-traceability.py" "$FEATURE_DIR" "$MODE" "$PROJECT_ROOT"
fi
# Sliced lane: tests are written per slice in summary.md (a legacy workspace keeps test-plan.md and
# feature_list.json); --planning has nothing to trace until a slice has a Tests table.
if [ "$MODE" = "--evaluate" ] && [ -z "$SLICE_IDS" ]; then
  RECORDED_TESTS=$(mktemp -d "${TMPDIR:-/tmp}/recorded-tests.XXXXXX")
  trap 'rm -rf "$RECORDED_TESTS"' EXIT
  recorded_commit=$(HARNESS_PROJECT_ROOT="$PROJECT_ROOT" python3 "$SCRIPT_DIR/lib/slice_plan.py" \
    recorded-tests "$FEATURE_DIR" --output "$RECORDED_TESTS") || exit 1
  if [ -n "$recorded_commit" ]; then
    echo "Finished feature: checking the tests of its recorded $HARNESS_PLATFORM commit ${recorded_commit:0:7}."
    PROJECT_ROOT="$RECORDED_TESTS"
  fi
fi
HARNESS_PROJECT_ROOT="$PROJECT_ROOT" sliced_plan_views "$FEATURE_DIR" --tested-only || exit 1
[ -f "$CONTRACT" ] || fail "missing $CONTRACT"
[ -f "$FEATURE_JSON" ] || fail "missing $FEATURE_JSON"
if [ "$SLICED_PLAN_LEGACY" -eq 0 ] && [ "$(jq '.features | length' "$FEATURE_JSON")" -eq 0 ]; then
  [ "$MODE" = "--planning" ] || fail "no slice has a '### Tests' table in summary.md yet"
  echo "PASS: no slice tests are written yet; tests are planned per slice in summary.md."
  exit 0
fi
acceptance_section=$(sliced_plan_section "$CONTRACT" "Acceptance Test Cases") || exit 1

# An acceptance row that claims opening or navigating to a route/destination
# exercises the production navigation graph. Such a claim can only be owned by
# the named production-journey acceptance test; a callback/stub test cannot
# satisfy the outcome (see harness-retro-2026-09-05-link-tap-route-evidence).
route_open_signal_pattern='open(s|ed|ing)?[[:space:]]+(the[[:space:]]+)?(existing[[:space:]]+)?(target[[:space:]]+)?(editor[[:space:]]+)?route|navigate(s|d)?[[:space:]]+to|open(s|ed|ing)?[[:space:]]+the[[:space:]]+(target|linked|note)'

HEADER='| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |'
grep -Fq "$HEADER" <<< "$acceptance_section" \
  || fail "test-plan.md must use the acceptance table with Test file and method, Shared scenario(s), and Exact command columns"

for slice_id in $SLICE_IDS; do
  jq -e --arg id "$slice_id" 'any(.features[]?; .id == $id)' "$FEATURE_JSON" >/dev/null 2>&1 \
    || fail "slice $slice_id has no tests (summary.md '## Slice $slice_id' needs a '### Tests' table; legacy: feature_list.json)"
done

# Fields are split on a unit separator: tabs would collapse empty cells and shift the columns.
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
        print id "\037" trim($3) "\037" trim($4) "\037" trim($5) "\037" trim($6) "\037" trim($7) "\037" trim($8) "\037" trim($9)
      }
      next
    }
    in_table { in_table = 0 }
  ' <<< "$acceptance_section"
)

[ -n "$rows" ] || fail "test-plan.md has no parseable acceptance Test ID rows"

# Tagged workspaces (lib/test_tags.py) render one row per tagged test, so a Test ID may repeat.
TAGGED=0
python3 "$SCRIPT_DIR/lib/test_tags.py" tagged "$FEATURE_DIR" && TAGGED=1
seen_ids=""
checked=0
checked_slices=""
missing_evidence=0
while IFS=$'\037' read -r test_id covers_ac test_layer test_target scenarios setup assertions command; do
  [ -n "$test_id" ] || continue

  owner=$(printf '%s' "$test_id" | sed -n 's/^TC-\(US-[0-9][0-9]*\)-.*/\1/p')
  [ -n "$owner" ] || fail "$test_id must use the TC-US-N-* naming convention"
  case " ${SLICE_IDS:-$owner} " in
    *" $owner "*) ;;
    *) continue ;;
  esac

  [ "$TAGGED" -eq 0 ] || [ -n "$test_target" ] \
    || fail "$test_id: no test is tagged $covers_ac in its layer (add the criterion tag in a comment above the test)"
  seen_key="$test_id"
  [ "$TAGGED" -eq 0 ] || seen_key="$test_id $test_target"
  if printf '%s\n' "$seen_ids" | grep -Fxq "$seen_key"; then
    fail "$test_id is declared more than once in test-plan.md"
  fi
  seen_ids="$seen_ids
$seen_key"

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
  harness_platform call acceptance_command_error "$test_id" "$test_file" "$test_method" "$command" "$PROJECT_ROOT" || exit 1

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
    evidence_targets_suite=0
    while IFS= read -r evidence_command; do
      [ -n "$evidence_command" ] || continue
      if harness_platform call acceptance_evidence_matches "$test_file" "$test_method" "$evidence_command" "$PROJECT_ROOT"; then
        evidence_targets_suite=1
      fi
    done <<EOF
$evidence_commands
EOF
    if [ "$evidence_targets_suite" -eq 0 ]; then
      missing_evidence=$((missing_evidence + 1))
      if [ -n "$evidence_commands" ]; then
        echo "FAIL: $test_id has no successful evidence command scoped to $suite ($test_method)" >&2
      else
        echo "FAIL: $test_id has no successful evidence ($suite $test_method)" >&2
      fi
    fi
  fi

  checked=$((checked + 1))
  checked_slices="$checked_slices $owner"
done <<EOF
$rows
EOF

[ "$checked" -gt 0 ] || fail "no acceptance Test ID rows match the requested scope"
for slice_id in $SLICE_IDS; do
  case "$checked_slices " in
    *" $slice_id "*) ;;
    *) fail "no acceptance Test ID rows match the requested scope: $slice_id" ;;
  esac
done
[ "$missing_evidence" -eq 0 ] || fail "$missing_evidence acceptance test row(s) have no successful evidence"
echo "PASS: $checked acceptance test row(s) have valid traceability in $MODE mode."
