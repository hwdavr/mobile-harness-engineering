#!/usr/bin/env bash

set -euo pipefail

usage() {
  echo "Usage: bash harness/scripts/print-context-index.sh --platform android|ios --feature-dir <path> --slice <id> [--json]" >&2
  echo "Prints the text of the slice's Required and excepted rules, then the index. --json prints the index only." >&2
  exit 2
}

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

sha256_file() {
  if command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | awk '{ print $1 }'
  elif command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{ print $1 }'
  else
    fail "shasum or sha256sum is required to print source hashes"
  fi
}

FEATURE_DIR=""
SLICE_ID=""
PLATFORM=""
JSON_ONLY=0

while [ "$#" -gt 0 ]; do
  case "$1" in
    --feature-dir)
      [ "$#" -ge 2 ] || usage
      FEATURE_DIR="$2"
      shift 2
      ;;
    --slice)
      [ "$#" -ge 2 ] || usage
      SLICE_ID="$2"
      shift 2
      ;;
    --platform)
      [ "$#" -ge 2 ] || usage
      PLATFORM="$2"
      shift 2
      ;;
    --json)
      JSON_ONLY=1
      shift
      ;;
    *)
      usage
      ;;
  esac
done

[ -n "$FEATURE_DIR" ] && [ -n "$SLICE_ID" ] || usage

# Rule files come from the rule registry (.agents/project-rules.yml) through resolve-rules.py;
# the platform picks the app's platform and split-rule files, so it is required.
case "$PLATFORM" in
  android|ios) ;;
  "") fail "--platform android|ios is required to resolve rule files" ;;
  *) fail "--platform must be android or ios" ;;
esac
RESOLVE_RULES="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/resolve-rules.py"
[ -f "$RESOLVE_RULES" ] || fail "missing $RESOLVE_RULES"
command -v python3 >/dev/null 2>&1 || fail "python3 is required to resolve rule files"

CONTRACT="$FEATURE_DIR/implementation-plan.md"
TEST_PLAN="$FEATURE_DIR/test-plan.md"
FEATURE_LIST="$FEATURE_DIR/feature_list.json"
TASKS="$FEATURE_DIR/tasks.md"
SUMMARY="$FEATURE_DIR/summary.md"
LEGACY=1

[ -f "$CONTRACT" ] || fail "missing $CONTRACT"
command -v jq >/dev/null 2>&1 || fail "jq is required to print the context index"
if [ ! -f "$FEATURE_LIST" ]; then
  # The slice contract is the plan's Slices table, tasks.md, and the slice's summary.md section;
  # lib/slice_plan.py renders it in the feature_list.json shape this index reads.
  LEGACY=0
  [ -f "$TASKS" ] || fail "missing $TASKS"
  FEATURE_LIST="$(mktemp "${TMPDIR:-/tmp}/slice-features.XXXXXX")"
  python3 "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib/slice_plan.py" features "$FEATURE_DIR" > "$FEATURE_LIST" \
    || fail "cannot read the slice contract (implementation-plan.md ## Slices, tasks.md, summary.md)"
else
  [ -f "$TEST_PLAN" ] || fail "missing $TEST_PLAN"
fi

jq empty "$FEATURE_LIST" 2>/dev/null || fail "$FEATURE_LIST is not valid JSON"

SLICE_COUNT=$(jq --arg id "$SLICE_ID" '[.features[]? | select(.id == $id)] | length' "$FEATURE_LIST")
case "$SLICE_COUNT" in
  0) fail "$FEATURE_LIST has no slice $SLICE_ID" ;;
  1) ;;
  *) fail "$FEATURE_LIST must contain exactly one slice $SLICE_ID" ;;
esac
SLICE_JSON=$(jq -c --arg id "$SLICE_ID" '[.features[]? | select(.id == $id)] | .[0]' "$FEATURE_LIST")
PLATFORM_VALIDATION_REQUIRED=$(jq -r 'if (.platform_validation | has("required")) then .platform_validation.required else empty end' "$FEATURE_LIST")
case "$PLATFORM_VALIDATION_REQUIRED" in
  true|false) ;;
  *) fail "$FEATURE_LIST must declare platform_validation.required as true or false" ;;
esac

