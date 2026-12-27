#!/usr/bin/env bash
# Verifies required stage artifacts exist in a dated feature workspace before a workflow stage advances.
#
# Usage: bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> <workflow> <stage> <workspace> [feature-id]
#   workspace: .scratch/<YYYY-MM-DD>-<feature-id>/ (every lane; docs/current/ is retired)
#   harness-planning:      specify | ui-contract | ux-design | analyze | implementation-plan
#   bug-fixing:        bug-reproduction | analyze | implementation-plan | testing
#                      (legacy test-plan.md workspaces also: bug-context | ui-verification)
#   android-to-ios-migration: android-analysis (--platform ios; then the harness-planning stages)
#
# Platform facts (test paths, source checker) come from <app>/harness/platform_adapter.py.
# Relative workspaces resolve against the common harness root (or HARNESS_PROJECT_ROOT for a fixture);
# test sources resolve against the app (HARNESS_PROJECT_ROOT for a fixture).
#
# analyze             = every planning check before the package is presented for approval
#                       (intent.md Status and recorded SHA-256 values not yet required)
# implementation-plan = the same checks after approval, including the approval fields
#
# implementation-plan.md owns how the code changes and the Rule Applicability matrix. A bug fix's
# plan also holds Root Cause & Reproduction (### Reproduction Test, ### Exploratory QA Handoff) and
# ## Verification; its tests (## Tests, ## UI State Verification, ## Production Journey Boundary,
# ## Test Evidence) are written in summary.md during Testing. A sliced plan owns its Slices table and
# Verification Strategy; each slice writes its tests in its summary.md section
# (harness/scripts/lib/slice_plan.py). A workspace written before these layouts keeps test-plan.md
# (and, sliced, feature_list.json) and is checked as before.
#   sliced-lane-generator: orient (requires the slice feature-id)
#
# The specification is the change workspace (intent.md, specs/<capability>.md deltas)
# plus the implementation plan's Rule Applicability; compose-feature-spec.py assembles that view.
# Exits 0 when the stage's artifacts are present and valid, 1 otherwise, 2 on usage errors.
# Designed to run on macOS /bin/bash (Bash 3.2) — no mapfile, no arrays with set -u.

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/platform.sh
. "$SCRIPT_DIR/lib/platform.sh"
harness_platform_init "$@"; shift "$HARNESS_PLATFORM_SHIFT"
PROJECT_ROOT="${HARNESS_PROJECT_ROOT:-$HARNESS_APP_ROOT}"
WORKSPACE_ROOT="${HARNESS_PROJECT_ROOT:-$HARNESS_COMMON_ROOT}"

WORKFLOW="${1:-}"
STAGE="${2:-}"
DOCS_DIR="${3:-}"
FEATURE_ID="${4:-}"

usage() {
  echo "Usage: $0 --platform <android|ios> <workflow> <stage> <workspace> [feature-id]" >&2
  echo "  harness-planning:      specify | ui-contract | ux-design | analyze | implementation-plan" >&2
  echo "  bug-fixing:        bug-reproduction | analyze | implementation-plan | testing" >&2
  echo "                     (legacy test-plan.md workspaces also: bug-context | ui-verification)" >&2
  echo "  sliced-lane-generator: orient <workspace> <feature-id>" >&2
  echo "  android-to-ios-migration: android-analysis (--platform ios; then the harness-planning stages)" >&2
}

if [ -z "$WORKFLOW" ] || [ -z "$STAGE" ] || [ -z "$DOCS_DIR" ]; then
  usage
  exit 2
fi
if ! PROJECT_ROOT="$(cd "$PROJECT_ROOT" 2>/dev/null && pwd -P)"; then
  echo "FAIL: project root does not exist: $PROJECT_ROOT" >&2
  exit 2
fi
WORKSPACE_ROOT="$(cd "$WORKSPACE_ROOT" && pwd -P)"

