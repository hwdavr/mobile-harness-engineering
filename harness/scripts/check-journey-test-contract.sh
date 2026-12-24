#!/usr/bin/env bash
# Verifies that a declared navigation/lifecycle regression is a real
# production-entry journey rather than a stateless screen or ViewModel test.
# The source analysis is the app's checker (Kotlin AST / Swift source), named by its platform adapter.
#
# Usage: bash harness/scripts/check-journey-test-contract.sh --platform <android|ios> \
#          --project-root <app> --test-file <file> --test-method <method> --production-entry <entry>

set -euo pipefail

. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib/platform.sh"
harness_platform_init "$@"; shift "$HARNESS_PLATFORM_SHIFT"
exec python3 "$HARNESS_APP_SCRIPTS/$(harness_platform get SOURCE_CHECKER)" journey "$@"
