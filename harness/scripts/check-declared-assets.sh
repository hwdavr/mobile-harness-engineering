#!/usr/bin/env bash
# Validates that offline assets declared in implementation-plan.md, test-plan.md, or summary.md slice tests
# actually exist on disk in the app; the candidate asset locations come from the app's
# <app>/harness/platform_adapter.py (ASSET_ROOTS / asset_candidates).
#
# Usage: bash harness/scripts/check-declared-assets.sh --platform <android|ios> <docs-directory>
#
# Scans for file:///android_asset/ references, extracts the relative path,
# and asserts each file exists and is non-empty.
# Exits 0 if all declared assets are present, 1 if any are missing.

set -e

. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib/platform.sh"
harness_platform_init "$@"; shift "$HARNESS_PLATFORM_SHIFT"
APP_ROOT="${HARNESS_PROJECT_ROOT:-$HARNESS_APP_ROOT}"

DOCS_DIR="${1:-}"

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

if [ -z "$DOCS_DIR" ]; then
  echo "Usage: bash harness/scripts/check-declared-assets.sh --platform <android|ios> <docs-directory>" >&2
  exit 2
fi

[ -d "$DOCS_DIR" ] || fail "missing docs directory $DOCS_DIR"

PREFIX="$(harness_platform get ASSET_URL_PREFIX)"

# Collect all asset references from the plan, the single-change test plan, and the slice tests
DECLARED_ASSETS=""
for doc in "$DOCS_DIR/implementation-plan.md" "$DOCS_DIR/test-plan.md" "$DOCS_DIR/summary.md"; do
  [ -f "$doc" ] || continue
  found=$(grep -oE "${PREFIX}[^)\"'\` >]+" "$doc" 2>/dev/null || true)
  if [ -n "$found" ]; then
    DECLARED_ASSETS="$DECLARED_ASSETS
$found"
  fi
done

# Deduplicate
DECLARED_ASSETS=$(printf '%s\n' "$DECLARED_ASSETS" | sort -u | sed '/^[[:space:]]*$/d')

if [ -z "$DECLARED_ASSETS" ]; then
  echo "PASS: no ${PREFIX} references found in docs — nothing to check."
  exit 0
fi

MISSING_COUNT=0
while IFS= read -r asset_url; do
  [ -n "$asset_url" ] || continue
  relative_path="${asset_url#"$PREFIX"}"
  full_path=""
  while IFS= read -r candidate; do
    [ -n "$candidate" ] || continue
    [ -n "$full_path" ] || full_path="$APP_ROOT/$candidate"
    if [ -f "$APP_ROOT/$candidate" ]; then
      full_path="$APP_ROOT/$candidate"
      break
    fi
  done <<CANDIDATES
$(harness_platform call asset_candidates "$relative_path")
CANDIDATES

  if [ ! -f "$full_path" ]; then
    echo "FAIL: declared asset '$asset_url' is missing on disk at $full_path" >&2
    MISSING_COUNT=$((MISSING_COUNT + 1))
  elif [ ! -s "$full_path" ]; then
    echo "FAIL: declared asset '$asset_url' exists but is empty at $full_path" >&2
    MISSING_COUNT=$((MISSING_COUNT + 1))
  else
    echo "OK: $relative_path ($(wc -c < "$full_path" | tr -d ' ') bytes)"
  fi
done <<EOF
$DECLARED_ASSETS
EOF

if [ "$MISSING_COUNT" -gt 0 ]; then
  fail "$MISSING_COUNT declared asset(s) are missing or empty"
fi

echo "PASS: all declared offline assets exist on disk."
