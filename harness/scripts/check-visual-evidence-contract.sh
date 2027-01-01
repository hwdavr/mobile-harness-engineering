#!/usr/bin/env bash
# Visual evidence contract: UI appearance is approved by a conformance review (review capture at the
# Pen frame size beside the approved design, plus a structural semantics/accessibility check), never by a
# screenshot golden. Usage:
#   bash harness/scripts/check-visual-evidence-contract.sh --platform <android|ios> <workspace> [--planning|--evaluate]
#   --planning  no retired pixel-golden rows; sliced lane: exactly one final UI slice owns the review
#   --evaluate  ui_verification.json records an approved, passing review for every UI_contract state
# Designed for macOS /bin/bash (Bash 3.2).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$SCRIPT_DIR/lib/platform.sh"
. "$SCRIPT_DIR/lib/sliced-plan.sh"
harness_platform_init "$@"; shift "$HARNESS_PLATFORM_SHIFT"
FEATURE_DIR="${1:-}"
MODE="${2:---evaluate}"
# The app checkout whose test sources the review names (a contract fixture sets HARNESS_PROJECT_ROOT).
ROOT_DIR="${HARNESS_PROJECT_ROOT:-$HARNESS_APP_ROOT}"

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

if [ -z "$FEATURE_DIR" ]; then
  echo "Usage: bash harness/scripts/check-visual-evidence-contract.sh --platform <android|ios> <workspace> [--planning|--evaluate]" >&2
  exit 2
fi
[ "$MODE" = "--planning" ] || [ "$MODE" = "--evaluate" ] || fail "mode must be --planning or --evaluate"

if [ ! -f "$FEATURE_DIR/UI_contract.md" ]; then
  echo "N/A: no UI_contract.md; the change has no UI scope."
  exit 0
fi
# Legacy: feature_list.json + test-plan.md. Otherwise the Slices table in implementation-plan.md owns
# the UI flags and the owning slice's summary section holds its UI State Verification rows.
if [ -f "$FEATURE_DIR/feature_list.json" ] || grep -q '^## Slices' "$FEATURE_DIR/implementation-plan.md" 2>/dev/null; then
  sliced_plan_views "$FEATURE_DIR" || exit 1
  TEST_PLAN="$CONTRACT"
else
  FEATURE_JSON="$FEATURE_DIR/feature_list.json"
  # Where the mode keeps the UI State Verification table: a legacy test-plan.md; a bug fix's
  # summary.md (single-change plan); otherwise a fast or standard change's intent.md.
  if [ -f "$FEATURE_DIR/test-plan.md" ]; then
    TEST_PLAN="$FEATURE_DIR/test-plan.md"
  elif grep -Eq '^\*\*Lane\*\*:[[:space:]]*`?single' "$FEATURE_DIR/implementation-plan.md" 2>/dev/null; then
    TEST_PLAN="$FEATURE_DIR/summary.md"
  else
    TEST_PLAN="$FEATURE_DIR/intent.md"
  fi
fi
CONTRACT="$FEATURE_DIR/UI_contract.md"
[ -f "$TEST_PLAN" ] || fail "missing $TEST_PLAN"

for planned in "$TEST_PLAN" "$FEATURE_DIR/tasks.md"; do
  [ -f "$planned" ] || continue
  if grep -Eq '\|[[:space:]]*TC-[A-Z0-9-]*-VIS' "$planned"; then
    fail "$planned declares TC-*-VIS pixel rows; screenshot goldens are retired — plan review captures under ## UI State Verification."
  fi
  if grep -Eq '(verify|record|verifyAndRecord)RoborazziDebug' "$planned"; then
    fail "$planned plans a Roborazzi golden command; visual approval is the conformance review, not a pixel gate."
  fi
done

if [ "$MODE" = "--planning" ]; then
  if [ -f "$FEATURE_JSON" ]; then
    jq -e '.features | type == "array" and all(
      (.affects_ui | type == "boolean") and (.requires_visual_verification | type == "boolean"))' \
      "$FEATURE_JSON" >/dev/null ||
      fail "every slice must declare boolean affects_ui and requires_visual_verification fields."
    ui_count=$(jq '[.features[] | select(.affects_ui)] | length' "$FEATURE_JSON")
    owners=$(jq -r '[.features[] | select(.requires_visual_verification) | .id] | join(" ")' "$FEATURE_JSON")
    owner_count=$(jq '[.features[] | select(.requires_visual_verification)] | length' "$FEATURE_JSON")
    if [ "$ui_count" -gt 0 ] && [ "$owner_count" -ne 1 ]; then
      fail "a UI feature must name exactly one slice that owns the conformance review (requires_visual_verification); found: ${owners:-none}"
    fi
    if [ "$owner_count" -eq 1 ]; then
      last=$(jq -r '[.features[] | select(.affects_ui)] | max_by(.priority) | .id' "$FEATURE_JSON")
      [ "$owners" = "$last" ] || fail "conformance review owner $owners must be the final UI slice $last."
    fi
  fi
  echo "PASS: visual verification is planned as a conformance review."
  exit 0
fi

# A shared Android and iOS plan keys one ui_verification.json by platform and keeps one evidence
# folder per platform (the same convention as check-stage-artifacts.sh require_ui_verification);
# a legacy workspace may have ui_verification.<platform>.json.
REPORT_NAME="ui_verification.json"
EVIDENCE_ROOT="evidence/ui"
# A tagged workspace has no verification table: a report keyed by platform marks a shared change.
if grep -Eq "^#{2,3} UI State Verification — $HARNESS_PLATFORM[[:space:]]*\$" "$TEST_PLAN" ||
  { python3 "$SCRIPT_DIR/lib/test_tags.py" tagged "$FEATURE_DIR" &&
    jq -e 'has("platforms")' "$FEATURE_DIR/ui_verification.json" >/dev/null 2>&1; }; then
  EVIDENCE_ROOT="evidence/$HARNESS_PLATFORM/ui"
  [ -f "$FEATURE_DIR/ui_verification.$HARNESS_PLATFORM.json" ] && REPORT_NAME="ui_verification.$HARNESS_PLATFORM.json"
fi
REPORT="$FEATURE_DIR/$REPORT_NAME"
[ -f "$REPORT" ] || fail "missing $REPORT (record the conformance review before the slice can pass)"
args=("$CONTRACT" --test-plan "$TEST_PLAN" --report "$REPORT" --evidence-root "$EVIDENCE_ROOT" --runtime --project-root "$ROOT_DIR")
DESIGN_SYSTEM="$(harness_product_root "$ROOT_DIR")/UX/design-system/components.md"
[ -f "$DESIGN_SYSTEM" ] || fail "missing $DESIGN_SYSTEM (the Component Registry reused components are checked against)"
args+=(--design-system "$DESIGN_SYSTEM")
# A plan without a file list: reused components are checked in the source files the feature changed.
PLAN="$FEATURE_DIR/implementation-plan.md"
if [ -f "$PLAN" ] && ! grep -Eq '^### (Project Structure|UI State Stages)' "$PLAN"; then
  args+=(--plan "$PLAN")
fi
python3 "$SCRIPT_DIR/check-ui-contract.py" "${args[@]}"
echo "PASS: every UI state has an approved conformance review."
