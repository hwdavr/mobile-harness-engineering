#!/usr/bin/env bash
# Run named UI test classes or methods, and never the whole suite. A bare `xcodebuild test`, or one
# whose filter list came out empty, runs the entire scheme; this script refuses that before it builds.
# Run from the app root.

set -euo pipefail

usage() {
  cat >&2 <<'USAGE'
Usage:
  bash harness/scripts/run-ios-ui-tests.sh --udid <simulator-udid> --test <Class[/method]> [--test <Class[/method]> ...]

Options:
  --udid <udid>             Simulator to run on.
  --test <selector>         A UI test class, optionally followed by /method. Repeat for more.
  --result-bundle <path>    Where to write the .xcresult (must not exist yet).

There is no option to run everything: a full UI suite needs the user's approval and its own command.
USAGE
}

refuse() { echo "FAIL: $*" >&2; usage; exit 2; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -L)"
. "$SCRIPT_DIR/ios-targets.sh"

UDID=""
RESULT_BUNDLE=""
SELECTORS=()
while [ "$#" -gt 0 ]; do
  case "$1" in
    --udid|--test|--result-bundle)
      [ "$#" -ge 2 ] && [ -n "$2" ] || refuse "$1 needs a value"
      case "$1" in
        --udid) UDID="$2" ;;
        --test)
          [[ "$2" =~ ^[A-Za-z_][A-Za-z0-9_]*(/[A-Za-z_][A-Za-z0-9_]*)?$ ]] \
            || refuse "not a Class or Class/method selector: '$2'"
          SELECTORS+=("$2") ;;
        --result-bundle) RESULT_BUNDLE="$2" ;;
      esac
      shift 2
      ;;
    -h|--help) usage; exit 0 ;;
    *) refuse "unknown argument: '$1'" ;;
  esac
done
[ -n "$UDID" ] || refuse "--udid is required"
[ "${#SELECTORS[@]}" -gt 0 ] || refuse "name at least one --test; an empty list is never run"

command=(xcodebuild test
  -project "$IOS_XCODE_PROJECT" -scheme "$IOS_XCODE_SCHEME"
  -destination "platform=iOS Simulator,id=$UDID"
  -derivedDataPath Build
  -parallel-testing-enabled NO)
[ -z "$RESULT_BUNDLE" ] || command+=(-resultBundlePath "$RESULT_BUNDLE")
for selector in "${SELECTORS[@]}"; do
  command+=("-only-testing:$IOS_UI_TEST_TARGET/$selector")
done

log="$(mktemp "${TMPDIR:-/tmp}/ios-ui-tests.XXXXXX")"
printf 'COMMAND:'; printf ' %q' "${command[@]}"; printf '\n'
status=0
"${command[@]}" > "$log" 2>&1 || status=$?
grep -E "error:|Test Case .*(passed|failed|skipped)|Executed [0-9]+ test|\*\* TEST" "$log" || true
echo "Log: $log"
if [ "$status" -ne 0 ]; then
  echo "FAIL: xcodebuild exited $status" >&2
  exit "$status"
fi

# xcodebuild succeeds when a selector matches nothing, so each one must show a test that ran.
for selector in "${SELECTORS[@]}"; do
  class="${selector%%/*}"
  method='[A-Za-z0-9_]+'
  [ "$class" = "$selector" ] || method="${selector#*/}"
  grep -Eq "Test Case '-\[$IOS_UI_TEST_TARGET\.$class $method\]' (passed|failed)" "$log" || {
    echo "FAIL: no test ran for selector '$selector'" >&2
    exit 1
  }
done
echo "PASS: ${#SELECTORS[@]} selector(s) ran"