case "$DOCS_DIR" in
  /*) ;;
  *) DOCS_DIR="$WORKSPACE_ROOT/$DOCS_DIR" ;;
esac

if [ ! -d "$DOCS_DIR" ]; then
  echo "FAIL: $DOCS_DIR does not exist — run the stage's skill to produce artifacts first." >&2
  exit 1
fi

DOCS_DIR="$(cd "$DOCS_DIR" && pwd -P)"
for nested in "$WORKSPACE_ROOT/android-agent-harness" "$WORKSPACE_ROOT/.harness"; do
  if [ -d "$nested" ]; then
    nested="$(cd "$nested" && pwd -P)"
    case "$DOCS_DIR" in
      "$nested"|"$nested"/*)
        echo "FAIL: stage artifacts must be under the consuming project's .scratch/; $DOCS_DIR is owned by the shared harness submodule." >&2
        exit 1
        ;;
    esac
  fi
done

WORKSPACE_NAME="$(basename "$DOCS_DIR")"
case "$(basename "$(dirname "$DOCS_DIR")")" in
  .scratch) ;;
  *)
    echo "FAIL: $DOCS_DIR is not a dated feature workspace under .scratch/ (docs/current/ is retired)." >&2
    exit 1
    ;;
esac
if ! printf '%s\n' "$WORKSPACE_NAME" | grep -Eq '^[0-9]{4}-[0-9]{2}-[0-9]{2}-[a-z0-9][a-z0-9-]*$'; then
  echo "FAIL: workspace '$WORKSPACE_NAME' must be named <YYYY-MM-DD>-<feature-id> in lowercase kebab case." >&2
  exit 1
fi

PLAN="$DOCS_DIR/implementation-plan.md"
TEST_PLAN="$DOCS_DIR/test-plan.md"
SUMMARY="$DOCS_DIR/summary.md"
# Bug fix planned on or after 2026-12-09: no test-plan.md; tests are written in summary.md.
BUG_LAYOUT=0
if [ "$WORKFLOW" = "bug-fixing" ] && [ ! -f "$TEST_PLAN" ]; then
  BUG_LAYOUT=1
fi
# The file that holds acceptance tests, UI State Verification, and the Production Journey Boundary.
TESTS_SRC="$TEST_PLAN"
[ "$BUG_LAYOUT" -eq 1 ] && TESTS_SRC="$SUMMARY"
COMPOSED_SPEC="$(mktemp "${TMPDIR:-/tmp}/composed-spec.XXXXXX")"
trap 'rm -f "$COMPOSED_SPEC"' EXIT

require_file() {
  local name="$1"
  local label="$2"
  if [ ! -f "$DOCS_DIR/$name" ]; then
    echo "FAIL: no '$name' in $DOCS_DIR ($label)." >&2
    exit 1
  fi
  echo "OK: $DOCS_DIR/$name"
}

warn_if_missing() {
  if [ ! -f "$DOCS_DIR/$1" ]; then
    echo "WARN: no '$1' in $DOCS_DIR ($2) — recommended but not required here." >&2
  fi
}

# The tracker lives in the common harness (mobile-harness-engineering/docs/product/product.md);
# a project root with its own tracker (e.g. a contract fixture) keeps using that one.
LIFECYCLE_ROOT="$WORKSPACE_ROOT"
[ -f "$LIFECYCLE_ROOT/docs/product/product.md" ] || LIFECYCLE_ROOT="$HARNESS_COMMON_ROOT"
require_tracker_row() {
  (cd "$LIFECYCLE_ROOT" && bash "$HARNESS_COMMON_SCRIPTS/check-feature-lifecycle.sh")
  if ! grep -Fq ".scratch/$WORKSPACE_NAME" "$LIFECYCLE_ROOT/docs/product/product.md" 2>/dev/null; then
    echo "FAIL: docs/product/product.md Harness Feature Tracker has no row linking .scratch/$WORKSPACE_NAME." >&2
    exit 1
  fi
  echo "OK: tracker row links .scratch/$WORKSPACE_NAME"
}

compose_spec() {
  local -a flags=()
  if [ "$WORKFLOW" = "harness-planning" ]; then
    flags+=(--require-change-spec)
  fi
  if ! python3 "$SCRIPT_DIR/compose-feature-spec.py" "$DOCS_DIR" --project-root "$WORKSPACE_ROOT" --out "$COMPOSED_SPEC" ${flags[@]+"${flags[@]}"}; then
    exit 1
  fi
}

require_specified_blocks() {
  require_file "intent.md" "change intent (what, why, constraints)"
  if grep -Fq "[NEEDS CLARIFICATION" "$COMPOSED_SPEC"; then
    echo "FAIL: the change still contains [NEEDS CLARIFICATION] markers; resolve them in intent.md Clarifications." >&2
    exit 1
  fi
  echo "OK: change specification has no open clarification markers."
}

spec_has_ui() {
  # UI scope is declared in intent.md (**UI scope**: Yes); legacy workspaces listed Screen States.
  sui_is_active "$1" || grep -Eq '^\*\*UI scope\*\*:[[:space:]]*Yes' "$DOCS_DIR/intent.md" 2>/dev/null \
    || grep -q '^## Screen States' "$1"
}

require_ui_contract() {
  local specification="$1"
  local design_system layer
  shift
  require_file "UI_contract.md" "UI state contract"
  design_system="$(harness_product_root "$WORKSPACE_ROOT")/UX/design-system"
  for layer in README.md components.md; do
    if [ ! -f "$design_system/$layer" ]; then
      echo "FAIL: UX/design-system/$layer is required for UX design." >&2
      exit 1
    fi
  done
  # Contracts approved before 2026-12-24 cite the document's former path; approved records are not rewritten.
  if ! grep -Fq -e "UX/design-system/" -e "docs/product/design_system.md" "$DOCS_DIR/UI_contract.md"; then
    echo "FAIL: $DOCS_DIR/UI_contract.md must reference UX/design-system/README.md." >&2
    exit 1
  fi
  python3 "$SCRIPT_DIR/check-ui-contract.py" "$DOCS_DIR/UI_contract.md" --spec "$specification" \
    --design-system "$design_system/components.md" "$@"
}

require_plan_rules() {
  require_file "implementation-plan.md" "implementation plan with the canonical Rule Applicability matrix"
  require_rule_applicability "$PLAN" "$1"
}

require_test_plan_mapping() {
  require_canonical_rule_reference "$TEST_PLAN" "$PLAN" "$1"
  require_required_rule_mappings "$TEST_PLAN" "$PLAN" "$1"
}

slice_layout() {
  # Sliced plan without feature_list.json: no test-plan.md; tests live in summary.md slice sections.
  [ ! -f "$DOCS_DIR/feature_list.json" ] && [ -f "$PLAN" ] && grep -q '^## Slices' "$PLAN"
}

plan_lane() {
  sed -n -E 's/^\*\*Lane\*\*:[[:space:]]*`?(single|sliced)`?.*/\1/p' "$PLAN" | head -n 1
}

