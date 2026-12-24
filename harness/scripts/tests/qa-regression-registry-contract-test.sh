#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
VALIDATOR="$PROJECT_ROOT/harness/scripts/check-qa-regression-registry.sh"
EXAMPLE="$PROJECT_ROOT/harness/templates/qa-regression-registry.example.json"
APP="$(mktemp -d "${TMPDIR:-/tmp}/qa-regression-contract.XXXXXX")"
trap 'rm -rf "$APP"' EXIT

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

expect_failure() {
  local expected="$1"
  shift
  local output status
  set +e
  output=$("$@" 2>&1)
  status=$?
  set -e
  [ "$status" -ne 0 ] || fail "command unexpectedly passed: $*"
  printf '%s\n' "$output" | grep -Fq "$expected" \
    || fail "failure did not contain '$expected': $output"
}

check() {
  bash "$VALIDATOR" "$APP/qa-regression/$1" --project-root "$APP"
}

# No registry yet is a valid state with an explicit message.
bash "$VALIDATOR" --project-root "$APP" | grep -Fq "no promoted acceptance regression cases" \
  || fail "absent registry was not reported"

mkdir -p "$APP/qa-regression/payment" "$APP/docs/product/requirements" \
  "$APP/app/src/test/java/example"
printf 'open com.example\nclick "Pay"\nclick "Pay"\nclose\n' > "$APP/qa-regression/payment/PAYMENT_002.ad"
printf '# Payment\n' > "$APP/docs/product/requirements/payment.md"
printf 'class PaymentRepositoryIdempotencyTest\n' \
  > "$APP/app/src/test/java/example/PaymentRepositoryIdempotencyTest.kt"
SHA="$(shasum -a 256 "$APP/qa-regression/payment/PAYMENT_002.ad" | awk '{print $1}')"

jq --arg sha "$SHA" '.cases[0].replay.sha256 = $sha
  | .cases[0].fix.regression_test = "app/src/test/java/example/PaymentRepositoryIdempotencyTest.kt"' \
  "$EXAMPLE" > "$APP/qa-regression/registry.json"
check registry.json >/dev/null

jq '.cases[0].replay.sha256 = "0000"' "$APP/qa-regression/registry.json" > "$APP/qa-regression/stale.json"
expect_failure "replay sha256 mismatch" check stale.json

jq '.cases[0].promoted_from.result = "FAIL"' "$APP/qa-regression/registry.json" > "$APP/qa-regression/failed.json"
expect_failure "promoted_from.result must be PASS" check failed.json

jq 'del(.cases[0].origin.finding_id)' "$APP/qa-regression/registry.json" > "$APP/qa-regression/untraced.json"
expect_failure "missing origin.finding_id" check untraced.json

jq '.cases[0].fix.regression_test = "app/src/test/Missing.kt"' "$APP/qa-regression/registry.json" \
  > "$APP/qa-regression/nofix.json"
expect_failure "fix.regression_test not found" check nofix.json

jq '.cases += [.cases[0]]' "$APP/qa-regression/registry.json" > "$APP/qa-regression/dupe.json"
expect_failure "duplicate case_id: PAYMENT_002" check dupe.json

jq '.cases[0].status = "retired"' "$APP/qa-regression/registry.json" > "$APP/qa-regression/retired.json"
expect_failure "retired entry needs retired_reason" check retired.json

jq '.cases[0].replay.path = "../outside.ad"' "$APP/qa-regression/registry.json" > "$APP/qa-regression/escape.json"
expect_failure "must be a project-relative path" check escape.json

echo "PASS: promoted regression cases must trace to a fix, a PASS revalidation and an unchanged replay."
