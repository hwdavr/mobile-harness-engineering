#!/usr/bin/env bash
# Plan-template fragment contract: the core implementation-plan and test-plan templates hold only
# sections every single-lane feature needs; lane- or trigger-specific sections live in exactly one
# fragment, keep their gate-checked heading names, and are loaded by the implementation-plan skill.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HARNESS_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
T="$HARNESS_ROOT/harness/templates"
SKILL="$HARNESS_ROOT/.agents/skills/implementation-plan/SKILL.md"

fail() { echo "FAIL: $1" >&2; exit 1; }
has_heading() { grep -Eq "^## $2( |\$)" "$1"; }

# heading|owning file (relative to $T)
OWNED=(
  "Reproduction Test|test-plan-fragments/bug.md"
  "Exploratory QA Handoff|test-plan-fragments/bug.md"
  "Spec Coverage Matrix|test-plan-fragments/sliced.md"
  "Production Journey Planning Contract|test-plan-fragments/sliced.md"
  "Ephemeral Test Cases|test-plan-fragments/ephemeral-qa.md"
  "Production Journey Boundary|test-plan-fragments/nav-journey.md"
  "IME Production Boundary|test-plan-fragments/ime.md"
  "Root Cause & Reproduction|implementation-plan-fragments/bug.md"
  "Screen States|implementation-plan-fragments/bug.md"
  "Platform Capability & Environment Contract|implementation-plan-fragments/platform.md"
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
for heading in "Product Requirements" "Rule Applicability" "Phase 1 — Design" "Test Strategy"; do
  has_heading "$T/implementation-plan-template.md" "$heading" \
    || fail "implementation-plan-template.md lost '## $heading'"
done
if grep -Eq '^### US-[0-9]' "$T/test-plan-template.md"; then
  fail "test-plan-template.md must not carry sliced-lane US-n subsections"
fi

# Every fragment is reachable: referenced by the implementation-plan skill and by its core template.
for frag in "${FRAGMENTS[@]}"; do
  rel="${frag#"$HARNESS_ROOT"/}"
  grep -Fq "$rel" "$SKILL" || fail "implementation-plan SKILL.md does not load $rel"
  dir="$(basename "$(dirname "$frag")")"
  core="$T/${dir%-fragments}-template.md"
  grep -Fq "$(basename "$frag")" "$core" || fail "$(basename "$core") does not list $dir/$(basename "$frag")"
done

echo "PASS: plan-template fragments contract"