require_planning_contracts() {
  if [ "$STAGE" = "analyze" ]; then
    bash "$HARNESS_COMMON_SCRIPTS/check-spec-plan-consistency.sh" "$DOCS_DIR" --project-root "$WORKSPACE_ROOT" --pre-approval
  else
    bash "$HARNESS_COMMON_SCRIPTS/check-spec-plan-consistency.sh" "$DOCS_DIR" --project-root "$WORKSPACE_ROOT"
  fi
  if [ "$(plan_lane)" = "sliced" ]; then
    # Slice contracts exist only in the sliced lane (feature_list.json, tasks.md, per-story tests).
    bash "$SCRIPT_DIR/check-platform-evidence.sh" "$DOCS_DIR" --planning
    bash "$SCRIPT_DIR/check-journey-planning-contract.sh" "$DOCS_DIR"
    bash "$SCRIPT_DIR/check-acceptance-test-traceability.sh" "$DOCS_DIR" --planning
  fi
  if spec_has_ui "$COMPOSED_SPEC"; then
    if slice_layout || [ "$BUG_LAYOUT" -eq 1 ]; then
      # How each state is verified is written during the Test stage (slice or summary.md), not approved here.
      require_ui_contract "$COMPOSED_SPEC" --plan "$PLAN"
    else
      require_ui_contract "$COMPOSED_SPEC" --plan "$PLAN" --test-plan "$TEST_PLAN"
    fi
    bash "$SCRIPT_DIR/check-visual-evidence-contract.sh" "$DOCS_DIR" --planning
  fi
}

require_testing_evidence() {
  require_file "summary.md" "stage evidence record"
  if [ "$BUG_LAYOUT" -eq 0 ]; then
    require_file "test-plan.md" "test plan"
    require_test_plan_mapping "$1"
  fi
  if sui_is_active "$COMPOSED_SPEC" || ime_is_active "$COMPOSED_SPEC"; then
    require_file "UI_contract.md" "per-state UI and IME design contract"
    python3 "$SCRIPT_DIR/check-ui-contract.py" "$DOCS_DIR/UI_contract.md" --spec "$COMPOSED_SPEC" \
      --test-plan "$TESTS_SRC" --runtime --project-root "$PROJECT_ROOT"
  fi
  nav_row="$(grep -E "^[[:space:]]*\|[[:space:]]*NAV[[:space:]]*\|" "$PLAN" | head -n 1 || true)"
  case "$nav_row" in
    *"| Required |"*) require_production_journey "$TESTS_SRC" ;;
  esac
}

require_ui_verification() {
  # A shared Android and iOS plan keys one ui_verification.json by platform and keeps one evidence
  # folder per platform; a legacy workspace may have ui_verification.<platform>.json.
  local report_name="ui_verification.json"
  local evidence_root="evidence/ui"
  if grep -Eq "^#{2,3} UI State Verification — $HARNESS_PLATFORM[[:space:]]*\$" "$TESTS_SRC" ||
    { python3 "$SCRIPT_DIR/lib/test_tags.py" tagged "$DOCS_DIR" &&
      jq -e 'has("platforms")' "$DOCS_DIR/ui_verification.json" >/dev/null 2>&1; }; then
    evidence_root="evidence/$HARNESS_PLATFORM/ui"
    [ -f "$DOCS_DIR/ui_verification.$HARNESS_PLATFORM.json" ] && report_name="ui_verification.$HARNESS_PLATFORM.json"
  fi
  require_file "UI_contract.md" "per-state UI design contract"
  require_file "$report_name" "UI conformance review report"
  bash "$SCRIPT_DIR/check-ui-verification-artifact.sh" "$DOCS_DIR" "$report_name" "$HARNESS_PLATFORM"
  python3 "$SCRIPT_DIR/check-ui-contract.py" "$DOCS_DIR/UI_contract.md" --spec "$COMPOSED_SPEC" \
    --design-system "$(harness_product_root "$WORKSPACE_ROOT")/UX/design-system/components.md" \
    --plan "$PLAN" --report "$DOCS_DIR/$report_name" --test-plan "$TESTS_SRC" \
    --evidence-root "$evidence_root" \
    --runtime --project-root "$PROJECT_ROOT"
}

