#!/usr/bin/env bash
# Completion checks live in each slice's summary.md section (summary-template.md ### Completion Checks):
# core checks plus one row per conditional trigger, each omitted trigger with an N/A reason.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
TEMPLATE="$PROJECT_ROOT/harness/templates/summary-template.md"

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

[ ! -e "$PROJECT_ROOT/harness/templates/clean-state-checklist-template.md" ] \
  || fail "clean-state-checklist-template.md must not exist; completion checks live in summary.md"
SECTION=$(awk '/^### Completion Checks$/ { on = 1; next } on && /^#{1,3} / { exit } on { print }' "$TEMPLATE")
[ -n "$SECTION" ] || fail "summary template has no '### Completion Checks' slice section"
grep -Fq 'Core checks' <<< "$SECTION" || fail "completion checks are missing the core checks"
grep -Fq 'check-full-source-rules.sh' <<< "$SECTION" || fail "core checks must run the full source-rule bundle"
for trigger in API ROOM NAV UI PLATFORM OBS RESET ADR; do
  grep -Eq "^\| $trigger " <<< "$SECTION" || fail "completion checks are missing the $trigger conditional row"
done
grep -Fq 'N/A — <reason>' <<< "$SECTION" || fail "completion checks do not require an explicit N/A reason"

for forbidden in 'JSON log payloads' 'VERBOSE to ASSERT' 'documentId' \
  'every IPC channel and background service invocation is logged'; do
  if grep -Fq "$forbidden" <<< "$SECTION"; then
    fail "completion checks contain contradictory logging guidance: $forbidden"
  fi
done
grep -Fq 'rule `OBS`' <<< "$SECTION" || fail "observability completion check must reference the authoritative rule"

echo "PASS: completion checks distinguish core and conditional scope without logging conflicts."
