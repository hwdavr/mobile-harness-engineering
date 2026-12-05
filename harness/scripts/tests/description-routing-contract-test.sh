#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
MAX_DESCRIPTION_CHARS=200

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

description_of() {
  sed -n 's/^description:[[:space:]]*//p' "$PROJECT_ROOT/$1"
}

assert_contains() {
  local file="$1"
  local expected="$2"
  local description
  description="$(description_of "$file")"
  printf '%s' "$description" | rg -qi -- "$expected" \
    || fail "$file description must contain routing term: $expected"
}

assert_file_contains() {
  local file="$1"
  local expected="$2"
  rg -qi -- "$expected" "$PROJECT_ROOT/$file" \
    || fail "$file must contain routing rule: $expected"
}

assert_file_not_contains() {
  local file="$1"
  local unexpected="$2"
  if rg -qi -- "$unexpected" "$PROJECT_ROOT/$file"; then
    fail "$file must not retain the obsolete direct UI-change route: $unexpected"
  fi
}

DESCRIPTION_FILES="$(rg -l '^description:' "$PROJECT_ROOT/.agents" | sort)"
DESCRIPTION_COUNT="$(printf '%s\n' "$DESCRIPTION_FILES" | sed '/^$/d' | wc -l | tr -d ' ')"

TOTAL_CHARS=0
while IFS= read -r file; do
  [ -n "$file" ] || continue
  relative="${file#"$PROJECT_ROOT/"}"
  description="$(description_of "$relative")"
  [ -n "$description" ] || fail "$relative has an empty description"
  line_count="$(rg -N '^description:' "$file" | wc -l | tr -d ' ')"
  [ "$line_count" -eq 1 ] || fail "$relative must have exactly one single-line description"
  description_chars="$(printf '%s' "$description" | wc -c | tr -d ' ')"
  [ "$description_chars" -le "$MAX_DESCRIPTION_CHARS" ] \
    || fail "$relative description is $description_chars characters (limit $MAX_DESCRIPTION_CHARS)"
  TOTAL_CHARS=$((TOTAL_CHARS + description_chars))
done <<EOF
$DESCRIPTION_FILES
EOF

# No total cap: the skill set is expected to grow; the per-description limit bounds each entry.

assert_contains .agents/workflows/harness-planning.md 'feature.*plan'
[ ! -e .agents/workflows/single-lane-generator.md ] || fail ".agents/workflows/single-lane-generator.md should be deleted (features use the sliced lane)"
assert_contains .agents/skills/bug-fixing/SKILL.md 'bug.*failing test'
[ ! -e .agents/workflows/feature-review.md ] || fail ".agents/workflows/feature-review.md should be deleted (independent review lives in .agents/agents/evaluator.md)"
assert_file_contains .agents/agents/evaluator.md '^## Independent review'
assert_file_contains .agents/agents/evaluator.md 'self-review never'
assert_contains .agents/workflows/sliced-lane-generator.md 'complex.*slice'
assert_contains .agents/workflows/harness-evaluation.md 'complex.*code.*test.*review'
assert_contains .agents/workflows/harness-fix.md 'evaluator.*finding'
assert_contains .agents/workflows/quick-change.md 'quick-change.*logic-only'
assert_file_contains .agents/workflows/quick-change.md 'Entry check'
assert_file_contains .agents/workflows/quick-change.md 'check-quick-change.sh'
assert_file_contains .agents/workflows/quick-change.md 'Self-check'
assert_file_contains .agents/skills/harness-router/SKILL.md 'quick-change'
assert_file_contains AGENTS.md 'quick-change'
assert_contains .agents/skills/context-management/SKILL.md 'session.*context'
# The router is the only place a mode (fast, standard, rigorous) is chosen; other files point to it.
assert_file_contains .agents/skills/harness-router/SKILL.md '^## Choose the mode'
assert_file_not_contains .agents/skills/harness-router/SKILL.md '^## Choose the lane'
assert_file_contains .agents/skills/harness-router/SKILL.md 'standard-change'
assert_file_contains .agents/skills/harness-router/SKILL.md 'choose the higher one'
assert_file_contains .agents/skills/harness-router/SKILL.md 'never lowers the mode'
assert_file_contains .agents/skills/harness-router/SKILL.md 'Mode override'
# One clarification protocol: rounds with recommended answers; the mode is provisional until approval.
assert_file_contains .agents/skills/harness-router/SKILL.md '^## Clarify$'
assert_file_contains .agents/skills/harness-router/SKILL.md 'Re-check the mode after every round'
assert_file_contains .agents/skills/harness-router/SKILL.md 'mode is provisional'
assert_file_contains .agents/skills/harness-router/SKILL.md 'after approval it only rises'
assert_file_contains .agents/skills/harness-router/SKILL.md 'recommended answer worded so that "yes"'
assert_file_not_contains .agents/skills/harness-router/SKILL.md 'one to three focused questions'
assert_file_contains .agents/workflows/standard-change.md 'harness-router/SKILL.md#clarify'
assert_file_contains .agents/workflows/standard-change.md 'After approval, never lower the mode'
assert_file_contains .agents/skills/feature-specification/SKILL.md 'harness-router/SKILL.md#clarify'
assert_file_not_contains .agents/skills/feature-specification/SKILL.md 'at most five questions'
# A change to both apps is not by itself a reason to leave fast mode.
assert_file_not_contains .agents/skills/harness-router/SKILL.md 'both apps change;'
assert_file_contains .agents/workflows/quick-change.md 'both apps'
assert_contains .agents/workflows/standard-change.md 'Standard mode.*feature'
assert_file_contains .agents/workflows/standard-change.md '^## Completion checklist'
assert_file_contains .agents/workflows/standard-change.md 'check-quick-change.sh'
assert_file_contains .agents/workflows/standard-change.md 'self-review never substitutes'
assert_file_not_contains .agents/workflows/standard-change.md '^### Stage [0-9]'
assert_file_contains AGENTS.md 'standard-change'
assert_file_contains .agents/skills/harness-router/SKILL.md 'low-risk new screen\*\* is reached'
assert_file_contains .agents/skills/harness-router/SKILL.md 'current-state evidence'
assert_file_contains .agents/skills/harness-router/SKILL.md 'unexpected defect is a bug'
assert_file_not_contains .agents/workflows/quick-change.md 'low-risk new screen\*\* is reached'
assert_file_not_contains .agents/workflows/quick-change.md 'router scope check'
for f in AGENTS.md .agents/workflows/quick-change.md .agents/workflows/harness-planning.md \
  .agents/workflows/standard-change.md \
  .agents/skills/feature-specification/SKILL.md .agents/skills/context-management/SKILL.md; do
  assert_file_contains "$f" 'harness-router'
  assert_file_not_contains "$f" 'choose-the-lane'