RULE_ROWS=$(awk '
  /^## Rule Applicability/ { in_contract = 1; next }
  in_contract && /^## / { exit }
  in_contract && /^\| (ARCH|IMPL|TEST|SUI|L10N|NAV|API|OBS|ANL|SEC) \|/ { print }
' "$CONTRACT")

[ -n "$RULE_ROWS" ] || fail "$CONTRACT has no Rule Applicability rows"

RULE_IDS="ARCH IMPL TEST SUI L10N NAV API OBS ANL SEC"
REQUIRED_RULES=""
EXCEPTION_RULES=""
NON_APPLICABLE_RULES=""
ACTIVE_RULE_FILES=""
NAV_ACTIVE=false

# Registry lookup: common file first, then the app file for split rules; fails on a missing file.
rule_file_for_id() {
  python3 "$RESOLVE_RULES" --platform "$PLATFORM" "$@" || fail "cannot resolve rule $* for $PLATFORM"
}

for RULE_ID in $RULE_IDS; do
  RULE_COUNT=$(printf '%s\n' "$RULE_ROWS" | awk -F '|' -v id="$RULE_ID" '
    {
      value = $2
      gsub(/^[[:space:]]+|[[:space:]]+$/, "", value)
      if (value == id) count++
    }
    END { print count + 0 }
  ')
  [ "$RULE_COUNT" -eq 1 ] || fail "$CONTRACT must contain exactly one $RULE_ID rule row"

  DECISION=$(printf '%s\n' "$RULE_ROWS" | awk -F '|' -v id="$RULE_ID" '
    {
      row_id = $2
      decision = $4
      gsub(/^[[:space:]]+|[[:space:]]+$/, "", row_id)
      gsub(/^[[:space:]]+|[[:space:]]+$/, "", decision)
      if (row_id == id) print decision
    }
  ')

  case "$DECISION" in
    Required*)
      REQUIRED_RULES="${REQUIRED_RULES}${RULE_ID}\n"
      ACTIVE_RULE_FILES="${ACTIVE_RULE_FILES}$(rule_file_for_id "$RULE_ID")\n"
      [ "$RULE_ID" != "NAV" ] || NAV_ACTIVE=true
      ;;
    "Exception — approved by "*)
      EXCEPTION_RULES="${EXCEPTION_RULES}${RULE_ID}\n"
      ACTIVE_RULE_FILES="${ACTIVE_RULE_FILES}$(rule_file_for_id "$RULE_ID")\n"
      [ "$RULE_ID" != "NAV" ] || NAV_ACTIVE=true
      ;;
    "Not applicable — "*)
      NON_APPLICABLE_RULES="${NON_APPLICABLE_RULES}${RULE_ID}\n"
      ;;
    *)
      fail "$CONTRACT has an unsupported $RULE_ID decision: $DECISION"
      ;;
  esac
done

to_json_array() {
  printf '%b' "$1" | sed '/^$/d' | jq -R . | jq -sc .
}

REQUIRED_JSON=$(to_json_array "$REQUIRED_RULES")
EXCEPTION_JSON=$(to_json_array "$EXCEPTION_RULES")
NON_APPLICABLE_JSON=$(to_json_array "$NON_APPLICABLE_RULES")
ACTIVE_RULE_FILES_JSON=$(to_json_array "$ACTIVE_RULE_FILES")
STAGE_TESTING_FILES="$(rule_file_for_id TEST-PRACTICES)\n"
if [ "$(printf '%s' "$SLICE_JSON" | jq -r '.affects_ui // false')" = "true" ] \
  || [ "$(printf '%s' "$SLICE_JSON" | jq -r '.requires_visual_verification // false')" = "true" ] \
  || [ "$(printf '%s' "$SLICE_JSON" | jq -r '.production_journey.required // false')" = "true" ] \
  || [ "$PLATFORM_VALIDATION_REQUIRED" = "true" ] \
  || [ "$NAV_ACTIVE" = "true" ]; then
  STAGE_TESTING_FILES="${STAGE_TESTING_FILES}$(rule_file_for_id RUNTIME-EVIDENCE)\n"
fi
STAGE_TESTING_FILES_JSON=$(to_json_array "$STAGE_TESTING_FILES")

# The rules come first: a shortened output then loses the index, which the agent cannot continue without.
if [ "$JSON_ONLY" -eq 0 ]; then
  COMMON_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
  echo "# Rules for slice $SLICE_ID. Read all of this output; do not shorten it with head, tail, or grep."
  printf '%b' "$ACTIVE_RULE_FILES" | sed '/^$/d' | while IFS= read -r RULE_FILE; do
    printf '\n===== %s =====\n\n' "$RULE_FILE"
    cat "$COMMON_ROOT/$RULE_FILE" || fail "cannot read $RULE_FILE"
  done
  printf '\n===== Context index =====\n\n'
