#!/usr/bin/env bash
# Validates the platform capability contract and, during evaluation, its real
# on-device boundary evidence (Android instrumented tests, iOS XCUITest). This is intentionally
# strict: missing devices, models, runtimes, or real boundary tests must not become passing evidence.
# Test paths and runner commands come from <app>/harness/platform_adapter.py.

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$SCRIPT_DIR/lib/platform.sh"
. "$SCRIPT_DIR/lib/sliced-plan.sh"
harness_platform_init "$@"; shift "$HARNESS_PLATFORM_SHIFT"
PROJECT_ROOT="${HARNESS_PROJECT_ROOT:-$HARNESS_APP_ROOT}"

FEATURE_DIR="${1:-}"
MODE="${2:---evaluate}"
SLICE_FLAG="${3:-}"
SLICE_ID="${4:-}"

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

if [ -z "$FEATURE_DIR" ]; then
  echo "Usage: bash harness/scripts/check-platform-evidence.sh --platform <android|ios> <feature-directory> [--planning|--evaluate] [--slice <slice-id>]" >&2
  exit 2
fi

if [ "$MODE" != "--planning" ] && [ "$MODE" != "--evaluate" ]; then
  echo "Usage: bash harness/scripts/check-platform-evidence.sh --platform <android|ios> <feature-directory> [--planning|--evaluate] [--slice <slice-id>]" >&2
  exit 2
fi

if [ -n "$SLICE_FLAG" ] && { [ "$SLICE_FLAG" != "--slice" ] || [ -z "$SLICE_ID" ]; }; then
  echo "Usage: bash harness/scripts/check-platform-evidence.sh --platform <android|ios> <feature-directory> [--planning|--evaluate] [--slice <slice-id>]" >&2
  exit 2
fi

# Legacy: feature_list.json + test-plan.md; otherwise the implementation-plan.md platform contract
# and the slice tests in summary.md, read through lib/slice_plan.py.
sliced_plan_views "$FEATURE_DIR" || exit 1

[ -f "$FEATURE_JSON" ] || fail "missing $FEATURE_JSON"
[ -f "$CONTRACT" ] || fail "missing $CONTRACT"

jq -e '.platform_validation | type == "object"' "$FEATURE_JSON" >/dev/null \
  || fail "feature_list.json must declare a platform_validation object"

POLICY=$(jq -r '.platform_validation.unsupported_environment_policy // empty' "$FEATURE_JSON")
[ "$POLICY" = "fail_loudly" ] \
  || fail "platform_validation.unsupported_environment_policy must be fail_loudly"

REQUIRED=$(jq -r 'if (.platform_validation | has("required")) then .platform_validation.required else empty end' "$FEATURE_JSON")
if [ "$REQUIRED" != "true" ] && [ "$REQUIRED" != "false" ]; then
  fail "platform_validation.required must be boolean"
fi

# Non-platform features need no matrix artifact: the JSON declaration plus a
# reason is the whole contract. The platform capability matrix is generated
# only for platform-bound features, where API rows and a real boundary test
# are the edge case.
if [ "$REQUIRED" = "false" ]; then
  REASON=$(jq -r '.platform_validation.reason // empty' "$FEATURE_JSON")
  [ -n "$REASON" ] || fail "non-platform feature must explain why platform validation is not required"
  echo "PASS: platform validation is explicitly not required: $REASON"
  exit 0
fi

MATRIX_RELATIVE=$(jq -r '.platform_validation.capability_matrix // empty' "$FEATURE_JSON")
[ -n "$MATRIX_RELATIVE" ] || fail "platform_validation.capability_matrix is required for platform-bound features"

MATRIX="$FEATURE_DIR/$MATRIX_RELATIVE"
if [ "$MATRIX_RELATIVE" = "implementation-plan.md#platform-capability-matrix" ]; then
  MATRIX="$SLICED_PLAN_VIEWS/platform-capability-matrix.md"
