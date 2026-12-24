#!/usr/bin/env bash
# The generator only takes sliced-lane workspaces (with feature_list.json).
# Single-lane features are delivered by single-lane-generator and must be skipped,
# even when they are In Progress (which otherwise takes priority).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fixture="$(mktemp -d "${TMPDIR:-/tmp}/generator-lane-selection.XXXXXX")"
trap 'rm -rf "$fixture"' EXIT

mkdir -p "$fixture/harness" "$fixture/docs/product" \
  "$fixture/.scratch/2026-11-09-single" "$fixture/.scratch/2026-11-09-sliced"
cp -RL "$SCRIPT_DIR" "$fixture/harness/scripts"

write_tracker() {
  cat > "$fixture/docs/product/product.md" <<'MD_END'
# Product

<!-- HARNESS_TRACKER_START -->
| ID | Feature | Workspace | Status | Updated | Notes |
|---|---|---|---|---|---|
| single | Single | [.scratch/2026-11-09-single/](../../.scratch/2026-11-09-single/) | In Progress | 2026-11-09 | single lane |
| sliced | Sliced | [.scratch/2026-11-09-sliced/](../../.scratch/2026-11-09-sliced/) | Awaiting implementation approval | 2026-11-09 | sliced lane |
<!-- HARNESS_TRACKER_END -->
MD_END
}

fail_test() { echo "FAIL: $1" >&2; exit 1; }

write_tracker
echo '{"features":[{"id":"US-1","title":"First","status":"not_started","priority":1}]}' \
  > "$fixture/.scratch/2026-11-09-sliced/feature_list.json"

output="$(bash "$fixture/harness/scripts/auto-harness-generator.sh" --check 2>&1 || true)"
printf '%s' "$output" | grep -Fq "SKIP 'single'" || fail_test "single-lane row was not skipped"
printf '%s' "$output" | grep -Fq "Feature:    sliced" || fail_test "sliced row was not selected"
printf '%s' "$output" | grep -Fq "Slice:      US-1" || fail_test "first slice was not selected"

rm "$fixture/.scratch/2026-11-09-sliced/feature_list.json"
set +e
output="$(bash "$fixture/harness/scripts/auto-harness-generator.sh" --check 2>&1)"
status=$?
set -e
[ "$status" -eq 2 ] || fail_test "expected exit 2 (no generator work) when only single-lane rows exist, got $status"

# One feature per worktree: several sliced rows In Progress need a pin; the pin selects its row.
mkdir -p "$fixture/.scratch/2026-11-09-other"
cat > "$fixture/docs/product/product.md" <<'MD_END'
# Product

<!-- HARNESS_TRACKER_START -->
| ID | Feature | Workspace | Status | Updated | Notes |
|---|---|---|---|---|---|
| sliced | Sliced | [.scratch/2026-11-09-sliced/](../../.scratch/2026-11-09-sliced/) | In Progress | 2026-11-09 | sliced lane |
| other | Other | [.scratch/2026-11-09-other/](../../.scratch/2026-11-09-other/) | In Progress | 2026-11-09 | sliced lane |
<!-- HARNESS_TRACKER_END -->
MD_END
for ws in sliced other; do
  echo '{"features":[{"id":"US-1","title":"First","status":"in_progress","priority":1}]}' \
    > "$fixture/.scratch/2026-11-09-$ws/feature_list.json"
done

set +e
output="$(bash "$fixture/harness/scripts/auto-harness-generator.sh" --check 2>&1)"
status=$?
set -e
[ "$status" -eq 1 ] || fail_test "two In Progress rows without a pin must fail (exit 1), got $status"
printf '%s' "$output" | grep -Fq "set HARNESS_FEATURE_ID" || fail_test "the refusal must ask for HARNESS_FEATURE_ID"
printf '%s' "$output" | grep -Fq "Feature:    " && fail_test "no row may be selected without a pin"

# The fixture has no prompt files, so --check stops after selection, as in the first case above.
output="$(HARNESS_FEATURE_ID=other bash "$fixture/harness/scripts/auto-harness-generator.sh" --check 2>&1 || true)"
printf '%s' "$output" | grep -Fq "Feature:    other" || fail_test "the pin must select its own row"

set +e
output="$(HARNESS_FEATURE_ID=missing bash "$fixture/harness/scripts/auto-harness-generator.sh" --check 2>&1)"
status=$?
set -e
[ "$status" -eq 1 ] && printf '%s' "$output" | grep -Fq "not an eligible sliced-lane row" ||
  fail_test "a pin to no eligible row must fail loudly (got $status)"

echo "PASS: generator skips single-lane workspaces, picks up approved sliced-lane rows, and needs HARNESS_FEATURE_ID when several rows are In Progress."
