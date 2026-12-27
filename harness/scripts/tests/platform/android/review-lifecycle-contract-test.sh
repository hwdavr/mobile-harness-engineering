#!/usr/bin/env bash

set -euo pipefail

# Ported from the android app: exercises the common gate with --platform android.
COMMON_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../../.." && pwd)"
APP_ROOT="$COMMON_ROOT/android"
export HARNESS_PLATFORM=android
REPO_ROOT="$COMMON_ROOT"
VALIDATOR="$REPO_ROOT/harness/scripts/check-evaluation-fix-contract.sh"
FIXTURE_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/review-lifecycle-test.XXXXXX")
trap 'rm -rf "$FIXTURE_ROOT"' EXIT

fail_test() {
  echo "FAIL: $1" >&2
  exit 1
}

expect_failure() {
  local expected="$1"
  shift
  local output
  if output=$(HARNESS_PROJECT_ROOT="$FIXTURE_ROOT" "$@" 2>&1); then
    fail_test "validator unexpectedly accepted fixture"
  fi
  printf '%s\n' "$output" | grep -Fq "$expected" || {
    echo "$output" >&2
    fail_test "validator did not report '$expected'"
  }
}

FEATURE_DIR="$FIXTURE_ROOT/.scratch/2026-08-29-fixture"

write_tracker() {
  local status="$1"
  mkdir -p "$FEATURE_DIR" "$FIXTURE_ROOT/docs/product"
  printf '%s\n' \
    '# Fixture' \
    '<!-- HARNESS_TRACKER_START -->' \
    '| ID | Feature | Workspace | Status | Updated | Notes |' \
    '|---|---|---|---|---|---|' \
    "| fixture | Fixture | [.scratch/2026-08-29-fixture/](../../.scratch/2026-08-29-fixture/) | $status | 2026-08-30 | Contract fixture |" \
    '<!-- HARNESS_TRACKER_END -->' \
    > "$FIXTURE_ROOT/docs/product/product.md"
}

write_feature() {
  local result_text="${1:-1 test passed}"
  local status="${2:-passing}"
  mkdir -p "$FEATURE_DIR" "$FIXTURE_ROOT/app/src/test/com/example/fixture"
  cat > "$FEATURE_DIR/feature_list.json" <<JSON
{
  "features": [{
    "id": "US-1",
    "status": "$status",
    "acceptance_test_ids": ["TC-US-1-01"],
    "evidence": [{
      "test_id": "TC-US-1-01",
      "executed_command": "./gradlew testDebugUnitTest --tests com.example.fixture.FixtureTest",
      "exit_status": 0,
      "result": "$result_text"
    }]
  }]
}
JSON
  printf '%s\n' \
    '# Sprint Contract' \
    '' \
    '| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |' \
    '|---|---|---|---|---|---|---|---|' \
    '| TC-US-1-01 | AC-US-1-01 | JVM unit | app/src/test/com/example/fixture/FixtureTest.kt#primaryAcceptance | N/A — no API | Run fixture behavior. | Fixture expectation passes. | ./gradlew testDebugUnitTest --tests com.example.fixture.FixtureTest |' \
    > "$FEATURE_DIR/test-plan.md"
  cat > "$FIXTURE_ROOT/app/src/test/com/example/fixture/FixtureTest.kt" <<'EOF'
package com.example.fixture

import org.junit.Test

class FixtureTest {
    @Test
    fun primaryAcceptance() {
        check(true)
    }
}
EOF
  printf '%s\n' '# Evaluator Rubric' > "$FEATURE_DIR/evaluator-rubric.md"
  printf '%s\n' '# Code Review' > "$FEATURE_DIR/code_review_fixture.md"
  printf '%s\n' '# Test Review' > "$FEATURE_DIR/test_review_fixture.md"
  printf '%s\n' '# Summary' > "$FEATURE_DIR/summary.md"
  rm -f "$FEATURE_DIR/evidence/stage-receipts.jsonl"
}