fi
[ -f "$MATRIX" ] || fail "platform capability matrix is missing: $MATRIX"

grep -Fq "# Platform Capability Matrix" "$MATRIX" \
  || fail "platform matrix must contain '# Platform Capability Matrix'"
grep -Fq "## Runtime Matrix" "$MATRIX" \
  || fail "platform matrix must contain '## Runtime Matrix'"
grep -Fq "## Unsupported Environment Policy" "$MATRIX" \
  || fail "platform matrix must contain '## Unsupported Environment Policy'"
grep -Eiq 'minimum[[:space:]_-]*api|minSdk' "$MATRIX" \
  || fail "platform matrix must declare the minimum API"
grep -Eiq 'target[[:space:]_-]*api|targetSdk' "$MATRIX" \
  || fail "platform matrix must declare the target API"
grep -Eiq 'API[[:space:]_-]*[0-9]+' "$MATRIX" \
  || fail "platform matrix must contain explicit API-level rows"
grep -Eiq 'fail_loudly|fail loudly|non-zero|nonzero|blocked|revise' "$MATRIX" \
  || fail "platform matrix must define a loud failure policy"

# A second runtime is justified by a version-dependent code path, never by default: when a Runtime
# Matrix lists more than one runtime, each minimum-runtime row names its version-specific reason.
python3 - "$MATRIX" <<'PY' || exit 1
import re, sys

lines = open(sys.argv[1], encoding="utf-8").read().splitlines()
minimum, table, tables = None, None, []
for line in lines:
    found = re.search(r"Minimum[ _-]*API:\s*`?([^;`\n]+)", line, re.I)
    if found:
        minimum = found.group(1).strip()
    if re.match(r"#+\s*Runtime Matrix", line):
        table = []
        tables.append((minimum, table))
    elif line.startswith("#"):
        table = None
    elif table is not None and line.lstrip().startswith("|"):
        table.append([c.strip() for c in line.strip().strip("|").split("|")])

for minimum, rows in tables:
    header, body = (rows[0] if rows else []), [r for r in rows[2:] if r]
    runtimes = {r[0] for r in body}
    if len(runtimes) < 2 or not minimum:
        continue
    names = [h.lower() for h in header]
    col = names.index("version-specific reason") if "version-specific reason" in names else None
    pattern = r"(?<![\w.])" + re.escape(minimum) + r"(?![\w.])"
    for row in body:
        if re.search(pattern, row[0]) and (col is None or col >= len(row) or row[col] in ("", "-", "—")):
            print(f"FAIL: Runtime Matrix lists more than one runtime; the minimum-runtime row '{row[0]}' needs a "
                  "'Version-specific reason' naming the version-gated code path or OS behavior difference "
                  "(otherwise test the target runtime only)", file=sys.stderr)
            sys.exit(1)
PY

REAL_REQUIRED=$(jq -r '.platform_validation.real_boundary_test_required // empty' "$FEATURE_JSON")
[ "$REAL_REQUIRED" = "true" ] \
  || fail "platform-bound feature must require a real platform boundary test"

REAL_TEST_IDS=$(jq -r '.platform_validation.real_boundary_test_ids[]? // empty' "$FEATURE_JSON")
[ -n "$REAL_TEST_IDS" ] \
  || fail "platform-bound feature must declare real_boundary_test_ids"