require_rule_applicability() {
  local artifact="$1"
  local label="$2"
  local rule_id
  local row

  if ! grep -Fq "## Rule Applicability" "$artifact"; then
    echo "FAIL: $artifact is missing the '## Rule Applicability' section ($label)." >&2
    exit 1
  fi

  for rule_id in ARCH IMPL TEST SUI L10N NAV API OBS ANL SEC; do
    row=$(grep -E "^[[:space:]]*\|[[:space:]]*$rule_id[[:space:]]*\|" "$artifact" | head -n 1 || true)
    if [ -z "$row" ]; then
      echo "FAIL: $artifact is missing the $rule_id rule-applicability row ($label)." >&2
      exit 1
    fi
    case "$row" in
      *"| Required |"* | *"| Not applicable — "* | *"| Exception — approved by "*)
        ;;
      *)
        echo "FAIL: $artifact has no valid decision for $rule_id ($label). Use Required, Not applicable — <reason>, or Exception — approved by <user/date>." >&2
        exit 1
        ;;
    esac
  done

  echo "OK: $artifact has a complete rule-applicability contract."
}

require_canonical_rule_reference() {
  local artifact="$1"
  local specification="$2"
  local label="$3"
  local specification_reference

  specification_reference="$(basename "$specification")#rule-applicability"
  if ! grep -Fq "$specification_reference" "$artifact"; then
    echo "FAIL: $artifact is missing the canonical Rule Applicability reference '$specification_reference' ($label)." >&2
    exit 1
  fi

  echo "OK: $artifact references $specification_reference."
}

require_required_rule_mappings() {
  local artifact="$1"
  local specification="$2"
  local label="$3"
  local rule_id
  local specification_row

  for rule_id in ARCH IMPL TEST SUI L10N NAV API OBS ANL SEC; do
    specification_row=$(grep -E "^[[:space:]]*\|[[:space:]]*$rule_id[[:space:]]*\|" "$specification" | head -n 1 || true)
    case "$specification_row" in
      *"| Required |"*)
        if ! grep -Eq "^[[:space:]]*\|[[:space:]]*$rule_id[[:space:]]*\|" "$artifact"; then
          echo "FAIL: $artifact is missing the required $rule_id evidence mapping ($label)." >&2
          exit 1
        fi
        ;;
    esac
  done

  echo "OK: $artifact maps every required Rule Applicability row."
}

sui_is_active() {
  local specification="$1"
  grep -E '^[[:space:]]*\|[[:space:]]*SUI[[:space:]]*\|' "$specification" |
    grep -Eq '\|[[:space:]]*(Required|Exception — approved by)[^|]*\|'
}

ime_is_active() {
  grep -Eiq '(^|[^[:alnum:]_])IME([^[:alnum:]_]|$)|software[[:space:]-]+keyboard|WindowInsets' "$1"
}

ime_text_is_active() {
  printf '%s\n' "$1" |
    grep -Eiq '(^|[^[:alnum:]_])IME([^[:alnum:]_]|$)|software[[:space:]-]+keyboard|WindowInsets'
}

