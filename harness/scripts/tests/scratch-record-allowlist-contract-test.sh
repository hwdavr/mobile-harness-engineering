#!/usr/bin/env bash
# Invariant: git tracks each dated .scratch workspace's review record and nothing else. Contracts,
# plans, summaries, reviews, approvals, stage receipts, slice commits and design layouts are
# committable without force-adding; raw run output, captures, tool caches and loose files at the
# .scratch root stay ignored.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$PROJECT_ROOT"
FAILS=0
fail() { echo "FAIL: $1" >&2; FAILS=$((FAILS + 1)); }
WS=".scratch/2026-01-01-fixture"

tracked=(
  "$WS/intent.md" "$WS/implementation-plan.md" "$WS/tasks.md" "$WS/summary.md" "$WS/review.md"
  "$WS/UI_contract.md" "$WS/specs/notes.md" "$WS/ui_verification.json" "$WS/ui_verification.ios.json"
  "$WS/feature_list.json" "$WS/acceptance-evidence-android.json" "$WS/design/state.layout.json"
  "$WS/evidence/stage-receipts.jsonl" "$WS/evidence/commits/US-1.json" "$WS/evidence/design-approval.md"
  "$WS/evidence/jscpd-exceptions-ios.json" ".scratch/.gitkeep"
)
ignored=(
  "$WS/evidence/logs/US-1/Test.android.log" "$WS/evidence/android/unit-xml/TEST-x.xml"
  "$WS/evidence/final-diff.json" "$WS/evidence/android/ui/capture.png" "$WS/design/state.png"
  "$WS/evidence/ios/.swiftshot/jobs/job.json" "$WS/lint.json" "$WS/screens.html" "$WS/evidence/tool.py"
  ".scratch/notes.md" ".scratch/graphify-cache/index.json" ".scratch/undated/intent.md"
)
for path in "${tracked[@]}"; do
  git check-ignore -q --no-index "$path" && fail "review record is ignored: $path"
done
for path in "${ignored[@]}"; do
  git check-ignore -q --no-index "$path" || fail "raw or loose file is not ignored: $path"
done

[ "$FAILS" -eq 0 ] || exit 1
echo "PASS: .gitignore tracks each dated workspace's review record and keeps raw output, captures, caches and loose .scratch files local."