write_valid_evaluator_rubric() {
  local verdict="${1:-Accept}"
  cat > "$FEATURE_DIR/evaluator-rubric.md" <<EOF
# Evaluator Rubric

## Platform Hard Gate

- Platform Capability Matrix present in the plan's platform contract: N/A
- Real instrumented platform-boundary test passed: N/A

## Rule Applicability Hard Gate

- Complete approved matrix exists in the feature specification: Yes
- The Code Review part includes all ten reconciliation rows: Yes

## Verdict

**$verdict**
EOF
}

# Evaluation-mode reports: no blocking finding, one optional finding that must not block.
write_clean_review_reports() {
  cat > "$FEATURE_DIR/code_review_fixture.md" <<'EOF'
# Code Review

| Check | Exit code | Result |
|---|---:|---|
| Unit + integration tests | 0 | PASS |

## Required Findings

None

## Optional Findings

- Fixture.kt:1 — a clearer name would help.

## Verdict

**APPROVED**
EOF
  cat > "$FEATURE_DIR/test_review_fixture.md" <<'EOF'
# Test Review

| Source ID | Acceptance Test ID | Result |
|---|---|---|
| AC-US-1-01 | TC-US-1-01 | PASS |

## Optional Findings

None

## Verdict

**APPROVED**
EOF
}

add_required_finding() {
  python3 - "$FEATURE_DIR/code_review_fixture.md" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
open(p, "w").write(s.replace("## Required Findings\n\nNone", "## Required Findings\n\n1. Fixture.kt:1 — state never completes in production."))
PY
}

write_valid_fix_reports() {
  cat > "$FEATURE_DIR/code_review_fixture.md" <<'EOF'
# Code Review

## Required Findings

1. Fixture finding.
   > **Fix Status:** Fixed ✅ — fixture fix (commit abc123; verified: fixture, exit 0; 2026-08-30).

## Verdict

> **Fix Pass:** 1/1 findings fixed; 0 unresolved (2026-08-30).

**APPROVED**
EOF
  cat > "$FEATURE_DIR/test_review_fixture.md" <<'EOF'
# Test Review

## Fix Status Overlay

| Source ID / finding | Fix Status | Re-verification |
|---|---|---|
| AC-US-1-01 | Fixed ✅ | fixture |

## Fix Pass Summary

**Fixed:** 1/1. **Unresolved:** 0.

## Verdict

**APPROVED**
EOF
  printf '# Summary\n\n## Fix Pass\n\n- Finding 1: Fixed ✅ (commit abc123; fixture, exit 0)\n' > "$FEATURE_DIR/summary.md"
}

# Accept with only optional findings and passing hard gates routes to human review.
write_tracker "To be human reviewed"
write_feature
write_valid_evaluator_rubric
write_clean_review_reports
HARNESS_PROJECT_ROOT="$FIXTURE_ROOT" bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation

# Narrative prefixes and Markdown formatting must resolve the actual bundle path.
mkdir -p "$FIXTURE_ROOT/present.xcresult"
write_feature "result bundle copied to \`$FIXTURE_ROOT/present.xcresult\`"
write_valid_evaluator_rubric
HARNESS_PROJECT_ROOT="$FIXTURE_ROOT" bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation
write_feature "result bundle copied to \`$FIXTURE_ROOT/missing.xcresult\`"
write_valid_evaluator_rubric
expect_failure "evidence references missing result bundle $FIXTURE_ROOT/missing.xcresult" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation
write_feature
write_valid_evaluator_rubric
write_clean_review_reports

# Accept cannot stand with a numbered Required Finding.
add_required_finding
expect_failure "an Accept verdict cannot stand with blocking findings" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation

# Accept cannot stand with a REVISION REQUIRED test-review row.
write_clean_review_reports
sed 's/| TC-US-1-01 | PASS |/| TC-US-1-01 | REVISION REQUIRED |/' \
  "$FEATURE_DIR/test_review_fixture.md" > "$FEATURE_DIR/test_review_fixture.tmp"
mv "$FEATURE_DIR/test_review_fixture.tmp" "$FEATURE_DIR/test_review_fixture.md"
expect_failure "has a REVISION REQUIRED row" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation

