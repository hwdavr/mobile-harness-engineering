#!/usr/bin/env bash
# Verifies that a rich-text appearance claim is backed by a test asserting the rendered text's
# style runs (Compose AnnotatedString spans / SwiftUI attributed text), not only model or toolbar state.
# The source analysis is the app's checker, named by its platform adapter.
#
# Usage: bash harness/scripts/check-rendered-output-contract.sh --platform <android|ios> \
#          --project-root <app> --test-file <file> --test-method <method> --claim <text>

set -euo pipefail

. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib/platform.sh"
harness_platform_init "$@"; shift "$HARNESS_PLATFORM_SHIFT"
exec python3 "$HARNESS_APP_SCRIPTS/$(harness_platform get SOURCE_CHECKER)" rendered-output "$@"
