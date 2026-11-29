#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

sum_bytes() {
  local total=0
  local file resolved_file size
  for file in "$@"; do
    resolved_file="$PROJECT_ROOT/$file"
    if [ ! -f "$resolved_file" ] && [ -f "$PROJECT_ROOT/../$file" ]; then
      # The harness is embedded in the product repository; product design guidance is a parent artifact.
      resolved_file="$PROJECT_ROOT/../$file"
    fi
    [ -f "$resolved_file" ] || fail "missing budgeted instruction file: $file"
    size=$(wc -c < "$resolved_file" | tr -d ' ')
    total=$((total + size))
  done
  printf '%s\n' "$total"
}

# L1 per platform: common index + platform index + platform architecture rule + common testing strategy.
for platform in android ios; do
  case "$platform" in
    android) APP=android/NoteEditorAndroid; ARCH=android-architecture.md ;;
    ios) APP=ios/NoteEditorIOS; ARCH=ios-architecture.md ;;
  esac
  if [ ! -f "$PROJECT_ROOT/$APP/AGENTS.md" ]; then
    echo "SKIP: $APP is not checked out; run git submodule update --init" >&2
    continue
  fi
  L1_BYTES=$(sum_bytes \
    AGENTS.md \
    "$APP/AGENTS.md" \
    "$APP/.agents/rules/$ARCH" \
    .agents/rules/testing-strategy.md)
  [ "$L1_BYTES" -le 24000 ] || fail "$platform L1 instruction budget exceeded: $L1_BYTES bytes (limit 24000)"
done

if rg -q '\*\*L1 — Always\*\*.*implementation-rules\.md' "$PROJECT_ROOT/AGENTS.md"; then
  fail "implementation rules must not be always-loaded L1 context"
fi
CONTEXT_SKILL="$PROJECT_ROOT/.agents/skills/context-management/SKILL.md"
rg -Fq 'Implementation-only:' "$CONTEXT_SKILL" \
  || fail "context management must defer implementation rules until Implementation"
if rg -q '(android|ios)-security\.md' "$CONTEXT_SKILL"; then
  fail "context management must not preload platform security guidance"
fi

# Complex UI review per platform: common review docs plus the platform rules and review skills.
# docs/product/design_system.md is a product artifact; it counts when present.
for platform in android ios; do
  case "$platform" in
    android) APP=android/NoteEditorAndroid; ARCH=android-architecture.md; SUI=compose-rules.md; P=android ;;
    ios) APP=ios/NoteEditorIOS; ARCH=ios-architecture.md; SUI=swiftui-rules.md; P=ios ;;
  esac
  [ -f "$PROJECT_ROOT/$APP/AGENTS.md" ] || continue
  DESIGN_SYSTEM=""
  [ ! -f "$PROJECT_ROOT/docs/product/design_system.md" ] || DESIGN_SYSTEM=docs/product/design_system.md
  UI_REVIEW_BYTES=$(sum_bytes \
    AGENTS.md \
    "$APP/AGENTS.md" \
    "$APP/.agents/rules/$ARCH" \
    .agents/rules/testing-strategy.md \
    harness/templates/rule-applicability-template.md \
    "$APP/.agents/rules/$SUI" \
    .agents/rules/localization-rules.md \
    "$APP/.agents/rules/localization-rules.md" \
    .agents/rules/testing-runtime-evidence.md \
    "$APP/.agents/rules/testing-runtime-evidence.md" \
    .agents/workflows/harness-evaluation.md \
    "$APP/.agents/skills/$P-test-review/SKILL.md" \
    "$APP/.agents/skills/$P-code-review/SKILL.md" \
    .agents/skills/ui-verification/SKILL.md \
    "$APP/.agents/skills/ui-verification/SKILL.md" \
    $DESIGN_SYSTEM \
    harness/templates/ui-verification-template.json \
    harness/templates/test-review-template.md \
    harness/templates/code-review-template.md \
    harness/templates/evaluator-rubric-template.md)
  [ "$UI_REVIEW_BYTES" -le 128000 ] \
    || fail "$platform complex UI review instruction budget exceeded: $UI_REVIEW_BYTES bytes (limit 128000)"
done

UI_SKILL="$PROJECT_ROOT/.agents/skills/ui-verification/SKILL.md"
rg -Fq 'harness/templates/ui-verification-template.json' "$UI_SKILL" \
  || fail "UI verification skill must reference the canonical JSON template"
if rg -Fq '"runtime_evidence_schema"' "$UI_SKILL"; then
  fail "UI verification skill embeds the canonical report schema"
fi

bash "$PROJECT_ROOT/harness/scripts/tests/description-routing-contract-test.sh"

echo "PASS: instruction profiles stay within budget and description routing/schema ownership are preserved."