fi
CONTRACT_HASH=$(sha256_file "$CONTRACT")
if [ "$LEGACY" -eq 0 ]; then
  TASKS_HASH=$(sha256_file "$TASKS")
  SLICE_ANCHOR=$(printf '%s' "$SLICE_ID" | tr 'A-Z' 'a-z')
  jq -n \
    --arg slice "$SLICE_ID" \
    --arg contract_path "$CONTRACT" \
    --arg contract_hash "$CONTRACT_HASH" \
    --arg tasks_path "$TASKS" \
    --arg tasks_hash "$TASKS_HASH" \
    --arg summary_path "$SUMMARY" \
    --arg anchor "$SLICE_ANCHOR" \
    --argjson platform_validation_required "$PLATFORM_VALIDATION_REQUIRED" \
    --argjson slice_metadata "$SLICE_JSON" \
    --argjson required_rules "$REQUIRED_JSON" \
    --argjson exception_rules "$EXCEPTION_JSON" \
    --argjson non_applicable_rules "$NON_APPLICABLE_JSON" \
    --argjson active_rule_files "$ACTIVE_RULE_FILES_JSON" \
    --argjson testing_context_files "$STAGE_TESTING_FILES_JSON" \
    '{
      slice: $slice,
      authority: {
        implementation_plan: $contract_path,
        tasks: $tasks_path,
        implementation_plan_sha256: $contract_hash,
        tasks_sha256: $tasks_hash
      },
      rule_context: {
        required: $required_rules,
        exceptions: $exception_rules,
        not_applicable: $non_applicable_rules,
        files: $active_rule_files
      },
      stage_context: {
        testing: $testing_context_files
      },
      execution_flags: {
        affects_ui: $slice_metadata.affects_ui,
        requires_visual_verification: $slice_metadata.requires_visual_verification,
        platform_validation_required: $platform_validation_required,
        production_journey_required: ($slice_metadata.production_journey.required // false)
      },
      status: $slice_metadata.status,
      acceptance_test_ids: ($slice_metadata.acceptance_test_ids // []),
      source_pointers: {
        rule_applicability: "implementation-plan.md#rule-applicability",
        slice: "implementation-plan.md#slices",
        verification: "implementation-plan.md#verification-strategy",
        tasks: ("tasks.md#" + $anchor),
        slice_record: ("summary.md#slice-" + $anchor),
        load_summary: ("only the ## Slice " + $slice + " section of " + $summary_path)
      }
    }'
  exit 0
fi
TEST_PLAN_HASH=$(sha256_file "$TEST_PLAN")
FEATURE_LIST_HASH=$(sha256_file "$FEATURE_LIST")

jq -n \
  --arg slice "$SLICE_ID" \
  --arg contract_path "$CONTRACT" \
  --arg feature_list_path "$FEATURE_LIST" \
  --arg contract_hash "$CONTRACT_HASH" \
  --arg test_plan_path "$TEST_PLAN" \
  --arg test_plan_hash "$TEST_PLAN_HASH" \
  --arg feature_list_hash "$FEATURE_LIST_HASH" \
  --argjson platform_validation_required "$PLATFORM_VALIDATION_REQUIRED" \
  --argjson slice_metadata "$SLICE_JSON" \
  --argjson required_rules "$REQUIRED_JSON" \
  --argjson exception_rules "$EXCEPTION_JSON" \
  --argjson non_applicable_rules "$NON_APPLICABLE_JSON" \
  --argjson active_rule_files "$ACTIVE_RULE_FILES_JSON" \
  --argjson testing_context_files "$STAGE_TESTING_FILES_JSON" \
  '{
    slice: $slice,
    authority: {
      implementation_plan: $contract_path,
      test_plan: $test_plan_path,
      feature_list: $feature_list_path,
      implementation_plan_sha256: $contract_hash,
      test_plan_sha256: $test_plan_hash,
      feature_list_sha256: $feature_list_hash
    },
    rule_context: {
      required: $required_rules,
      exceptions: $exception_rules,
      not_applicable: $non_applicable_rules,
      files: $active_rule_files
    },
    stage_context: {
      testing: $testing_context_files
    },
    execution_flags: {
      affects_ui: $slice_metadata.affects_ui,
      requires_visual_verification: $slice_metadata.requires_visual_verification,
      platform_validation_required: $platform_validation_required,
      production_journey_required: ($slice_metadata.production_journey.required // false)
    },
    acceptance_test_ids: ($slice_metadata.acceptance_test_ids // []),
    source_pointers: {
      rule_applicability: "implementation-plan.md#rule-applicability",
      slice: ("test-plan.md#" + ($slice | ascii_downcase)),
      tasks: ("tasks.md#" + $slice),
      execution_metadata: ("feature_list.json#features[id=" + $slice + "]")
    }
  }'
