#!/usr/bin/env bash
# run-ios-ui-tests.sh never starts an unfiltered run, returns xcodebuild's failure, and rejects a
# selector that ran nothing.
set -euo pipefail
SCRIPTS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/ios-ui-contract.XXXXXX")"; trap 'rm -rf "$TMP"' EXIT
fail() { echo "FAIL: $*" >&2; exit 1; }

mkdir -p "$TMP/app/harness/scripts" "$TMP/bin"
cp "$SCRIPTS/run-ios-ui-tests.sh" "$SCRIPTS/ios-targets.sh" "$TMP/app/harness/scripts/"
cat > "$TMP/app/harness/platform_adapter.py" <<'PY'
import sys
print({"XCODE_PROJECT": "Fixture.xcodeproj"}.get(sys.argv[1], "FixtureUITests" if "UI" in sys.argv[1] else "Fixture"))
PY
cat > "$TMP/bin/xcodebuild" <<'EOS'
#!/usr/bin/env bash
printf '%s\n' "$@" > "$FAKE_ARGS"
echo "$FAKE_OUTPUT"
exit "${FAKE_STATUS:-0}"
EOS
chmod +x "$TMP/bin/xcodebuild"
export FAKE_ARGS="$TMP/args" FAKE_OUTPUT="" PATH="$TMP/bin:$PATH" TMPDIR="$TMP"
run() { (cd "$TMP/app" && bash harness/scripts/run-ios-ui-tests.sh "$@" 2>&1); }

# Nothing that yields no filter may reach xcodebuild.
for args in "--udid X" "--udid X --test" "--udid X --test " "--udid X --all" "--test A"; do
  rm -f "$FAKE_ARGS"
  status=0
  # shellcheck disable=SC2086
  out="$(run $args)" || status=$?
  [ "$status" -eq 2 ] || fail "'$args' exited $status: $out"
  [ ! -e "$FAKE_ARGS" ] || fail "'$args' started xcodebuild"
done
status=0; out="$(run --udid X --test "")" || status=$?
[ "$status" -eq 2 ] && [ ! -e "$FAKE_ARGS" ] || fail "empty selector accepted: $out"

FAKE_OUTPUT="Test Case '-[FixtureUITests.ATests testOne]' passed (1.0 seconds)."
out="$(run --udid X --test ATests)" || fail "class selector rejected: $out"
grep -Fxq -- "-only-testing:FixtureUITests/ATests" "$FAKE_ARGS" || fail "filter missing: $(cat "$FAKE_ARGS")"
out="$(run --udid X --test ATests/testOne)" || fail "method selector rejected: $out"

status=0; out="$(run --udid X --test ATests --test Missing)" || status=$?
[ "$status" -eq 1 ] && [[ "$out" == *"no test ran for selector 'Missing'"* ]] || fail "unmatched selector passed: $out"

status=0; out="$(FAKE_STATUS=65 run --udid X --test ATests)" || status=$?
[ "$status" -eq 65 ] || fail "xcodebuild failure became $status: $out"

echo "PASS: run-ios-ui-tests contract"
