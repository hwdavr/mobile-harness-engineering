#!/usr/bin/env bash
# Contract test for generated stage progress (harness/scripts/record-stage.py, lib/stage_progress.py)
# and its enforcement in the Claude hooks.
# Invariant: every lane keeps one summary.md whose Stage Progress table and Status line are computed
# from stage receipts. A stage is recorded only by a passing gate or command, an existing evidence
# path, or an explicit N/A / Blocked reason; hand edits, skipped stages, and missing platforms are
# detected, and a dirty session cannot stop while they remain.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
RECORD="$PROJECT_ROOT/harness/scripts/record-stage.py"
HOOKS="$PROJECT_ROOT/harness/scripts/claude_hooks.py"
TEST_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/stage-progress-contract.XXXXXX")
trap 'rm -rf "$TEST_ROOT"' EXIT
unset HARNESS_UNATTENDED

fail() { echo "FAIL: $1" >&2; exit 1; }
rec() { python3 "$RECORD" "$WS" "$@"; }
row() { grep -E "^\| $1 \| $2 \| [^|]* \| $3 \|" "$WS/summary.md" >/dev/null || { cat "$WS/summary.md" >&2; fail "expected row: $1 [$2] $3"; }; }

new_ws() {  # new_ws <name> <type>
  WS="$TEST_ROOT/project/.scratch/$1"
  mkdir -p "$WS"
  printf '# Change Summary — demo\n\n**Type**: %s\n**Status**: Planning\n\n## Stage Progress\n\n| Stage | Status |\n|---|---|\n\n## Open Items\n\n- None\n' \
    "$2" > "$WS/summary.md"
}

# --- bug-fix workspace (current layout, no test-plan.md): rows, platforms, failing commands, N/A
new_ws 2026-01-01-fix-demo bugfix
rec --render >/dev/null
grep -q "STAGE_PROGRESS_START" "$WS/summary.md" || fail "--render must replace the hand-written section with the generated table"
row "Root Cause & Reproduction" "—" Pending
row "Code Quality Fix" "—" Pending
grep -q "^\*\*Status\*\*: In Progress — next: Root Cause & Reproduction (Pending)$" "$WS/summary.md" ||
  fail "the Status line must be derived from the receipts"

set +e; rec --stage "Root Cause & Reproduction" --platform android -- false >/dev/null 2>&1; code=$?; set -e
[ "$code" -eq 1 ] || fail "a failing command must pass its exit status through (got $code)"
[ ! -s "$WS/evidence/stage-receipts.jsonl" ] || fail "a failing command must not be recorded"

rec --stage "Root Cause & Reproduction" --platform android -- true >/dev/null
rec --stage "Fix Plan Approval" --platform android -- true >/dev/null
rec --stage "Fix Plan Approval" --platform ios -- true >/dev/null
row "Root Cause & Reproduction" "—" Partial      # ios has receipts in this workspace, so android alone is partial
row "Fix Plan Approval" "—" Complete
rec --stage "Root Cause & Reproduction" --platform ios -- true >/dev/null
row "Root Cause & Reproduction" "—" Complete

set +e; rec --stage "Specfy" --na x >/dev/null 2>&1; code=$?; set -e
[ "$code" -eq 2 ] || fail "an unknown stage name must be rejected"
set +e; rec --stage Testing >/dev/null 2>&1; code=$?; set -e
[ "$code" -eq 2 ] || fail "recording needs a command, evidence, N/A, or Blocked reason"
set +e; rec --stage Testing --evidence missing.log >/dev/null 2>&1; code=$?; set -e
[ "$code" -eq 1 ] || fail "missing evidence must not be recorded"

rec --check >/dev/null || fail "a consistent workspace must pass --check"

# --- skipped stage and hand edits are detected --------------------------------
rec --stage Testing --platform android -- true >/dev/null
rec --stage Testing --platform ios -- true >/dev/null
set +e; out=$(rec --check 2>&1); code=$?; set -e
[ "$code" -eq 1 ] && printf '%s' "$out" | grep -q "'Implementation' is Pending but the later stage 'Testing'" ||
  fail "a stage left open before a completed stage must fail --check: $out"
rec --stage Implementation --evidence summary.md >/dev/null
rec --check >/dev/null || fail "recording the skipped stages must clear the order failure"

