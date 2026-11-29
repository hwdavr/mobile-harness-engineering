#!/usr/bin/env bash
# Validate the app's promoted acceptance regression registry (qa-regression/registry.json).
# Each promoted case must trace finding -> discovered case -> fix -> passing revalidation ->
# a committed replay whose SHA-256 still matches.

set -euo pipefail

usage() {
  echo "Usage: $0 [registry.json] [--project-root <dir>]" >&2
  exit 2
}

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

REGISTRY=""
PROJECT_ROOT=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --project-root) PROJECT_ROOT="${2:-}"; [ -n "$PROJECT_ROOT" ] || usage; shift 2 ;;
    -h|--help) usage ;;
    *) [ -z "$REGISTRY" ] || usage; REGISTRY="$1"; shift ;;
  esac
done

PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"
REGISTRY="${REGISTRY:-$PROJECT_ROOT/qa-regression/registry.json}"

command -v jq >/dev/null 2>&1 || fail "jq is required"

if [ ! -e "$REGISTRY" ]; then
  echo "PASS: no promoted acceptance regression cases ($REGISTRY absent)."
  exit 0
fi
jq -e . "$REGISTRY" >/dev/null 2>&1 || fail "invalid registry JSON: $REGISTRY"
[ "$(jq -r '.version // empty' "$REGISTRY")" = "1" ] || fail "registry version must be 1"
jq -e '.cases | type == "array"' "$REGISTRY" >/dev/null || fail "registry cases must be an array"

DUPLICATES="$(jq -r '[.cases[].case_id] | group_by(.) | map(select(length > 1) | .[0]) | join(", ")' "$REGISTRY")"
[ -z "$DUPLICATES" ] || fail "duplicate case_id: $DUPLICATES"

sha256_of() {
  if command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | awk '{print $1}'
  else
    sha256sum "$1" | awk '{print $1}'
  fi
}

REQUIRED_FIELDS=(
  case_id title feature
  expected_source.path expected_source.section
  origin.finding_id origin.suite_id origin.run_id
  fix.pr fix.regression_test
  promoted_from.suite_id promoted_from.run_id promoted_from.result
  replay.path replay.sha256 status
)

COUNT="$(jq '.cases | length' "$REGISTRY")"
for ((i = 0; i < COUNT; i++)); do
  ENTRY="$(jq -c ".cases[$i]" "$REGISTRY")"
  ID="$(jq -r '.case_id // "<missing case_id>"' <<<"$ENTRY")"

  for field in "${REQUIRED_FIELDS[@]}"; do
    value="$(jq -r ".${field} // empty | tostring" <<<"$ENTRY")"
    [ -n "$value" ] || fail "$ID: missing $field"
  done
  jq -e '.ac_ids | type == "array" and length > 0' <<<"$ENTRY" >/dev/null \
    || fail "$ID: ac_ids must be a non-empty array"

  STATUS="$(jq -r '.status' <<<"$ENTRY")"
  case "$STATUS" in
    active) ;;
    retired)
      [ -n "$(jq -r '.retired_reason // empty' <<<"$ENTRY")" ] || fail "$ID: retired entry needs retired_reason" ;;
    *) fail "$ID: status must be active or retired, found '$STATUS'" ;;
  esac

  [ "$(jq -r '.promoted_from.result' <<<"$ENTRY")" = "PASS" ] \
    || fail "$ID: promoted_from.result must be PASS"

  for rel in expected_source.path fix.regression_test replay.path; do
    path="$(jq -r ".${rel}" <<<"$ENTRY")"
    case "$path" in /*|*..*) fail "$ID: $rel must be a project-relative path without '..': $path" ;; esac
    [ -s "$PROJECT_ROOT/$path" ] || fail "$ID: $rel not found or empty: $path"
  done

  REPLAY="$(jq -r '.replay.path' <<<"$ENTRY")"
  case "$REPLAY" in
    qa-regression/*.ad) ;;
    *) fail "$ID: replay.path must be a .ad file under qa-regression/: $REPLAY" ;;
  esac
  EXPECTED_SHA="$(jq -r '.replay.sha256' <<<"$ENTRY")"
  ACTUAL_SHA="$(sha256_of "$PROJECT_ROOT/$REPLAY")"
  [ "$EXPECTED_SHA" = "$ACTUAL_SHA" ] \
    || fail "$ID: replay sha256 mismatch: expected $EXPECTED_SHA, found $ACTUAL_SHA"
done

echo "PASS: $COUNT promoted acceptance regression case(s) trace to a fix and a matching replay."
