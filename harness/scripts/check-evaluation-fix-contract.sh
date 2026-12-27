#!/usr/bin/env bash
# Validates the machine-checkable boundary between harness-evaluation and
# harness-fix. Narrative reports cannot override failed gates or contradictory
# evidence.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$SCRIPT_DIR/lib/platform.sh"
. "$SCRIPT_DIR/lib/sliced-plan.sh"
harness_platform_init "$@"; shift "$HARNESS_PLATFORM_SHIFT"
# .scratch/ workspaces live in the common harness (a contract fixture sets HARNESS_PROJECT_ROOT).
PROJECT_ROOT="${HARNESS_PROJECT_ROOT:-$HARNESS_COMMON_ROOT}"
FEATURE_INPUT="${1:-}"
MODE="${2:---evaluation}"

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

if [ -z "$FEATURE_INPUT" ]; then
  echo "Usage: bash harness/scripts/check-evaluation-fix-contract.sh --platform <android|ios> <feature-directory> [--evaluation|--fix]" >&2
  exit 2
fi
[ "$MODE" = "--evaluation" ] || [ "$MODE" = "--fix" ] \
  || fail "mode must be --evaluation or --fix"

case "$FEATURE_INPUT" in
  /*)
    DOCS_DIR="$FEATURE_INPUT"
    # Callers may pass a symlink-resolved path (check-stage-artifacts.sh uses `pwd -P`).
    PROJECT_ROOT_REAL="$(cd "$PROJECT_ROOT" 2>/dev/null && pwd -P || printf '%s' "$PROJECT_ROOT")"
    case "$DOCS_DIR" in
      "$PROJECT_ROOT"/.scratch/*|"$PROJECT_ROOT_REAL"/.scratch/*) ;;
      *) fail "feature directory must stay under .scratch/" ;;
    esac
    FEATURE_DIR="${DOCS_DIR#"$PROJECT_ROOT"/}"
    ;;
  *)
    FEATURE_DIR="${FEATURE_INPUT#./}"
    case "$FEATURE_DIR" in
      .scratch/*) ;;
      *) fail "feature directory must be under .scratch/" ;;
    esac
    DOCS_DIR="$PROJECT_ROOT/$FEATURE_DIR"
    ;;
esac

case "$FEATURE_DIR" in
  *..*) fail "feature directory path must not contain '..'" ;;
esac
[ -d "$DOCS_DIR" ] || fail "feature directory does not exist: $FEATURE_DIR"

FEATURE_SLUG=$(basename "$DOCS_DIR")
FEATURE_SLUG=$(printf '%s' "$FEATURE_SLUG" | sed -E 's/^[0-9]{4}-[0-9]{2}-[0-9]{2}-//')
# Legacy: feature_list.json + test-plan.md; otherwise views of the plan's Slices table, the slice
# sections of summary.md, and the receipts (lib/slice_plan.py).
sliced_plan_views "$DOCS_DIR" || exit 1
# One review.md with '# Evaluation', '# Code Review', and '# Test Review' parts
# (harness/templates/review-template.md); a legacy workspace keeps evaluator-rubric.md and the two
# review reports.
REVIEW="$DOCS_DIR/review.md"
if [ -f "$REVIEW" ]; then
  REVIEW_PARTS="$(mktemp -d "${TMPDIR:-/tmp}/review-parts.XXXXXX")"
  trap 'rm -rf "$REVIEW_PARTS" "${SLICED_PLAN_VIEWS:-}"' EXIT
  review_part() {
    awk -v want="# $1" '$0 == want { on = 1; next } on && /^# / { exit } on { print }' "$REVIEW" > "$REVIEW_PARTS/$2"
    [ -s "$REVIEW_PARTS/$2" ] || fail "review.md has no '# $1' part (harness/templates/review-template.md)"
  }
  review_part "Evaluation" evaluation.md
  review_part "Code Review" code-review.md
  review_part "Test Review" test-review.md
  RUBRIC="$REVIEW_PARTS/evaluation.md"
  CODE_REVIEW="$REVIEW_PARTS/code-review.md"
  TEST_REVIEW="$REVIEW_PARTS/test-review.md"
  RUBRIC_LABEL="review.md # Evaluation"
  CODE_LABEL="review.md # Code Review"
  TEST_LABEL="review.md # Test Review"
else
  RUBRIC="$DOCS_DIR/evaluator-rubric.md"
  CODE_REVIEW="$DOCS_DIR/code_review_$FEATURE_SLUG.md"
  TEST_REVIEW="$DOCS_DIR/test_review_$FEATURE_SLUG.md"
  RUBRIC_LABEL="$RUBRIC"
  CODE_LABEL="$CODE_REVIEW"
  TEST_LABEL="$TEST_REVIEW"
fi
SUMMARY="$DOCS_DIR/summary.md"
PRODUCT_FILE="$(harness_product_root "$PROJECT_ROOT")/docs/product/product.md"

[ -f "$FEATURE_JSON" ] || fail "missing $FEATURE_JSON"
[ -f "$CONTRACT" ] || fail "missing $CONTRACT"
[ -f "$RUBRIC" ] || fail "missing $RUBRIC_LABEL"
[ -f "$CODE_REVIEW" ] || fail "missing $CODE_LABEL"
[ -f "$TEST_REVIEW" ] || fail "missing $TEST_LABEL"
[ -f "$SUMMARY" ] || fail "missing $SUMMARY"
jq empty "$FEATURE_JSON" 2>/dev/null || fail "$FEATURE_JSON is not valid JSON"

TRACKER_ROW=$(grep -F "[${FEATURE_DIR}/]" "$PRODUCT_FILE" | head -n 1 || true)
[ -n "$TRACKER_ROW" ] || fail "product tracker has no row for $FEATURE_DIR"
TRACKER_STATUS=$(printf '%s\n' "$TRACKER_ROW" | awk -F'|' '{print $5}' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
[ -n "$TRACKER_STATUS" ] || fail "product tracker row for $FEATURE_DIR has no status"

all_slices_passing() {
  jq -e '.features | type == "array" and length > 0 and all(.[]; .status == "passing")' \
    "$FEATURE_JSON" >/dev/null 2>&1 \
    || fail "all feature slices must be passing before review/fix completion"
}

validate_evidence() {
  local invalid bundle
  invalid=$(jq -r '
    .features[]?
    | (.evidence // [])[]?
    | select(
        ((.test_id // "") | type != "string" or length == 0) or
        ((.executed_command // "") | type != "string" or length == 0) or
        ((.result // "") | type != "string" or length == 0) or
        ((.exit_status // null) != 0) or
        (((.result // "") | ascii_downcase) | test("blocked|unavailable|skipped|stalled|terminated|failed|not run|pending"))
      )
    | .test_id // "<missing-test-id>"
  ' "$FEATURE_JSON")
  [ -z "$invalid" ] \
    || fail "passing evidence is missing fields, non-zero, or contradicts success: $(printf '%s' "$invalid" | tr '\n' ' ')"

  while IFS= read -r bundle; do
    [ -n "$bundle" ] || continue
    [ -d "$bundle" ] || fail "evidence references missing result bundle $bundle"
  done < <(jq -r '.features[]? | (.evidence // [])[]? | .result // "" | (try capture("result bundle .*?(?<path>[^[:space:]`]+[.]xcresult)(?:`|[[:space:].,;)]|$)").path) // empty' "$FEATURE_JSON")
}

validate_acceptance_evidence() {
  local feature_id acceptance_id test_id
  while IFS=$'\t' read -r feature_id acceptance_id; do
    [ -n "$feature_id" ] || continue
    if printf '%s' "$acceptance_id" | grep -Eq '^TC-[A-Za-z0-9-]+$'; then
      test_id="$acceptance_id"
    else
      test_id=$(awk -F'|' -v wanted="$acceptance_id" '
        { test_id=$2; covered_ac=$3; gsub(/^[[:space:]]+|[[:space:]]+$/, "", test_id); gsub(/^[[:space:]]+|[[:space:]]+$/, "", covered_ac) }
        covered_ac == wanted && test_id ~ /^TC-[A-Za-z0-9-]+$/ { print test_id; exit }
      ' "$CONTRACT")
    fi
    [ -n "$test_id" ] || fail "$feature_id acceptance ID $acceptance_id has no Test ID in test-plan.md"
    jq -e --arg owner "$feature_id" --arg test_id "$test_id" '
      any(.features[]? | select(.id == $owner) | (.evidence // [])[]?;
        .test_id == $test_id and .exit_status == 0)
    ' "$FEATURE_JSON" >/dev/null 2>&1 \
      || fail "$feature_id acceptance ID $acceptance_id has no successful evidence for $test_id"
  done < <(jq -r '.features[]? | .id as $id | (.acceptance_test_ids // [])[] | [$id, .] | @tsv' "$FEATURE_JSON")
}

# The evaluation verdict follows the findings, not a score: Accept (tracker 'To be human
# reviewed') only when no review records a blocking finding and every hard-gate item is Yes or
# N/A; Revise or Block (tracker 'To be fixed') must cite at least one of them. Optional Findings
# never block.
blocking_findings() {
  local required_block numbered
  required_block=$(awk '
    /^## Required Findings/ { in_section=1; next }
    in_section && /^## / { exit }
    in_section { print }
  ' "$CODE_REVIEW")
  numbered=$(printf '%s\n' "$required_block" | grep -Ec '^[0-9]+\.' || true)
  [ "$numbered" -eq 0 ] || echo "$CODE_LABEL lists $numbered Required Findings"

  local report label
  for report in "$CODE_REVIEW" "$TEST_REVIEW"; do
    if [ "$report" = "$CODE_REVIEW" ]; then label="$CODE_LABEL"; else label="$TEST_LABEL"; fi
    awk -F'|' -v label="$label" '
      /^\|/ && $0 !~ /^\|[-: |]+\|?$/ {
        for (i = 2; i < NF; i++) {
          cell = $i; gsub(/^[[:space:]]+|[[:space:]]+$/, "", cell)
          if (cell == "REVISION REQUIRED" || cell == "FAIL") { print label " has a " cell " row: " $0; break }
        }
      }
    ' "$report"
    awk -v label="$label" '
      /^## Verdict/ { in_section=1; next }
      in_section && /^## / { exit }
      in_section && /^\*\*[[:space:]]*REVISION REQUIRED/ { print label " Verdict is REVISION REQUIRED" }
    ' "$report"
  done

  awk -v label="$RUBRIC_LABEL" '
    /^## .*Hard Gate/ { in_section=1; gate=$0; sub(/^## /, "", gate); next }
    in_section && /^## / { in_section=0 }
    in_section && /:[[:space:]]*No[[:space:]]*$/ { print label " " gate " item failed: " $0 }
  ' "$RUBRIC"
}

validate_review_verdict() {
  local verdict_lines verdict blocking
  verdict_lines=$(grep -Eic '^\*\*[[:space:]]*(Accept|Revise|Block)[[:space:]]*\*\*$' "$RUBRIC" || true)
  [ "$verdict_lines" -eq 1 ] \
    || fail "$RUBRIC_LABEL must contain exactly one verdict line: **Accept**, **Revise**, or **Block**"
  verdict=$(grep -Ei '^\*\*[[:space:]]*(Accept|Revise|Block)[[:space:]]*\*\*$' "$RUBRIC" \
    | sed -E 's/^\*\*[[:space:]]*([A-Za-z]+)[[:space:]]*\*\*$/\1/' | tr '[:upper:]' '[:lower:]')
  blocking=$(blocking_findings)

  if [ "$verdict" = "accept" ]; then
    [ -z "$blocking" ] || fail "an Accept verdict cannot stand with blocking findings:
$blocking"
    [ "$TRACKER_STATUS" = "To be human reviewed" ] \
      || fail "an Accept verdict must route the tracker to 'To be human reviewed' (found '$TRACKER_STATUS')"
  else
    [ -n "$blocking" ] \
      || fail "a $verdict verdict must cite a Required Finding, a REVISION REQUIRED or FAIL row, or a failed hard-gate item; record non-blocking items under Optional Findings and Accept"
    [ "$TRACKER_STATUS" = "To be fixed" ] \
      || fail "a $verdict verdict must route the tracker to 'To be fixed' (found '$TRACKER_STATUS')"
  fi
}

validate_fix_reports() {
  local required_block numbered status_lines overlay test_verdict_block verdict_block
  required_block=$(awk '
    /^## Required Findings/ { in_section=1; next }
    in_section && /^## Verdict/ { exit }
    in_section { print }
  ' "$CODE_REVIEW")
  numbered=$(printf '%s\n' "$required_block" | grep -Ec '^[0-9]+\.' || true)
  [ "$numbered" -gt 0 ] || fail "$CODE_LABEL has no numbered Required Findings"
  status_lines=$(printf '%s\n' "$required_block" | grep -Ec '^   > \*\*Fix Status:\*\* (Fixed ✅|Won.t fix)' || true)
  [ "$status_lines" -eq "$numbered" ] \
    || fail "$CODE_LABEL has $numbered findings but only $status_lines in-report fix statuses"
  if printf '%s\n' "$required_block" | grep -Fq 'Unresolved ⚠️'; then
    fail "$CODE_LABEL still contains an Unresolved finding"
  fi

  overlay=$(awk '
    /^## Fix Status Overlay/ { in_section=1; next }
    in_section && /^## / { exit }
    in_section { print }
  ' "$TEST_REVIEW")
  printf '%s\n' "$overlay" | grep -Fq 'Fix Status' \
    || fail "$TEST_LABEL is missing the Fix Status column/overlay"
  if printf '%s\n' "$overlay" | grep -Fq 'Unresolved ⚠️'; then
    fail "$TEST_LABEL still contains an Unresolved finding"
  fi
  if printf '%s\n' "$overlay" | awk -F'|' '
    /^\|/ && $0 !~ /^\|---/ && $0 !~ /^\|[[:space:]]*Source ID/ {
      status=$3; gsub(/^[[:space:]]+|[[:space:]]+$/, "", status)
      if (status !~ /^Fixed ✅$/ && status !~ /^PASS \(unchanged\)$/ && status !~ /^Won.t fix/) bad=1
    }
    END { exit bad ? 0 : 1 }
  '; then
    fail "$TEST_LABEL contains a traceability row without an explicit passing fix status"
  fi

  verdict_block=$(awk '/^## Verdict/ { in_section=1; next } in_section && /^## / { exit } in_section { print }' "$CODE_REVIEW")
  printf '%s\n' "$verdict_block" | grep -Fq 'Fix Pass:' \
    || fail "$CODE_LABEL Verdict is missing the required Fix Pass summary"
  if printf '%s\n' "$verdict_block" | grep -Eiq 'REVISION REQUIRED|^\*\*(BLOCK|REVISE)'; then
    fail "$CODE_LABEL Verdict still reports a non-passing outcome"
  fi
  grep -Fq '## Fix Pass Summary' "$TEST_REVIEW" \
    || fail "$TEST_LABEL is missing the required Fix Pass Summary"
  test_verdict_block=$(awk '/^## Verdict/ { in_section=1; next } in_section && /^## / { exit } in_section { print }' "$TEST_REVIEW")
  if printf '%s\n' "$test_verdict_block" | grep -Eiq 'REVISION REQUIRED|^\*\*(BLOCK|REVISE)'; then
    fail "$TEST_LABEL Verdict still reports a non-passing outcome"
  fi
}

validate_fix_pass_summary() {
  # harness-fix defines a definition of done, not stages: its executed evidence lives in
  # summary.md '## Fix Pass', which must exist and carry content.
  local fix_pass
  fix_pass=$(awk '
    /^## Fix Pass[[:space:]]*$/ { in_section=1; next }
    in_section && /^## / { exit }
    in_section && NF { print }
  ' "$SUMMARY")
  [ -n "$fix_pass" ] \
    || fail "$SUMMARY has no '## Fix Pass' evidence; record each fixed finding and its verification there"
}

all_slices_passing
validate_evidence
validate_acceptance_evidence
bash "$SCRIPT_DIR/check-acceptance-test-traceability.sh" "$DOCS_DIR" --evaluate

if [ "$MODE" = "--evaluation" ]; then
  python3 "$SCRIPT_DIR/check-review-audits.py" "$DOCS_DIR" "$CODE_REVIEW" || fail "$CODE_LABEL audits are incomplete"
  validate_review_verdict
  echo "PASS: evaluation verdict, review audits, blocking-finding routing, acceptance evidence, and evidence consistency are valid."
else
  [ "$TRACKER_STATUS" = "To be human reviewed" ] \
    || fail "fix completion must route the tracker to 'To be human reviewed' (found '$TRACKER_STATUS')"
  validate_fix_reports
  validate_fix_pass_summary
  echo "PASS: fix reports, Fix Pass evidence, acceptance evidence, and tracker routing are valid."
fi