sed -i.bak 's/| Code Quality Fix | — | — | Pending |/| Code Quality Fix | — | — | Complete |/' "$WS/summary.md"
set +e; out=$(rec --check 2>&1); code=$?; set -e
[ "$code" -eq 1 ] && printf '%s' "$out" | grep -q "differs from the receipts" || fail "a hand-edited table must fail --check: $out"
rec --render >/dev/null
row "Code Quality Fix" "—" Pending

set +e; rec --check --require-complete >/dev/null 2>&1; code=$?; set -e
[ "$code" -eq 1 ] || fail "--require-complete must fail while stages are open"
rec --check --require-complete --through Testing >/dev/null || fail "--through must limit --require-complete"
rec --stage "Code Quality Fix" --platform android --blocked "no device connected" >/dev/null
row "Code Quality Fix" "—" Blocked
set +e; rec --check --require-complete >/dev/null 2>&1; code=$?; set -e
[ "$code" -eq 1 ] || fail "a Blocked stage is not complete"
rec --stage "Code Quality Fix" --evidence summary.md >/dev/null
rec --check --require-complete >/dev/null || fail "all stages recorded must pass --require-complete"
grep -q '^\*\*Status\*\*: Complete$' "$WS/summary.md" || fail "a fully recorded workspace has Status Complete"

# --- an all-platform block ends only when every platform is recorded after it ----
new_ws 2026-01-01-unblocked feature
rec --stage "Specify & Clarify" --platform android -- true >/dev/null
rec --stage "Specify & Clarify" --platform ios -- true >/dev/null
rec --stage "UX Design" --blocked "frames unfinished" >/dev/null
row "UX Design" "—" Blocked
rec --stage "UX Design" --platform android -- true >/dev/null
row "UX Design" "—" Blocked
rec --stage "UX Design" --platform ios -- true >/dev/null
row "UX Design" "—" Complete
rec --stage "UX Design" --platform ios --blocked "font missing" >/dev/null
row "UX Design" "—" Blocked

# --- a feature before feature_list.json shows only the planning rows ----------
new_ws 2026-01-01-planning feature
rec --render >/dev/null
row "Approval" "—" Pending
! grep -qE "^\| (Orient|Implementation|Testing|Code Quality Fix) \|" "$WS/summary.md" ||
  fail "a feature has no generator rows until feature_list.json defines its slices"

# --- sliced lane and fix pass rows --------------------------------------------
new_ws 2026-01-01-sliced feature
printf '{"features":[{"id":"US-1","priority":1,"status":"passing"},{"id":"US-2","priority":2,"status":"not_started"}]}\n' > "$WS/feature_list.json"
rec --stage Orient --slice US-1 -- true >/dev/null
row Orient US-1 Complete
row Orient US-2 Pending
! grep -q "| Code Quality Fix | — |" "$WS/summary.md" || fail "a sliced feature has no feature-scope generator rows"
! grep -q "| Fix Orient |" "$WS/summary.md" || fail "fix rows appear only after a fix pass starts"
rec --stage "Fix Orient" --fix --evidence summary.md >/dev/null
row "Fix Orient" fix Complete
row "Fix Re-verify" fix Pending
rec --status | grep -q "slices 1/2 passing, next US-2" || fail "--status must report slice progress"

# A retired stage retains its original position only for slices with an existing receipt.
printf '%s\n' '{"stage":"Install App To Device","scope":"US-1","platform":"ios","status":"complete","time":"2026-01-02T01:00:00Z"}' \
  >> "$WS/evidence/stage-receipts.jsonl"
rec --render >/dev/null
awk -F ' *\\| *' '
  $2 == "Clean Exit" && $3 == "US-1" { exitRow = NR }
  $2 == "Install App To Device" && $3 == "US-1" { installRow = NR }
  $2 == "Orient" && $3 == "US-2" { nextRow = NR }
  END { if (!exitRow || installRow != exitRow + 1 || nextRow != installRow + 1) exit 1 }
' "$WS/summary.md" || fail "the historical install row must stay at the end of its slice"
! grep -q "| Install App To Device | US-2 |" "$WS/summary.md" ||
  fail "a retired stage must not return for a slice without receipts"

