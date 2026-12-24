#!/usr/bin/env bash
# Contract test for check-declared-assets.sh
# Verifies the validator accepts present assets and rejects missing ones.

set -e

# Ported from the ios app: exercises the common gate with --platform ios.
COMMON_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../../.." && pwd)"
APP_ROOT="$COMMON_ROOT/ios"
export HARNESS_PLATFORM=ios
# iOS target names come from ios/harness/platform_adapter.py; this test never hardcodes them.
APP_TARGET="$(python3 "$COMMON_ROOT/harness/scripts/lib/harness_platform.py" ios get APP_TARGET)"
UNIT_TEST_TARGET="$(python3 "$COMMON_ROOT/harness/scripts/lib/harness_platform.py" ios get UNIT_TEST_TARGET)"
UI_TEST_TARGET="$(python3 "$COMMON_ROOT/harness/scripts/lib/harness_platform.py" ios get UI_TEST_TARGET)"
: "${APP_TARGET:?}" "${UNIT_TEST_TARGET:?}" "${UI_TEST_TARGET:?}"
export APP_TARGET UNIT_TEST_TARGET UI_TEST_TARGET
REPO_ROOT="$COMMON_ROOT"
VALIDATOR="$REPO_ROOT/harness/scripts/check-declared-assets.sh"
fixture_root=$(mktemp -d "${TMPDIR:-/tmp}/declared-assets-test.XXXXXX")
trap 'rm -rf "$fixture_root"' EXIT

expect_failure() {
  local expected="$1"
  shift
  local output
  if output=$("$@" 2>&1); then
    echo "FAIL: validator unexpectedly accepted fixture" >&2
    exit 1
  fi
  printf '%s\n' "$output" | grep -Fq "$expected" || {
    echo "FAIL: validator did not report '$expected'." >&2
    printf '%s\n' "$output" >&2
    exit 1
  }
}

# --- Positive case: no asset references → PASS ---
no_assets="$fixture_root/no-assets"
mkdir -p "$no_assets"
printf '%s\n' '# Spec' '## Overview' 'A simple feature with no offline assets.' \
  > "$no_assets/implementation-plan.md"
(cd "$REPO_ROOT" && bash "$VALIDATOR" "$no_assets")

# --- Positive case: asset reference + file exists → PASS ---
present_asset="$fixture_root/present-asset"
mkdir -p "$present_asset"
printf '%s\n' '# Spec' '## Overview' \
  'The WebView loads `file:///android_asset/mermaid/mermaid.min.js` offline.' \
  > "$present_asset/implementation-plan.md"
# The actual asset should already exist from the bug fix
if [ -f "$APP_ROOT/${APP_TARGET}/assets/mermaid/mermaid.min.js" ]; then
  (cd "$REPO_ROOT" && bash "$VALIDATOR" "$present_asset")
else
  echo "SKIP: mermaid.min.js not on disk — skipping positive-present test"
fi

# --- Negative case: asset reference + file missing → FAIL ---
missing_asset="$fixture_root/missing-asset"
mkdir -p "$missing_asset"
printf '%s\n' '# Spec' '## Overview' \
  'The WebView loads `file:///android_asset/nonexistent/engine.js` offline.' \
  > "$missing_asset/implementation-plan.md"
expect_failure "declared asset" \
  bash "$VALIDATOR" "$missing_asset"

# --- Negative case: asset reference in test-plan.md + missing → FAIL ---
missing_contract_asset="$fixture_root/missing-contract-asset"
mkdir -p "$missing_contract_asset"
printf '%s\n' '# Sprint Contract' '## Overview' \
  'Uses `file:///android_asset/charts/chart-engine.js` for rendering.' \
  > "$missing_contract_asset/test-plan.md"
printf '%s\n' '# Spec' > "$missing_contract_asset/implementation-plan.md"
expect_failure "declared asset" \
  bash "$VALIDATOR" "$missing_contract_asset"

echo "PASS: declared-assets validator accepts present assets and rejects missing ones."
