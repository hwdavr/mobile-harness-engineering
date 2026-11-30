#!/usr/bin/env bash
set -euo pipefail

# Ported from the android app: exercises the common gate with --platform android.
COMMON_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../../.." && pwd)"
APP_ROOT="$COMMON_ROOT/android"
export HARNESS_PLATFORM=android
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$SCRIPT_DIR/ime-state-boundary-contract-test.py"