# --- bug fix profile and legacy import -----------------------------------------
new_ws 2026-01-01-fix-crash bugfix
touch "$WS/test-plan.md"   # written before 2026-12-09: the bug-fixing-legacy profile
printf '# Change Summary\n\n**Type**: bugfix\n**Status**: Done\n\n## Stage Progress\n\n| Stage | Status | Timestamp | Notes |\n|---|---|---|---|\n| Bug Context & Root Cause | ✅ Complete | 2026-01-01 | ok |\n| Bug Reproduction | In Progress | — | |\n\n## Open Items\n' > "$WS/summary.md"
rec --import-legacy | grep -q "Imported 1 legacy stage(s): Bug Context & Root Cause" || fail "--import-legacy must import completed rows only"
row "Bug Context & Root Cause" "—" "Complete \(legacy\)"
# The first render of a hand-written table (e.g. by a passing gate) keeps its completed rows.
new_ws 2026-01-01-legacy feature
printf '# Change Summary\n\n**Type**: feature\n**Status**: x\n\n## Stage Progress\n\n| Stage | Status | Timestamp | Notes |\n|---|---|---|---|\n| UX Design | ✅ Complete | 2026-01-01 | approved |\n\n## Open Items\n' > "$WS/summary.md"
rec --stage "Specify & Clarify" -- true >/dev/null
row "Specify & Clarify" "—" Complete
row "UX Design" "—" "Complete \(legacy\)"
WS="$TEST_ROOT/project/.scratch/2026-01-01-fix-crash"
row "Bug Reproduction" "—" Pending
row "Approval" "—" Pending   # bug-fixing-legacy profile

# --- hooks: post-edit feedback, stop gate, status bar ---------------------------
P="$TEST_ROOT/project"
mkdir -p "$P/docs/product"
ln -s "$PROJECT_ROOT/harness" "$P/harness"
cat > "$P/docs/product/product.md" <<'MD'
# Product
<!-- HARNESS_TRACKER_START -->
| ID | Feature | Workspace | Status | Updated | Notes |
|---|---|---|---|---|---|
| fix-demo | Fix demo | [.scratch/2026-01-01-fix-demo/](../../.scratch/2026-01-01-fix-demo/) | Planning | 2026-01-01 | Fixture. |
<!-- HARNESS_TRACKER_END -->
MD
git -C "$P" init -q && git -C "$P" -c user.email=t@t -c user.name=t add -A >/dev/null &&
  git -C "$P" -c user.email=t@t -c user.name=t commit -qm init
hook() {
  set +e
  OUT=$(printf '%s' "$2" | CLAUDE_PROJECT_DIR="$P" python3 "$HOOKS" "$1" 2>"$TEST_ROOT/err"); CODE=$?
  set -e
  ERR=$(cat "$TEST_ROOT/err")
}
SUMMARY_EDIT="{\"session_id\":\"sp-$$\",\"tool_name\":\"Edit\",\"cwd\":\"$P\",\"tool_input\":{\"file_path\":\"$P/.scratch/2026-01-01-fix-demo/summary.md\"}}"

hook post-edit "$SUMMARY_EDIT"
[ "$CODE" -eq 0 ] && printf '%s' "$OUT" | grep -q "progress: stages" || fail "post-edit must report progress after a summary edit ($CODE: $ERR)"
SINGLE="$P/.scratch/2026-01-01-fix-demo/summary.md"
sed -i.bak 's/| Code Quality Fix | — | all | Complete |/| Code Quality Fix | — | all | Pending |/' "$SINGLE"
hook post-edit "$SUMMARY_EDIT"
[ "$CODE" -eq 2 ] && printf '%s' "$ERR" | grep -q "changed by hand" || fail "post-edit must reject a hand-edited table ($CODE: $ERR)"

hook stop "{\"session_id\":\"sp-$$\"}"
printf '%s' "$OUT" | grep -q '"decision": "block"' && printf '%s' "$OUT" | grep -q "stage progress for 'fix-demo'" ||
  fail "stop must block while the generated table differs from the receipts: $OUT"
python3 "$RECORD" "$P/.scratch/2026-01-01-fix-demo" --render >/dev/null
hook stop "{\"session_id\":\"sp-$$-2\"}"
! printf '%s' "$OUT" | grep -q "stage progress" || fail "stop must not report stage progress once rendered: $OUT"
rm -f "${TMPDIR:-/tmp}"/claude-harness-stop-sp-$$*.count

hook session-start '{"source":"startup"}'
printf '%s' "$OUT" | grep -q "stages 5/5" || fail "the status bar must show stage progress: $OUT"

echo "PASS: stage progress is generated from receipts for every lane, rejects hand edits and skipped stages, and gates stopping."