# Accept cannot stand with a FAIL check row.
write_clean_review_reports
sed 's/| 0 | PASS |/| 1 | FAIL |/' \
  "$FEATURE_DIR/code_review_fixture.md" > "$FEATURE_DIR/code_review_fixture.tmp"
mv "$FEATURE_DIR/code_review_fixture.tmp" "$FEATURE_DIR/code_review_fixture.md"
expect_failure "has a FAIL row" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation

# Accept cannot stand with a failed hard-gate item.
write_clean_review_reports
sed 's/includes all ten reconciliation rows: Yes/includes all ten reconciliation rows: No/' \
  "$FEATURE_DIR/evaluator-rubric.md" > "$FEATURE_DIR/evaluator-rubric.tmp"
mv "$FEATURE_DIR/evaluator-rubric.tmp" "$FEATURE_DIR/evaluator-rubric.md"
expect_failure "Rule Applicability Hard Gate item failed" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation

# Revise must cite a blocking finding; optional findings alone do not justify a fix pass.
write_valid_evaluator_rubric Revise
write_clean_review_reports
write_tracker "To be fixed"
expect_failure "a revise verdict must cite a Required Finding" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation

# Revise with a blocking finding routes to To be fixed, and only there.
add_required_finding
HARNESS_PROJECT_ROOT="$FIXTURE_ROOT" bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation
write_tracker "To be human reviewed"
expect_failure "a revise verdict must route the tracker to 'To be fixed'" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation

# A score line alone is not a verdict.
printf '# Evaluator Rubric\n\n### Overall: 5.0 / 5\n' > "$FEATURE_DIR/evaluator-rubric.md"
expect_failure "must contain exactly one verdict line" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation

write_valid_evaluator_rubric
write_clean_review_reports
write_feature "coverage attempt stalled and terminated" "passing"
expect_failure "contradicts success" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation

# A fix pass needs its executed evidence under summary.md '## Fix Pass'.
write_feature
write_valid_evaluator_rubric
write_valid_fix_reports
write_tracker "To be human reviewed"
printf '# Summary\n\n## Fix Pass\n\n' > "$FEATURE_DIR/summary.md"
expect_failure "has no '## Fix Pass' evidence" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --fix

write_feature
write_valid_evaluator_rubric
write_valid_fix_reports
write_tracker "To be human reviewed"
sed 's/\*\*APPROVED\*\*/**REVISION REQUIRED**/' \
  "$FEATURE_DIR/code_review_fixture.md" > "$FEATURE_DIR/code_review_fixture.tmp"
mv "$FEATURE_DIR/code_review_fixture.tmp" "$FEATURE_DIR/code_review_fixture.md"
expect_failure "Verdict still reports a non-passing outcome" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --fix

write_feature
write_valid_evaluator_rubric
write_valid_fix_reports
write_tracker "To be human reviewed"
HARNESS_PROJECT_ROOT="$FIXTURE_ROOT" bash "$VALIDATOR" .scratch/2026-08-29-fixture --fix

# Workspaces planned on or after 2026-12-08 keep one review.md with three parts.
# The template carries every part and heading the evaluation and fix gates read.
TEMPLATE="$REPO_ROOT/harness/templates/review-template.md"
python3 - "$TEMPLATE" <<'PY' || fail_test "review-template.md parts lack a heading the gate reads"
import re, sys
t = open(sys.argv[1]).read()
parts = dict(re.findall(r"(?ms)^# (Evaluation|Code Review|Test Review)\n(.*?)(?=^# |^````|\Z)", t))
need = {"Evaluation": ["Hard Gate", "## Verdict", "**Accept**"],
        "Code Review": ["## Rule Applicability Reconciliation", "## Required Findings",
                        "## Optional Findings", "## Verdict", "   > **Fix Status:**", "**Fix Pass:**"],
        "Test Review": ["## Rule Applicability Test Reconciliation", "## Optional Findings",
                        "## Fix Status Overlay", "## Fix Pass Summary", "## Verdict"]}
