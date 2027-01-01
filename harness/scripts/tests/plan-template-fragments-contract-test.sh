#!/usr/bin/env bash
# Plan-template fragment contract: the core implementation-plan and test-plan templates hold only
# sections every plan needs; lane- or trigger-specific sections live in exactly one
# fragment, keep their gate-checked heading names, and are loaded by the implementation-plan skill.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HARNESS_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
T="$HARNESS_ROOT/harness/templates"
SKILL="$HARNESS_ROOT/.agents/skills/implementation-plan/SKILL.md"

fail() { echo "FAIL: $1" >&2; exit 1; }
has_heading() { grep -Eq "^###? $2( |\$)" "$1"; }  # level 2 or 3

# heading|owning file (relative to $T)
OWNED=(
  "Reproduction Test|implementation-plan-fragments/bug.md"
  "Exploratory QA Handoff|implementation-plan-fragments/bug.md"
  "Ephemeral Test Cases|test-plan-fragments/ephemeral-qa.md"
  "Production Journey Boundary|test-plan-fragments/nav-journey.md"
  "IME Production Boundary|test-plan-fragments/ime.md"
  "Root Cause & Reproduction|implementation-plan-fragments/bug.md"
  "Screen States|implementation-plan-fragments/bug.md"
  "Project Structure|implementation-plan-fragments/bug.md"
)

CORE=("$T/test-plan-template.md" "$T/implementation-plan-template.md")
FRAGMENTS=("$T"/test-plan-fragments/*.md "$T"/implementation-plan-fragments/*.md)

for entry in "${OWNED[@]}"; do
  heading="${entry%%|*}"
  owner="$T/${entry#*|}"
  [ -f "$owner" ] || fail "missing fragment ${entry#*|}"
  has_heading "$owner" "$heading" || fail "${entry#*|} must own '## $heading'"
  for core in "${CORE[@]}"; do
    if has_heading "$core" "$heading"; then
      fail "$(basename "$core") must not contain conditional section '## $heading'"
    fi
  done
  count=0
  for frag in "${FRAGMENTS[@]}"; do
    has_heading "$frag" "$heading" && count=$((count + 1))
  done
  [ "$count" -eq 1 ] || fail "'## $heading' must appear in exactly one fragment (found $count)"
done

# Core sections that gates or single-lane checks read stay in the core templates.
for heading in "Rule Applicability Test Mapping" "Acceptance Test Cases" "Layer Selection" \
  "UI State Verification" "Test Cases" "Verification Commands"; do
  has_heading "$T/test-plan-template.md" "$heading" || fail "test-plan-template.md lost '## $heading'"
done
for heading in "Product Requirements" "Rule Applicability" "Phase 1 — Design" "Slices" \
  "Verification Strategy" "Platform Capability & Environment Contract"; do
  has_heading "$T/implementation-plan-template.md" "$heading" \
    || fail "implementation-plan-template.md lost '## $heading'"
done
if grep -Eq '^### US-[0-9]' "$T/test-plan-template.md"; then
  fail "test-plan-template.md must not carry sliced-lane US-n subsections"
fi
# The sliced lane plans no tests: its verification strategy is in the plan, tests in summary.md.
# A bug fix plans no test cases either: its Reproduction Test and Verification are in the plan.
for retired in test-plan-fragments/sliced.md test-plan-fragments/bug.md feature_list_template.json \
  summary-profiles/api-contract-update.md; do
  [ ! -e "$T/$retired" ] || fail "$retired must not exist (no workspace writes test-plan.md or feature_list.json)"
done
for heading in "Design Decisions" "Acceptance Coverage"; do
  grep -Eq "^### $heading\$" "$T/implementation-plan-template.md" \
    || fail "implementation-plan-template.md lost '### $heading'"
done
# Each fact has one owner: the rule table holds verification, UI_contract.md the UI states.
for heading in "Rule Verification" "UI State Stages"; do
  if has_heading "$T/implementation-plan-template.md" "$heading"; then
    fail "implementation-plan-template.md must not repeat '### $heading'"
  fi
done
for heading in "Tests" "Production Journey" "Test Evidence"; do
  grep -Eq "^### $heading( |\$)" "$T/summary-template.md" || fail "summary-template.md slice section lost '### $heading'"
done
# Plans and summaries name no test: a test is found by the tag above it (harness/scripts/lib/test_tags.py).
for planned in summary-template.md quick-change-intent-template.md standard-change-intent-template.md \
  implementation-plan-fragments/bug.md implementation-plan-fragments/platform.md test-plan-fragments/ime.md \
  test-plan-fragments/nav-journey.md; do
  if grep -Eq 'test#method|Test file and method|<Class>Tests?\.(kt|swift)|<TestClass\.method>' "$T/$planned"; then
    fail "$planned must not name test files or methods"
  fi
done
grep -Eq '^### Platform Capability Matrix$' "$T/implementation-plan-fragments/platform.md" \
  || fail "implementation-plan-fragments/platform.md must own '### Platform Capability Matrix'"

# Every fragment is reachable: listed by its core template; a plan fragment is also loaded by the
# implementation-plan skill (test fragments are written during Testing, in summary.md).
for frag in "${FRAGMENTS[@]}"; do
  rel="${frag#"$HARNESS_ROOT"/}"
  case "$rel" in
    */implementation-plan-fragments/*)
      grep -Fq "$rel" "$SKILL" || fail "implementation-plan SKILL.md does not load $rel" ;;
  esac
  dir="$(basename "$(dirname "$frag")")"
  core="$T/${dir%-fragments}-template.md"
  grep -Fq "$(basename "$frag")" "$core" || fail "$(basename "$core") does not list $dir/$(basename "$frag")"
done

echo "PASS: plan-template fragments contract"