REAL_TEST_FILES=$(jq -r --arg platform "$HARNESS_PLATFORM" '
  .platform_validation
  | if has("platform_targets") then
      .platform_targets[$platform]
      | select(type == "array" and all(.[]; type == "string" and length > 0))
    else .real_boundary_test_files end
  | .[]? // empty
' "$FEATURE_JSON") || fail "feature_list.json has invalid real boundary test files for $HARNESS_PLATFORM"
# A tagged workspace takes the files from the tagged tests, which do not exist yet at planning.
[ -n "$REAL_TEST_FILES" ] ||
  { [ "$MODE" = "--planning" ] && python3 "$SCRIPT_DIR/lib/test_tags.py" tagged "$FEATURE_DIR"; } \
  || fail "platform-bound feature must declare real_boundary_test_files or real boundary test files for $HARNESS_PLATFORM in platform_targets"

REAL_SIGNAL=$(jq -r '.platform_validation.real_boundary_test_signal // empty' "$FEATURE_JSON")
[ -n "$REAL_SIGNAL" ] \
  || fail "platform-bound feature must declare real_boundary_test_signal"
# The signal is a case-insensitive `grep -E` pattern matched against each real-boundary test source,
# for example "MainActivity|GLOBAL_ACTION_BACK". A sentence never matches test code.
case "$REAL_SIGNAL" in
  *", "*|*" and "*|*" or "*)
    fail "real_boundary_test_signal looks like prose ($REAL_SIGNAL); declare a grep -E pattern of identifiers that appear in the real-boundary test source, e.g. MainActivity|GLOBAL_ACTION_BACK" ;;
esac
signal_status=0
printf '' | grep -Eiq -- "$REAL_SIGNAL" 2>/dev/null || signal_status=$?
[ "$signal_status" -le 1 ] \
  || fail "real_boundary_test_signal is not a valid grep -E pattern: $REAL_SIGNAL"

if [ -n "$SLICE_ID" ]; then
  jq -e --arg id "$SLICE_ID" '.features[]? | select(.id == $id)' "$FEATURE_JSON" >/dev/null \
    || fail "feature_list.json has no slice with id $SLICE_ID"
fi

if [ "$MODE" = "--planning" ]; then
  echo "PASS: platform capability matrix and planned real-boundary test contract are present."
  exit 0
fi

acceptance_section=$(sliced_plan_section "$CONTRACT" "Acceptance Test Cases") || exit 1

if [ -n "$SLICE_ID" ]; then
  # A slice answers only for the real-boundary tests it owns (its acceptance_test_ids). Boundary tests owned
  # by later slices, and the files that hold them, are evaluated when those slices run and by the
  # full-feature evaluation (no --slice), which stays strict.
  OWNED_TEST_IDS=""
  while IFS= read -r test_id; do
    [ -n "$test_id" ] || continue
    if jq -e --arg id "$SLICE_ID" --arg test_id "$test_id" \
      '.features[]? | select(.id == $id) | (.acceptance_test_ids // []) | index($test_id) != null' \
      "$FEATURE_JSON" >/dev/null; then
      OWNED_TEST_IDS="${OWNED_TEST_IDS}${test_id}"$'\n'
    fi
  done <<EOF
$REAL_TEST_IDS
EOF

  if [ -z "$OWNED_TEST_IDS" ]; then
    echo "PASS: slice $SLICE_ID does not own a declared real platform boundary test; full-feature evidence is deferred."
    exit 0
  fi

  # The declared test files that belong to the owned tests are the ones named in their test-plan rows.
  OWNED_TEST_FILES=""
  while IFS= read -r test_id; do
    [ -n "$test_id" ] || continue
    OWNED_ROW=$(grep -F "| $test_id |" <<< "$acceptance_section" || true)
    for candidate in $(printf '%s\n' "$OWNED_ROW" | grep -oE "$(harness_platform get REAL_BOUNDARY_TEST_FILE_PATTERN)" || true); do
      if printf '%s\n' "$REAL_TEST_FILES" | grep -Fxq "$candidate"; then
        OWNED_TEST_FILES="${OWNED_TEST_FILES}${candidate}"$'\n'
      fi
    done
  done <<EOF
$OWNED_TEST_IDS
EOF
  [ -n "$OWNED_TEST_FILES" ] \
    || fail "no declared real_boundary_test_files appear in the test-plan rows of slice $SLICE_ID's real boundary tests"

  REAL_TEST_IDS="$OWNED_TEST_IDS"
  REAL_TEST_FILES="$OWNED_TEST_FILES"