require_bug_reproduction_evidence() {
  local spec="$1"
  local summary="$2"
  local reproduction_section
  local result_line
  local reproduction_file
  local reproduction_test_method
  local test_path

  reproduction_field_line() {
    local section="$1"
    local field="$2"
    local platform_field="$field ($HARNESS_PLATFORM):"
    local generic_field="$field:"
    printf '%s\n' "$section" | awk -v platform_field="$platform_field" -v generic_field="$generic_field" '
      {
        line = $0
        sub(/^[[:space:]]*-[[:space:]]*/, "", line)
        gsub(/\*\*/, "", line)
        if (index(line, platform_field) == 1) platform_line = $0
        else if (index(line, generic_field) == 1) generic_line = $0
      }
      END {
        if (platform_line != "") print platform_line
        else if (generic_line != "") print generic_line
      }
    '
  }

  # implementation-plan.md: '### Reproduction Test' under Root Cause & Reproduction
  # (a legacy test-plan.md: '## Reproduction Test'). The section ends at the next heading of its level or above.
  reproduction_section=$(awk '
    !in_reproduction && /^##(#)? Reproduction Test/ { in_reproduction = 1; level = index($0, " ") - 1; print; next }
    in_reproduction && /^#+ / && index($0, " ") - 1 <= level { exit }
    in_reproduction { print }
  ' "$spec")
  if [ -z "$reproduction_section" ]; then
    echo "FAIL: $spec is missing a '## Reproduction Test' section (implementation-plan.md: '### Reproduction Test' under Root Cause & Reproduction)." >&2
    exit 1
  fi

  result_line=$(reproduction_field_line "$reproduction_section" "Run result")
  if [ -z "$result_line" ]; then
    result_line=$(reproduction_field_line "$reproduction_section" "Result")
  fi
  result_line=$(printf '%s\n' "$result_line" | sed -E 's/^[[:space:]]*-[[:space:]]*[^:]+:[[:space:]]*//')
  if [ -z "$result_line" ]; then
    echo "FAIL: $spec reproduction evidence must record a Run result or Result line." >&2
    exit 1
  fi
  if ! printf '%s\n' "$result_line" | rg -qi 'FAILED|RED'; then
    echo "FAIL: $spec reproduction result must record FAILED or RED evidence." >&2
    exit 1
  fi
  if printf '%s\n' "$result_line" | rg -qi 'PASSED|SUCCESSFUL'; then
    echo "FAIL: $spec reproduction result cannot claim a passing result." >&2
    exit 1
  fi

  # Legacy workspaces recorded the RED run in a hand-written summary row; the current layout's
  # gate receipt is that record.
  if [ "$BUG_LAYOUT" -eq 0 ] && ! rg -qi '^[[:space:]]*\|[[:space:]]*Bug Reproduction[[:space:]]*\|.*(Complete|RED|FAILED)' "$summary"; then
    echo "FAIL: $summary must include a completed Bug Reproduction row." >&2
    exit 1
  fi

  # A tagged workspace names no test: the reproduction test carries `repro:<workspace id>`.
  local tagged=0
  python3 "$SCRIPT_DIR/lib/test_tags.py" tagged "$DOCS_DIR" && tagged=1
  if [ "$tagged" -eq 1 ]; then
    local repro_tag repro_target
    repro_tag="repro:$(basename "$DOCS_DIR" | sed -E 's/^[0-9]{4}-[0-9]{2}-[0-9]{2}-//')"
    repro_target=$(python3 "$SCRIPT_DIR/lib/test_tags.py" find "$PROJECT_ROOT" "$repro_tag" | head -n 1)
    if [ -z "$repro_target" ]; then
      echo "FAIL: no $HARNESS_PLATFORM test is tagged $repro_tag (add the tag in a comment above the reproduction test)." >&2
      exit 1
    fi
    reproduction_file="${repro_target%%#*}"
    reproduction_test_method="${repro_target#*#}"
    test_path="$PROJECT_ROOT/$reproduction_file"
    harness_platform call reproduction_file_error "$reproduction_file" || exit 1
  else
    reproduction_file=$(reproduction_field_line "$reproduction_section" "File" |
      sed -n -E 's/^[[:space:]]*-[[:space:]]*[^:]+:[[:space:]]*`([^`]+)`.*/\1/p' |
      head -n 1)
    if [ -z "$reproduction_file" ]; then
      echo "FAIL: $spec reproduction evidence must name the test File." >&2
      exit 1
    fi

    case "$reproduction_file" in
      /*) test_path="$reproduction_file" ;;
      *) test_path="$PROJECT_ROOT/$reproduction_file" ;;
    esac
    if [ ! -f "$test_path" ]; then
      echo "FAIL: reproduction test file does not exist: $reproduction_file" >&2
      exit 1
    fi
    harness_platform call reproduction_file_error "$reproduction_file" || exit 1
    reproduction_test_method=$(reproduction_field_line "$reproduction_section" "Test name" |
      sed -n -E 's/^[[:space:]]*-[[:space:]]*[^:]+:[[:space:]]*`([^`]+)`.*/\1/p' |
      head -n 1)
    if [ -z "$reproduction_test_method" ]; then
      reproduction_test_method=$(printf '%s\n' "$reproduction_section" |
        sed -n -E 's/.*(test|method)[[:space:]]+`([A-Za-z_][A-Za-z0-9_]*)`.*/\2/p' |
        head -n 1)
    fi
  fi
  if ime_text_is_active "$reproduction_section"; then
    local production_activity
    production_activity=$(printf '%s\n' "$reproduction_section" |
      sed -n -E 's/^[[:space:]]*-[[:space:]]*\*{0,2}Production activity\*{0,2}:[[:space:]]*`([^`]+)`.*/\1/p' |
      head -n 1)
    [ "$tagged" -eq 0 ] || production_activity=$(python3 "$SCRIPT_DIR/lib/test_tags.py" entry)
    if [ -z "$production_activity" ] || [ -z "$reproduction_test_method" ]; then
      echo "FAIL: IME reproduction must declare Test name and $(harness_platform get IME_PRODUCTION_ENTRY) in Reproduction Test." >&2
      exit 1
    fi
    python3 "$HARNESS_APP_SCRIPTS/$(harness_platform get SOURCE_CHECKER)" ime-boundary \
      --project-root "$PROJECT_ROOT" --test-file "$test_path" \
      --test-method "$reproduction_test_method" --production-entry "$production_activity"
  fi
  bash "$SCRIPT_DIR/check-rendered-output-contract.sh" \
    --project-root "$PROJECT_ROOT" \
    --test-file "$test_path" \
    --test-method "$reproduction_test_method" \
    --claim "$reproduction_section"
  echo "OK: $spec records RED reproduction evidence in $reproduction_file"
}