done
for f in AGENTS.md .agents/workflows/harness-planning.md .agents/skills/feature-specification/SKILL.md \
  .agents/skills/context-management/SKILL.md .agents/skills/design-to-ui/SKILL.md \
  android/.agents/skills/android-ui-layer/SKILL.md; do
  assert_file_not_contains "$f" 'quick-change.{0,20}entry check|entry check passes'
done
assert_file_contains .agents/skills/bug-fixing/SKILL.md 'RED'
assert_file_contains .agents/skills/bug-fixing/SKILL.md 'Fix Plan'
# bug-fixing is a single skill; its workflow file and the separate bug-reproduction skill are retired.
for removed in .agents/workflows/bug-fixing.md .agents/skills/bug-reproduction; do
  [ ! -e "$PROJECT_ROOT/$removed" ] || fail "$removed should be deleted (bug-fixing is a skill)"
done
assert_file_not_contains .agents/skills/context-management/SKILL.md 'Small UI Patch Triage'
assert_file_not_contains .agents/skills/context-management/SKILL.md 'direct skill lane'
# One feature entry; appearance-only UI changes use the quick-change appearance kind (no direct lane).
for removed in .agents/workflows/create-ui-and-verify.md .agents/workflows/feature-delivery.md .agents/workflows/harness-generator.md; do
  [ ! -e "$removed" ] || fail "$removed should be deleted (harness-planning is the single entry)"
done
assert_file_contains .agents/workflows/quick-change.md 'appearance'
assert_file_contains .agents/skills/design-to-ui/SKILL.md 'quick-change'
for f in AGENTS.md README.md .agents/skills/harness-router/SKILL.md .agents/skills/android-ui-layer/SKILL.md \
  .agents/skills/context-management/SKILL.md .agents/workflows/harness-planning.md .agents/skills/design-to-ui/SKILL.md; do
  assert_file_not_contains "$f" 'direct[- ]lane'
done
assert_file_not_contains .agents/skills/context-management/SKILL.md 'create-ui-and-verify'
assert_file_not_contains .agents/skills/bug-fixing/SKILL.md 'create-ui-and-verify'
assert_contains .agents/skills/ui-verification/SKILL.md 'UI.*visual'
assert_contains .agents/skills/security-and-hardening/SKILL.md 'Android.*security'
assert_contains .agents/skills/api-contract-update/SKILL.md 'API.*contract'
assert_contains android/.agents/skills/android-test-review/SKILL.md 'test.*review'

echo "PASS: $DESCRIPTION_COUNT descriptions are compact and retain routing distinctions ($TOTAL_CHARS characters)."
