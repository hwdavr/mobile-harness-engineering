#!/usr/bin/env bash
# Runs the platform-specific contract tests of the common workflow gates
# (harness/scripts/tests/platform/<android|ios>/), one app at a time, and reports every failure.
# The platform-neutral gate tests (harness/scripts/tests/*-contract-test.*) run per platform themselves.
#
# Usage: bash harness/scripts/tests/run-platform-gate-tests.sh [android|ios]...   (default: both)
set -uo pipefail

TESTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/platform"
[ $# -gt 0 ] || set -- android ios

failed=0
passed=0
for platform in "$@"; do
  case "$platform" in
    android|ios) ;;
    *) echo "usage: $0 [android|ios]..." >&2; exit 2 ;;
  esac
  for test in "$TESTS_DIR/$platform"/*-test.sh "$TESTS_DIR/$platform"/*-test.py; do
    [ -f "$test" ] || continue
    case "$test" in
      *.py) runner=python3 ;;
      *) runner=bash ;;
    esac
    if output=$(HARNESS_PLATFORM="$platform" "$runner" "$test" 2>&1); then
      echo "PASS $platform $(basename "$test")"
      passed=$((passed + 1))
    else
      echo "FAIL $platform $(basename "$test")"
      printf '%s\n' "$output" | tail -n 15 | sed 's/^/    /'
      failed=$((failed + 1))
    fi
  done
done

echo "$passed passed, $failed failed"
[ "$failed" -eq 0 ]