require_production_journey() {
  local artifact="$1"
  local boundary
  local test_file
  local test_method
  local production_entry
  local return_boundary
  local post_return_assertion
  local test_path

  # A shared Android and iOS plan declares one boundary per platform
  # ("## Production Journey Boundary — <platform>"); each platform reads its own section.
  # A single generic section remains valid for single-platform plans.
  local heading_pattern="^## Production Journey Boundary[[:space:]]*\$"
  if grep -Eq "^## Production Journey Boundary — ${HARNESS_PLATFORM}[[:space:]]*\$" "$artifact"; then
    heading_pattern="^## Production Journey Boundary — ${HARNESS_PLATFORM}[[:space:]]*\$"
  fi
  boundary=$(awk -v pattern="$heading_pattern" '
    $0 ~ pattern { in_boundary = 1; next }
    in_boundary && /^## / { exit }
    in_boundary { print }
  ' "$artifact")
  if [ -z "$boundary" ]; then
    echo "FAIL: $artifact requires a '## Production Journey Boundary' section (or '## Production Journey Boundary — $HARNESS_PLATFORM') for NAV-scoped testing." >&2
    exit 1
  fi

  production_entry=$(printf '%s\n' "$boundary" | sed -n 's/^[[:space:]]*-[[:space:]]*Production entry point:[[:space:]]*`\([^`]*\)`.*/\1/p' | head -n 1)
  return_boundary=$(printf '%s\n' "$boundary" | sed -n 's/^[[:space:]]*-[[:space:]]*Return boundary:[[:space:]]*\(.*\)$/\1/p' | head -n 1)
  post_return_assertion=$(printf '%s\n' "$boundary" | sed -n 's/^[[:space:]]*-[[:space:]]*Post-return assertion:[[:space:]]*\(.*\)$/\1/p' | head -n 1)

  # A tagged workspace names the criterion, not the test: one UI test tagged with it must be the journey.
  if python3 "$SCRIPT_DIR/lib/test_tags.py" tagged "$DOCS_DIR"; then
    local covers targets target output=""
    covers=$(printf '%s\n' "$boundary" | sed -n 's/^[[:space:]]*-[[:space:]]*Covers AC:[[:space:]]*\(.*\)$/\1/p' | head -n 1)
    if [ -z "$covers" ] || [ -z "$production_entry" ] || [ -z "$return_boundary" ] || [ -z "$post_return_assertion" ]; then
      echo "FAIL: $artifact has an incomplete '## Production Journey Boundary' declaration." >&2
      echo "FAIL: declare Covers AC, Production entry point, Return boundary, and Post-return assertion." >&2
      exit 1
    fi
    targets=$(python3 "$SCRIPT_DIR/lib/test_tags.py" journey "$PROJECT_ROOT" "$covers") || exit 1
    for target in $targets; do
      if output=$(bash "$SCRIPT_DIR/check-journey-test-contract.sh" --project-root "$PROJECT_ROOT" \
        --test-file "$PROJECT_ROOT/${target%%#*}" --test-method "${target#*#}" \
        --production-entry "$production_entry" 2>&1); then
        printf '%s\n' "$output"
        return 0
      fi
    done
    printf '%s\n' "$output" >&2
    exit 1
  fi

  test_file=$(printf '%s\n' "$boundary" | sed -n 's/^[[:space:]]*-[[:space:]]*Test file:[[:space:]]*`\([^`]*\)`.*/\1/p' | head -n 1)
  test_method=$(printf '%s\n' "$boundary" | sed -n 's/^[[:space:]]*-[[:space:]]*Test method:[[:space:]]*`\([^`]*\)`.*/\1/p' | head -n 1)
  production_entry=$(printf '%s\n' "$boundary" | sed -n 's/^[[:space:]]*-[[:space:]]*Production entry point:[[:space:]]*`\([^`]*\)`.*/\1/p' | head -n 1)
  return_boundary=$(printf '%s\n' "$boundary" | sed -n 's/^[[:space:]]*-[[:space:]]*Return boundary:[[:space:]]*\(.*\)$/\1/p' | head -n 1)
  post_return_assertion=$(printf '%s\n' "$boundary" | sed -n 's/^[[:space:]]*-[[:space:]]*Post-return assertion:[[:space:]]*\(.*\)$/\1/p' | head -n 1)

  if [ -z "$test_file" ] || [ -z "$test_method" ] || [ -z "$production_entry" ] || [ -z "$return_boundary" ] || [ -z "$post_return_assertion" ]; then
    echo "FAIL: $artifact has an incomplete '## Production Journey Boundary' declaration." >&2
    echo "FAIL: declare Test file, Test method, Production entry point, Return boundary, and Post-return assertion." >&2
    exit 1
  fi

  case "$test_file" in
    /*) test_path="$test_file" ;;
    *) test_path="$PROJECT_ROOT/$test_file" ;;
  esac

  bash "$SCRIPT_DIR/check-journey-test-contract.sh" \
    --project-root "$PROJECT_ROOT" \
    --test-file "$test_path" \
    --test-method "$test_method" \
    --production-entry "$production_entry"
}

# Orient records four answers about the slice before the build (feature-orient, "Slice Check").
# Workspaces dated before SLICE_CHECK_FROM were oriented without it.
SLICE_CHECK_FROM="2026-12-28"
require_slice_check() {
  local slice="$1" workspace_date body line
  workspace_date="$(basename "$DOCS_DIR" | cut -c1-10)"
  [[ "$workspace_date" < "$SLICE_CHECK_FROM" ]] && return 0
  body=$(awk -v slice="$slice" '
    /^## / { in_slice = ($2 == "Slice" && $3 == slice); in_check = 0; next }
    in_slice && /^### / { in_check = ($0 ~ /^### Slice Check[[:space:]]*$/); if (in_check) print; next }
    in_check { print }
  ' "$SUMMARY")
  if [ -z "$body" ]; then
    echo "FAIL: summary.md '## Slice $slice' has no '### Slice Check' (feature-orient)." >&2
    exit 1
  fi
  for line in "Plan still fits" "Edge cases" "Exit readiness" "Invariants"; do
    if ! printf '%s\n' "$body" | grep -Eq "^- \*\*$line\*\*:[[:space:]]*[^<[:space:]]"; then
      echo "FAIL: the Slice Check of $slice has no answer for '$line'." >&2
      exit 1
    fi
  done
}

case "$WORKFLOW/$STAGE" in
  android-to-ios-migration/android-analysis)
    # iOS-only stage: the Android behavior map precedes the common harness-planning stages.
    if [ "$HARNESS_PLATFORM" != "ios" ]; then
      echo "FAIL: android-to-ios-migration/android-analysis runs with --platform ios." >&2
      exit 2
    fi
    require_tracker_row
    require_file "summary.md" "stage evidence record"
    require_file "android_logic_map.md" "Android-to-iOS behavior map"
    if ! grep -Eq '^\|.*\|.*(exact port|platform adaptation|deferred|out of scope).*\|' "$DOCS_DIR/android_logic_map.md"; then
      echo "FAIL: android_logic_map.md needs one table row per Android behavior with a parity decision (exact port / platform adaptation / deferred / out of scope)." >&2
      exit 1
    fi
    ;;
  sliced-lane-generator/orient)
    if [ -z "$FEATURE_ID" ]; then
      echo "FAIL: sliced-lane-generator/orient requires the selected slice id to validate its summary." >&2
      exit 2
    fi
    require_file "summary.md" "stage evidence record"
    if ! grep -Eq "^## Slice ${FEATURE_ID}([[:space:]]|$)" "$SUMMARY"; then
      echo "FAIL: summary.md has no '## Slice ${FEATURE_ID}' section (slice evidence record)." >&2
      exit 1
    fi
    require_slice_check "$FEATURE_ID"
    echo "OK: $SUMMARY ## Slice ${FEATURE_ID}"
    ;;
  harness-planning/specify)
    require_tracker_row
    require_file "summary.md" "stage evidence record"
    compose_spec
    require_specified_blocks
    ;;
  harness-planning/ui-contract|harness-planning/ux-design)
    compose_spec
    require_specified_blocks
    if spec_has_ui "$COMPOSED_SPEC"; then
      if [ "$STAGE" = "ui-contract" ]; then
        require_ui_contract "$COMPOSED_SPEC" --inventory
      else
        require_ui_contract "$COMPOSED_SPEC"
      fi
    else
      echo "N/A: intent.md declares no UI scope."
      STAGE_NA_REASON="intent.md declares no UI scope"
    fi
    ;;
  harness-planning/analyze|bug-fixing/analyze|harness-planning/implementation-plan|bug-fixing/implementation-plan)
    require_tracker_row
    require_plan_rules "$WORKFLOW implementation plan"
    compose_spec
    if [ "$WORKFLOW" = "harness-planning" ]; then
      require_specified_blocks
    fi
    if slice_layout; then
      require_file "tasks.md" "slice tasks"
      echo "OK: sliced plan — Verification Strategy in implementation-plan.md; tests are written per slice in summary.md."
    elif [ "$BUG_LAYOUT" -eq 1 ]; then
      require_file "summary.md" "stage evidence record"
      echo "OK: bug Fix Plan — Verification in implementation-plan.md; tests are written in summary.md during Testing."
    else
      require_file "test-plan.md" "test plan"
      require_test_plan_mapping "$WORKFLOW test plan"
    fi
    require_planning_contracts
    ;;
  bug-fixing/ui-verification)
    # Legacy stage; the current bug layout checks UI conformance inside the testing gate.
    require_file "implementation-plan.md" "implementation plan (Rule Applicability validated at the implementation-plan stage)"
    compose_spec
    if spec_has_ui "$COMPOSED_SPEC"; then
      require_ui_verification
    else
      echo "N/A: no UI scope; UI verification does not apply."
      STAGE_NA_REASON="no UI scope; UI verification does not apply"
    fi
    ;;
  bug-fixing/testing)
    require_file "implementation-plan.md" "implementation plan (Rule Applicability validated at the implementation-plan stage)"
    compose_spec
    require_testing_evidence "$WORKFLOW testing"
    if [ "$BUG_LAYOUT" -eq 1 ] && spec_has_ui "$COMPOSED_SPEC"; then
      require_ui_verification
    fi
    ;;
  bug-fixing/bug-context)
    if [ "$BUG_LAYOUT" -eq 1 ]; then
      echo "FAIL: bug-context is folded into the bug-reproduction gate; run 'bug-fixing bug-reproduction'." >&2
      exit 2
    fi
    require_tracker_row
    require_file "summary.md" "stage evidence record"
    require_plan_rules "bug-fixing bug context"
    if ! grep -Eq '^## Root Cause & Reproduction' "$PLAN"; then
      echo "FAIL: $PLAN is missing '## Root Cause & Reproduction' (bug context)." >&2
      exit 1
    fi
    compose_spec
    if [ -f "$TEST_PLAN" ]; then
      python3 "$HARNESS_COMMON_SCRIPTS/read-qa-bug-context.py" --project-root "$WORKSPACE_ROOT" --spec "$TEST_PLAN" --check
    fi
    ;;
  bug-fixing/bug-reproduction)
    if [ "$BUG_LAYOUT" -eq 1 ]; then
      # Root cause and RED reproduction, both in implementation-plan.md.
      require_tracker_row
      require_file "summary.md" "stage evidence record"
      require_plan_rules "bug-fixing root cause and reproduction"
      if ! grep -Eq '^## Root Cause & Reproduction' "$PLAN"; then
        echo "FAIL: $PLAN is missing '## Root Cause & Reproduction'." >&2
        exit 1
      fi
      compose_spec
      python3 "$HARNESS_COMMON_SCRIPTS/read-qa-bug-context.py" --project-root "$WORKSPACE_ROOT" --spec "$PLAN" --check
      require_bug_reproduction_evidence "$PLAN" "$SUMMARY"
    else
      require_file "summary.md" "stage evidence record"
      require_file "implementation-plan.md" "bug context (Root Cause & Reproduction)"
      require_file "test-plan.md" "test plan with the Reproduction Test"
      require_bug_reproduction_evidence "$TEST_PLAN" "$SUMMARY"
    fi
    ;;
  *)
    echo "FAIL: unknown workflow/stage '$WORKFLOW/$STAGE'." >&2
    usage
    exit 2
    ;;
esac

# A passing gate records its own stage receipt and regenerates summary.md's Stage Progress table
# (harness/scripts/record-stage.py). Gate stages without a summary row (ui-contract) record nothing.
RECEIPT_STAGE=""
RECEIPT_SCOPE=""
case "$WORKFLOW/$STAGE" in
  harness-planning/specify) RECEIPT_STAGE="Specify & Clarify" ;;
  harness-planning/ux-design) RECEIPT_STAGE="UX Design" ;;
  harness-planning/analyze) RECEIPT_STAGE="Implementation Plan & Analyze" ;;
  harness-planning/implementation-plan) RECEIPT_STAGE="Approval" ;;
  bug-fixing/*)
    # Current bug layout: three gates; analyze and ui-verification record nothing. A legacy
    # test-plan.md workspace keeps its old stage names (summary profile bug-fixing-legacy).
    if [ "$BUG_LAYOUT" -eq 1 ]; then
      case "$STAGE" in
        bug-reproduction) RECEIPT_STAGE="Root Cause & Reproduction" ;;
        implementation-plan) RECEIPT_STAGE="Fix Plan Approval" ;;
        testing) RECEIPT_STAGE="Testing" ;;
      esac
    else
      case "$STAGE" in
        bug-context) RECEIPT_STAGE="Bug Context & Root Cause" ;;
        bug-reproduction) RECEIPT_STAGE="Bug Reproduction" ;;
        analyze) RECEIPT_STAGE="Implementation Plan & Analyze" ;;
        implementation-plan) RECEIPT_STAGE="Approval" ;;
        testing) RECEIPT_STAGE="Testing" ;;
        ui-verification) RECEIPT_STAGE="UI Verification" ;;
      esac
    fi
    ;;
  android-to-ios-migration/android-analysis) RECEIPT_STAGE="Android Analysis" ;;
  sliced-lane-generator/orient) RECEIPT_STAGE="Orient"; RECEIPT_SCOPE="$FEATURE_ID" ;;
esac
if [ -n "$RECEIPT_STAGE" ]; then
  set -- --stage "$RECEIPT_STAGE" --platform "$HARNESS_PLATFORM" --source gate
  [ -n "$RECEIPT_SCOPE" ] && set -- "$@" --slice "$RECEIPT_SCOPE"
  if [ -n "${STAGE_NA_REASON:-}" ]; then
    set -- "$@" --na "$STAGE_NA_REASON"
  else
    set -- "$@" --note "gate: check-stage-artifacts.sh $WORKFLOW $STAGE" -- true
  fi
  if ! python3 "$HARNESS_COMMON_SCRIPTS/record-stage.py" "$DOCS_DIR" "$@"; then
    echo "FAIL: stage '$WORKFLOW/$STAGE' passed but its receipt could not be recorded." >&2
    exit 1
  fi
fi

echo "Stage '$WORKFLOW/$STAGE' artifacts present."
