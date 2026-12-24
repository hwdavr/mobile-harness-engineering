#!/usr/bin/env bash
# Contract test: the slice gates read a sliced workspace planned on or after 2026-12-08 (plan
# `## Slices` + `## Verification Strategy`, outcome tasks.md, slice Tests and Test Evidence in
# summary.md, status from stage receipts; no test-plan.md and no feature_list.json).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
S="$ROOT/harness/scripts"
FIXTURE="$(mktemp -d "${TMPDIR:-/tmp}/slice-layout-gates.XXXXXX")"
trap 'rm -rf "$FIXTURE" "$FIXTURE.link"' EXIT
WS="$FIXTURE/.scratch/2026-12-09-demo"
export HARNESS_PROJECT_ROOT="$FIXTURE"

fail_test() { echo "FAIL: $1" >&2; exit 1; }
expect_ok() {  # $1 = label, rest = command
  local label="$1" output
  shift
  output=$("$@" 2>&1) || { echo "$output" >&2; fail_test "$label"; }
}
expect_failure() {  # $1 = expected diagnostic, rest = command
  local expected="$1" output
  shift
  if output=$("$@" 2>&1); then fail_test "accepted a fixture that should report: $expected"; fi
  printf '%s\n' "$output" | grep -Fq -- "$expected" || { echo "$output" >&2; fail_test "missing diagnostic: $expected"; }
}
receipt() {  # $1 = scope, $2 = stage, $3 = status
  printf '{"time":"2026-12-09T10:00:00+00:00","stage":"%s","status":"%s","scope":"%s"}\n' "$2" "$3" "$1" \
    >> "$WS/evidence/stage-receipts.jsonl"
}

write_workspace() {
  rm -rf "$WS"
  mkdir -p "$WS/evidence" "$FIXTURE/app/src/test/java/example"
  cat > "$FIXTURE/app/src/test/java/example/DemoTest.kt" <<'KT'
package example

import org.junit.Test

class DemoTest {
    @Test
    fun savesNote() {
        check(true)
    }
}
KT
  cat > "$WS/implementation-plan.md" <<'MD'
# Implementation Plan

**Feature ID**: `demo`
**Lane**: sliced

## Rule Applicability

| Rule ID | Rule document | Decision | Feature-specific trigger or reason | Planned work and evidence |
|---|---|---|---|---|
| ARCH | `android-architecture.md` | Required | layers | review |
| IMPL | `implementation-rules.md` | Required | behavior | tests |
| TEST | `testing-strategy.md` | Required | tests | acceptance tests |
| SUI | `compose-rules.md` | Not applicable — no UI change | | |
| L10N | `localization-rules.md` | Not applicable — no copy | | |
| NAV | `navigation-rules.md` | Not applicable — no route change | | |
| API | `api-contract-rules.md` | Not applicable — no API | | |
| OBS | `observability.md` | Not applicable — no new async boundary | | |
| ANL | `analytics-rules.md` | Not applicable — analytics: none | | |
| SEC | `android-security.md` | Not applicable — no auth or storage change | | |

## Slices

| Slice | Title | Priority | Depends on | Independent test | Affects UI | Visual verification | Journey required | Journey reason |
|---|---|---|---|---|---|---|---|---|
| US-1 | Save note | 1 | none | Save a note | No | No | No | Same screen |
| US-2 | Delete note | 2 | US-1 | Delete a note | No | No | No | Same screen |

## Verification Strategy

### Rule Verification

| Required Rule ID | Planned verification |
|---|---|
| ARCH | review |
| IMPL | acceptance tests |
| TEST | acceptance tests |

### Acceptance Coverage

| Source requirement | Capability file | Requirement summary | User story | Test layer | Handling |
|---|---|---|---|---|---|
| AC-001 | `notes.md` | Save | US-1 | JVM integration | In scope |
| AC-002 | `notes.md` | Delete | US-2 | JVM integration | In scope |

## Platform Capability & Environment Contract

- **Platform-bound**: No — local text storage only
MD
  printf '%s\n' '# Tasks' '' '## US-1 — Save note' '' '- [x] T001 Notes can be saved (AC-001) — commit `abc1234`' \
    '' '## US-2 — Delete note' '' '- [ ] T002 Notes can be deleted (AC-002)' > "$WS/tasks.md"
  cat > "$WS/summary.md" <<'MD'
# Change Summary

## Slice US-1

### Tests

| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |
|---|---|---|---|---|---|---|---|
| TC-US-1-01 | AC-001 | JVM integration | `app/src/test/java/example/DemoTest.kt#savesNote` | N/A — no API | Given no notes, save one | The note is stored | `./gradlew testDebugUnitTest --tests example.DemoTest` |

### Test Evidence

| Test ID | Executed command | Exit status | Result |
|---|---|---|---|
| TC-US-1-01 | `./gradlew testDebugUnitTest --tests example.DemoTest` | 0 | 1 test passed |

## Slice US-2

Not started.
MD
}

