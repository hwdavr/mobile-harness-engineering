#!/usr/bin/env bash

set -euo pipefail

# Platform-neutral gate contract: runs once per app platform.
if [ -z "${HARNESS_PLATFORM:-}" ]; then
  for platform in android ios; do HARNESS_PLATFORM="$platform" bash "$0" "$@" || exit 1; done
  exit 0
fi
COMMON_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
APP_ROOT="$COMMON_ROOT/$HARNESS_PLATFORM"
export HARNESS_PLATFORM
PROJECT_ROOT="$COMMON_ROOT"
STAGE_GATE="$PROJECT_ROOT/harness/scripts/check-stage-artifacts.sh"
FIXTURE_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/sliced-lane-generator-artifacts.XXXXXX")"
trap 'rm -rf "$FIXTURE_ROOT"' EXIT

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

expect_failure() {
  local expected="$1"
  shift
  local output
  if output=$("$@" 2>&1); then
    fail "command unexpectedly succeeded: $*"
  fi
  printf '%s\n' "$output" | grep -Fq "$expected" || {
    echo "$output" >&2
    fail "failure did not contain: $expected"
  }
}

missing_summary="$FIXTURE_ROOT/.scratch/2026-11-09-missing-summary"
mkdir -p "$missing_summary"
expect_failure "no 'summary.md'" \
  bash "$STAGE_GATE" sliced-lane-generator orient "$missing_summary" US-1

with_summary="$FIXTURE_ROOT/.scratch/2026-11-09-with-summary"
mkdir -p "$with_summary"
printf '# Summary\n\n**Status**: x\n\n## Slice US-1\n\nContext.\n' > "$with_summary/summary.md"
printf '{"features":[{"id":"US-1","priority":1,"status":"in_progress"},{"id":"US-2","priority":2,"status":"not_started"}]}\n' \
  > "$with_summary/feature_list.json"
bash "$STAGE_GATE" sliced-lane-generator orient "$with_summary" US-1 >/dev/null

# The passing gate records the slice's Orient stage and regenerates the Stage Progress table.
grep -q '"stage": "Orient"' "$with_summary/evidence/stage-receipts.jsonl" ||
  fail "a passing orient gate must record an Orient receipt"
grep -Eq '^\| Orient \| US-1 \| '"$HARNESS_PLATFORM"' \| Complete \|' "$with_summary/summary.md" ||
  fail "summary.md must show the slice's Orient stage as Complete"
grep -Eq '^\| Orient \| US-2 \| — \| Pending \|' "$with_summary/summary.md" ||
  fail "summary.md must list the next slice's stages as Pending"

expect_failure "no '## Slice US-2' section" \
  bash "$STAGE_GATE" sliced-lane-generator orient "$with_summary" US-2

expect_failure "requires the selected slice id" \
  bash "$STAGE_GATE" sliced-lane-generator orient "$with_summary"

echo "PASS: sliced-lane-generator Stage 1 requires the selected slice's section in summary.md and records Orient."