missing = [f"{p}: {h}" for p, hs in need.items() for h in hs if h not in parts.get(p, "")]
if missing:
    sys.exit("missing " + "; ".join(missing))
if re.search(r"(?m)^### Overall:", parts.get("Evaluation", "")):
    sys.exit("the Evaluation part must not carry a score line")
PY
write_review_md() {
  { sed '1s/.*/# Evaluation/' "$FEATURE_DIR/evaluator-rubric.md"; echo
    cat "$FEATURE_DIR/code_review_fixture.md"; echo
    cat "$FEATURE_DIR/test_review_fixture.md"; } > "$FEATURE_DIR/review.md"
  rm "$FEATURE_DIR/evaluator-rubric.md" "$FEATURE_DIR/code_review_fixture.md" "$FEATURE_DIR/test_review_fixture.md"
}
write_feature
write_valid_evaluator_rubric
write_clean_review_reports
write_tracker "To be human reviewed"
write_review_md
HARNESS_PROJECT_ROOT="$FIXTURE_ROOT" bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation

write_feature
write_valid_evaluator_rubric
write_clean_review_reports
add_required_finding
write_review_md
expect_failure "an Accept verdict cannot stand with blocking findings" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation

write_feature
write_valid_evaluator_rubric
write_valid_fix_reports
write_review_md
HARNESS_PROJECT_ROOT="$FIXTURE_ROOT" bash "$VALIDATOR" .scratch/2026-08-29-fixture --fix

sed 's/\*\*APPROVED\*\*/**REVISION REQUIRED**/' "$FEATURE_DIR/review.md" > "$FEATURE_DIR/review.tmp"
mv "$FEATURE_DIR/review.tmp" "$FEATURE_DIR/review.md"
expect_failure "review.md # Code Review Verdict still reports a non-passing outcome" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --fix

write_feature
write_valid_evaluator_rubric
write_clean_review_reports
write_review_md
python3 - "$FEATURE_DIR/review.md" <<'PY'
import re, sys
p = sys.argv[1]; s = open(p).read()
open(p, "w").write(re.sub(r"(?ms)^# Test Review\n.*", "", s))
PY
expect_failure "review.md has no '# Test Review' part" \
  bash "$VALIDATOR" .scratch/2026-08-29-fixture --evaluation

# From 2026-12-28 an evaluation needs answered audits (cases: review-audits-contract-test.py).
FEATURE_DIR="$FIXTURE_ROOT/.scratch/2026-12-28-fixture"
write_tracker "To be human reviewed"
sed 's/2026-08-29-fixture/2026-12-28-fixture/g' "$FIXTURE_ROOT/docs/product/product.md" > "$FIXTURE_ROOT/product.tmp"
mv "$FIXTURE_ROOT/product.tmp" "$FIXTURE_ROOT/docs/product/product.md"
write_feature
write_valid_evaluator_rubric
write_clean_review_reports
write_review_md
printf '# Intent\n\n## Invariants\n\nNone — fixture\n' > "$FEATURE_DIR/intent.md"
expect_failure "Runtime Hazard Audit has no row for" \
  bash "$VALIDATOR" .scratch/2026-12-28-fixture --evaluation
python3 - "$TEMPLATE" "$FEATURE_DIR/review.md" <<'PY'
import re, sys
audit = re.search(r"(?ms)^## Runtime Hazard Audit\n.*?(?=^## )", open(sys.argv[1]).read()).group()
audit = re.sub(r"(?m)^\| ([^|]+) \|(?: \|){3}.*$", r"| \1 | No — fixture | | | N/A |", audit)
p = sys.argv[2]; s = open(p).read()
open(p, "w").write(s.replace("## Required Findings", audit + "## Required Findings", 1))
PY
HARNESS_PROJECT_ROOT="$FIXTURE_ROOT" bash "$VALIDATOR" .scratch/2026-12-28-fixture --evaluation

echo "PASS: review lifecycle routes by blocking findings and hard gates, rejects contradictory evidence and a fix pass without Fix Pass evidence, in separate files or one review.md."