# --- the owning files are consistent, and the rendered views carry them -------------------------
write_workspace
expect_ok "slice_plan check rejected a consistent workspace" python3 "$S/lib/slice_plan.py" check "$WS"
python3 "$S/lib/slice_plan.py" features "$WS" | python3 -c '
import json, sys
d = json.load(sys.stdin)
f = {x["id"]: x for x in d["features"]}
assert f["US-1"]["acceptance_test_ids"] == ["TC-US-1-01"], f["US-1"]
assert f["US-1"]["evidence"][0]["exit_status"] == 0, f["US-1"]["evidence"]
assert f["US-2"]["acceptance_test_ids"] == [] and f["US-2"]["depends_on"] == ["US-1"], f["US-2"]
assert d["platform_validation"] == {"required": False, "unsupported_environment_policy": "fail_loudly",
                                    "reason": "local text storage only"}, d["platform_validation"]
' || fail_test "slice_plan.py features view does not match the owning files"
python3 "$S/lib/slice_plan.py" features "$WS" --tested-only | grep -Fq '"US-2"' \
  && fail_test "--tested-only must leave out a slice without a Tests table"

# --- acceptance traceability and journey planning read the slice tables ------------------------
expect_ok "traceability --planning rejected the slice Tests table" \
  bash "$S/check-acceptance-test-traceability.sh" --platform android "$WS" --planning
expect_ok "traceability --test rejected slice US-1" \
  bash "$S/check-acceptance-test-traceability.sh" --platform android "$WS" --test US-1
expect_failure "slice US-2 has no tests" \
  bash "$S/check-acceptance-test-traceability.sh" --platform android "$WS" --test US-2
expect_ok "journey planning rejected a slice with Journey required = No" \
  bash "$S/check-journey-planning-contract.sh" --platform android "$WS"

# A project root reached through a symlink accepts the resolved workspace path (check-stage-artifacts.sh
# passes `pwd -P`), and still rejects a path outside .scratch/.
ln -s "$FIXTURE" "$FIXTURE.link"
REAL_WS="$(cd "$WS" && pwd -P)"
for gate in check-acceptance-test-traceability.sh check-journey-planning-contract.sh; do
  expect_ok "$gate rejected the symlink-resolved workspace path" \
    env HARNESS_PROJECT_ROOT="$FIXTURE.link" bash "$S/$gate" --platform android "$REAL_WS"
  expect_failure "feature directory must stay under .scratch/" \
    env HARNESS_PROJECT_ROOT="$FIXTURE.link" bash "$S/$gate" --platform android "$(cd "$FIXTURE" && pwd -P)/app"
done
rm "$FIXTURE.link"

# A slice's Tests table must cover the ACs the plan's Acceptance Coverage gives it.
write_workspace
sed 's/| TC-US-1-01 | AC-001 |/| TC-US-1-01 | AC-009 |/' "$WS/summary.md" > "$WS/summary.tmp" && mv "$WS/summary.tmp" "$WS/summary.md"
expect_failure "no test covers AC-001 (planned for US-1 in Acceptance Coverage)" \
  python3 "$S/lib/slice_plan.py" check "$WS"
write_workspace
sed 's/| TC-US-1-01 | AC-001 |/| TC-1 | AC-001 |/' "$WS/summary.md" > "$WS/summary.tmp" && mv "$WS/summary.tmp" "$WS/summary.md"
expect_failure "TC-1 must be named TC-US-1-NN" python3 "$S/lib/slice_plan.py" check "$WS"

# --- status comes from receipts; the lifecycle reader agrees -----------------------------------
write_workspace
status_of() { python3 "$S/lib/slice_plan.py" status "$WS" | awk -v id="$1" '$1==id {print $2}'; }
[ "$(status_of US-1)" = not_started ] || fail_test "US-1 without receipts must be not_started"
receipt US-1 "Implementation" complete
[ "$(status_of US-1)" = in_progress ] || fail_test "US-1 with receipts but no Update State must be in_progress"
receipt US-1 "Update State" complete
[ "$(status_of US-1)" = passing ] || fail_test "US-1 with Update State complete must be passing"
receipt US-2 "Test" blocked
[ "$(status_of US-2)" = blocked ] || fail_test "US-2 with a blocked stage must be blocked"

# --- the context index loads only the current slice's summary section --------------------------
write_workspace
INDEX=$(bash "$S/print-context-index.sh" --platform android --feature-dir "$WS" --slice US-1 2>&1) \
  || { echo "$INDEX" >&2; fail_test "print-context-index.sh rejected a slice-layout workspace"; }
printf '%s\n' "$INDEX" | grep -Fq "only the ## Slice US-1 section of" \
  || { echo "$INDEX" >&2; fail_test "context index must load only the US-1 section of summary.md"; }

echo "PASS: slice gates read the plan's Slices and Verification Strategy, tasks.md, summary.md slice tables, and receipt status."