fi

# Evaluation is stricter than planning. A required row that has not been
# executed is a failure, including rows described as skipped or unavailable.
if grep -Eiq '\|[[:space:]]*(pending|unavailable|blocked|skipped|not verified|unverified)[[:space:]]*\|' "$MATRIX"; then
  fail "platform matrix contains pending/unavailable/blocked/skipped runtime evidence; unsupported environments must fail loudly"
fi

BOUNDARY_ROW_RULES="$(harness_platform call real_boundary_rules)"
BOUNDARY_EVIDENCE_PATTERN="$(harness_platform get REAL_BOUNDARY_EVIDENCE_PATTERN)"
while IFS= read -r test_id; do
  [ -n "$test_id" ] || continue

  CONTRACT_ROW=$(grep -F "| $test_id |" <<< "$acceptance_section" || true)
  [ -n "$CONTRACT_ROW" ] || fail "real platform test $test_id is not declared in test-plan.md"
  while IFS=$'\t' read -r rule_flags rule_pattern rule_message; do
    [ -n "$rule_flags" ] || continue
    printf '%s\n' "$CONTRACT_ROW" | grep "$rule_flags" -- "$rule_pattern" \
      || fail "${rule_message//\{test_id\}/$test_id}"
  done <<RULES
$BOUNDARY_ROW_RULES
RULES

  EVIDENCE_COUNT=$(jq --arg id "$test_id" --arg runner "$BOUNDARY_EVIDENCE_PATTERN" '[.features[]?.evidence[]? | select(type == "object" and .test_id == $id and .exit_status == 0 and ((.executed_command // "") | test($runner)))] | length' "$FEATURE_JSON")
  [ "$EVIDENCE_COUNT" -gt 0 ] \
    || fail "real platform test $test_id has no successful direct-runner evidence"
done <<EOF
$REAL_TEST_IDS
EOF

# A UI test may reach the app through its base class, so the signal can sit in a superclass declared beside it.
has_real_signal() {
  local file="$1" parent _depth
  for _depth in 1 2 3 4; do
    grep -Eiq -- "$REAL_SIGNAL" "$file" && return 0
    parent=$(sed -nE 's/^[^/]*class [A-Za-z0-9_]+ *(\(\))? *: *([A-Za-z0-9_]+).*/\2/p' "$file" | head -n 1)
    [ -n "$parent" ] || return 1
    file=$(grep -lE "class $parent([^A-Za-z0-9_]|$)" "$(dirname "$file")"/*."${file##*.}" 2>/dev/null | head -n 1)
    [ -n "$file" ] || return 1
  done
  return 1
}
while IFS= read -r test_file; do
  [ -n "$test_file" ] || continue
  harness_platform call real_boundary_test_file_error "$test_file" || exit 1
  # Declared paths are app-relative; a fixture may also hold them beside the workspace.
  for base in "$PROJECT_ROOT" "$FEATURE_DIR"; do
    if [ ! -f "$test_file" ] && [ -f "$base/$test_file" ]; then
      test_file="$base/$test_file"
    fi
  done
  [ -f "$test_file" ] || fail "declared real platform test file is missing: $test_file"
  has_real_signal "$test_file" \
    || fail "real platform test $test_file has no real-platform signal ($REAL_SIGNAL); fake-only tests cannot satisfy the gate"
  if grep -Eiq 'FakeTranscriptRecognizer|FakeSpeechRecognizer|fake[[:space:]_-]*recogn' "$test_file" \
      && ! grep -Eiq "$REAL_SIGNAL" "$test_file"; then
    fail "real platform test $test_file is fake-only"
  fi
done <<EOF
$REAL_TEST_FILES
EOF

echo "PASS: platform matrix, loud unsupported-environment policy, and real platform boundary evidence are present."
