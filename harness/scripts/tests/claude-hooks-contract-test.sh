#!/usr/bin/env bash
# Contract test for the Claude Code hooks (harness/scripts/claude_hooks.py), their wiring in
# .claude/settings.json, and the Claude launcher's permission/budget settings.
# Invariant: AGENTS.md approval and completion rules are enforced by the harness, not by memory —
# instruction-file and unapproved source edits cannot pass silently, unattended runs cannot be
# approved by nobody, and a dirty session cannot stop with failing gates (bounded retries).
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
HOOKS="$PROJECT_ROOT/harness/scripts/claude_hooks.py"
TEST_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/claude-hooks-contract.XXXXXX")
trap 'rm -rf "$TEST_ROOT"' EXIT
SESSION="contract-$$-$RANDOM"
unset HARNESS_UNATTENDED

fail() { echo "FAIL: $1" >&2; exit 1; }

# make_project <dir> [tracker:valid|invalid]
make_project() {
  local dir="$1" tracker="${2:-valid}"
  mkdir -p "$dir/docs/product" "$dir/.scratch"
  ln -s "$PROJECT_ROOT/harness" "$dir/harness"
  if [ "$tracker" = valid ]; then
    cat > "$dir/docs/product/product.md" <<'MD'
# Product
<!-- HARNESS_TRACKER_START -->
| ID | Feature | Workspace | Status | Updated | Notes |
|---|---|---|---|---|---|
| demo | Demo | [.scratch/2026-01-01-demo/](../../.scratch/2026-01-01-demo/) | Planning | 2026-01-01 | Fixture. |
<!-- HARNESS_TRACKER_END -->
MD
    mkdir -p "$dir/.scratch/2026-01-01-demo"
    printf '# demo\n' > "$dir/.scratch/2026-01-01-demo/intent.md"
  else
    printf '# Product\nno tracker here\n' > "$dir/docs/product/product.md"
  fi
  git -C "$dir" init -q
  git -C "$dir" -c user.email=t@t -c user.name=t add -A >/dev/null
  git -C "$dir" -c user.email=t@t -c user.name=t commit -qm init
}

# hook <project> <event> <json> → stdout in $OUT, exit code in $CODE, stderr in $ERR
hook() {
  local project="$1" event="$2" json="$3"
  set +e
  OUT=$(printf '%s' "$json" | CLAUDE_PROJECT_DIR="$project" python3 "$HOOKS" "$event" 2>"$TEST_ROOT/err")
  CODE=$?
  set -e
  ERR=$(cat "$TEST_ROOT/err")
}

edit_event() {  # edit_event <project> <relative-path> <permission_mode>
  printf '{"session_id":"%s","tool_name":"Edit","permission_mode":"%s","cwd":"%s","tool_input":{"file_path":"%s/%s"}}' \
    "$SESSION" "$3" "$1" "$1" "$2"
}

decision() { printf '%s' "$OUT" | python3 -c 'import json,sys; d=sys.stdin.read().strip(); print(json.loads(d)["hookSpecificOutput"]["permissionDecision"] if d else "allow")'; }

expect_decision() {  # expect_decision <project> <path> <mode> <expected> <label>
  hook "$1" pre-edit "$(edit_event "$1" "$2" "$3")"
  [ "$CODE" -eq 0 ] || fail "$5: pre-edit exited $CODE ($ERR)"
  local got; got=$(decision)
  [ "$got" = "$4" ] || fail "$5: expected '$4', got '$got' ($OUT)"
}

P="$TEST_ROOT/project"; make_project "$P"

# --- pre-edit: instruction files ---------------------------------------------
# Attended sessions rely on the chat approval AGENTS.md requires; only unattended runs are blocked.
expect_decision "$P" .agents/rules/navigation-rules.md default allow "attended common rule edit is allowed"
expect_decision "$P" .agents/workflows/quick-change.md acceptEdits allow "attended workflow edit is allowed"
expect_decision "$P" ios/.agents/skills/x/SKILL.md default allow "attended app skill edit is allowed"
expect_decision "$P" .agents/skills/x/SKILL.md bypassPermissions deny "bypass mode cannot edit instructions"
expect_decision "$P" .agents/skills/x/SKILL.md dontAsk deny "dontAsk mode cannot edit instructions"
HARNESS_UNATTENDED=1 expect_decision "$P" .agents/rules/x.md acceptEdits deny "launcher-unattended run cannot edit instructions"
expect_decision "$P" .agents/gates/ci-checks.md default allow "gates are not instruction files under the approval rule"

# --- pre-edit: production source needs an approved plan or quick-change intent ----
ANDROID_SRC="android/$(python3 "$PROJECT_ROOT/harness/scripts/lib/harness_platform.py" android get MAIN_SOURCE_DIR)/java/x/Foo.kt"
IOS_SRC="ios/$(python3 "$PROJECT_ROOT/harness/scripts/lib/harness_platform.py" ios get MAIN_SOURCE_DIR)/Foo.swift"
expect_decision "$P" "$ANDROID_SRC" default ask "unapproved Android source edit asks"
expect_decision "$P" "$IOS_SRC" default ask "unapproved iOS source edit asks"
expect_decision "$P" "$ANDROID_SRC" bypassPermissions deny "unattended unapproved source edit is denied"
expect_decision "$P" android/app/src/test/x/FooTest.kt default allow "test sources are not gated (RED reproduction)"
expect_decision "$P" README.md default allow "ordinary repo file is allowed"
hook "$P" pre-edit '{"tool_name":"Edit","permission_mode":"default","tool_input":{"file_path":"/etc/hosts"}}'
[ "$CODE" -eq 0 ] && [ -z "$OUT" ] || fail "paths outside the project must not be gated"

mkdir -p "$P/.scratch/2026-01-01-quick"
printf '# q\n\n**Status**: Archived — 2026-01-01\n\n## Entry Check\n' > "$P/.scratch/2026-01-01-quick/intent.md"
expect_decision "$P" "$ANDROID_SRC" default ask "archived quick change does not authorize edits"
printf '# q\n\n**Status**: Approved — user, 2026-01-01\n\n## Entry Check\n' > "$P/.scratch/2026-01-01-quick/intent.md"
expect_decision "$P" "$ANDROID_SRC" default allow "approved quick-change intent authorizes edits"
rm -rf "$P/.scratch/2026-01-01-quick"
mkdir -p "$P/.scratch/2026-01-01-feat"
printf '# Plan\n\n**Status**: Draft\n' > "$P/.scratch/2026-01-01-feat/implementation-plan.md"
expect_decision "$P" "$ANDROID_SRC" default ask "draft plan does not authorize edits"
printf '# Plan\n\n**Status**: Approved — user, 2026-01-01\n' > "$P/.scratch/2026-01-01-feat/implementation-plan.md"
expect_decision "$P" "$ANDROID_SRC" bypassPermissions allow "approved plan authorizes edits"

# --- pre-edit: subagent roles (agent_type in the payload), with an approved plan present ------
role_decision() {  # role_decision <agent_type> <relative-path> <expected> <label>
  hook "$P" pre-edit "$(printf '{"session_id":"%s","tool_name":"Edit","permission_mode":"acceptEdits","agent_type":"%s","cwd":"%s","tool_input":{"file_path":"%s/%s"}}' \
    "$SESSION" "$1" "$P" "$P" "$2")"
  local got; got=$(decision)
  [ "$got" = "$3" ] || fail "$4: expected '$3', got '$got' ($OUT)"
}
role_decision evaluator "$ANDROID_SRC" deny "the evaluator cannot change source"
role_decision evaluator android/app/src/test/x/FooTest.kt deny "the evaluator cannot change tests"
role_decision evaluator .scratch/2026-01-01-feat/code_review_feat.md allow "the evaluator writes review artifacts"
role_decision evaluator docs/product/product.md allow "the evaluator updates the tracker"
role_decision planner "$ANDROID_SRC" deny "the planner cannot implement"
# The fixture's harness/ is a symlink to this repo, so check harness/ against the real project root.
hook "$PROJECT_ROOT" pre-edit "{\"tool_name\":\"Edit\",\"agent_type\":\"planner\",\"cwd\":\"$PROJECT_ROOT\",\"tool_input\":{\"file_path\":\"$PROJECT_ROOT/harness/scripts/x.sh\"}}"
[ "$(decision)" = deny ] || fail "the planner cannot change harness code ($OUT)"
role_decision planner ios/NotesTakingAppiOS/Foo.swift deny "the planner cannot change iOS code"
role_decision planner .scratch/2026-01-01-feat/implementation-plan.md allow "the planner writes plans"
role_decision designer "$ANDROID_SRC" deny "the designer cannot implement"
role_decision designer docs/product/requirements/notes.md deny "the designer cannot change requirements"
role_decision designer .scratch/2026-01-01-feat/UI_contract.md allow "the designer writes the UI contract"
role_decision designer UX/NotesApp.candidate.fig allow "the designer writes candidate design files"
hook "$PROJECT_ROOT" pre-edit "{\"tool_name\":\"Edit\",\"agent_type\":\"designer\",\"cwd\":\"$PROJECT_ROOT\",\"tool_input\":{\"file_path\":\"$PROJECT_ROOT/harness/scripts/x.sh\"}}"
[ "$(decision)" = deny ] || fail "the designer cannot change harness code ($OUT)"
role_decision tester "$ANDROID_SRC" deny "the tester cannot change production source"
role_decision tester android/app/src/test/x/FooTest.kt allow "the tester writes tests"
role_decision implementer "$ANDROID_SRC" allow "the implementer follows the approval gate only"
rm -rf "$P/.scratch/2026-01-01-feat"

# --- pre-agent: a subagent's brief carries the rules of its change ------------
R="$TEST_ROOT/rules"; make_project "$R"
for d in .agents android ios; do ln -s "$PROJECT_ROOT/$d" "$R/$d"; done
RULE_WS=.scratch/2026-01-01-rules; mkdir -p "$R/$RULE_WS"
agent_event() {  # agent_event <subagent_type> <prompt>
  python3 -c 'import json,sys; print(json.dumps({"tool_name":"Agent","tool_input":{"subagent_type":sys.argv[1],"description":"d","prompt":sys.argv[2],"run_in_background":True}}))' "$1" "$2"
}
expect_rules() {  # expect_rules <label> <prompt> <rule id>... : exactly these rules, complete, other input kept
  local label="$1" prompt="$2"; shift 2
  printf '%s' "$OUT" > "$TEST_ROOT/agent.json"
  python3 - "$PROJECT_ROOT" "$TEST_ROOT/agent.json" "$prompt" "$@" <<'PY' || fail "$label"
import json, re, subprocess, sys
from pathlib import Path
root, out, prompt, ids = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4:]
new = json.load(open(out))["hookSpecificOutput"]["updatedInput"]
assert new["description"] == "d" and new["run_in_background"] is True, "other input must be kept"
assert new["prompt"].startswith(prompt), "the brief must be kept"
want = subprocess.run([sys.executable, "harness/scripts/resolve-rules.py", "--platform", "android", *ids],
                      cwd=root, capture_output=True, text=True, check=True).stdout.split()
got = re.findall(r"^===== (\S+\.md) =====$", new["prompt"], re.M)
assert got == want, f"{got} != {want}"
for p in want:
    assert (root / p).read_text().strip() in new["prompt"], f"{p} is incomplete"
PY
}
BRIEF="Build slice US-1, platform android. FEATURE_DIR=$RULE_WS"
printf '# Plan\n\n## Rule Applicability\n\n| Rule ID | Rule document | Decision for this change | Why |\n|---|---|---|---|\n| ARCH | x | Required | Required |\n| SUI | x | Exception — approved by user, 2026-01-01 | x |\n| SEC | x | Not applicable — no trigger | Required |\n\n## Next\n\n| NAV | x | Required | x |\n' > "$R/$RULE_WS/implementation-plan.md"
for role in implementer tester evaluator; do
  hook "$R" pre-agent "$(agent_event "$role" "$BRIEF")"
  expect_rules "the $role brief must carry exactly the plan's active rules" "$BRIEF" ARCH SUI TEST-PRACTICES
done
hook "$R" pre-agent "$(agent_event planner "$BRIEF")"
[ "$CODE" -eq 0 ] && [ -z "$OUT" ] || fail "a planner decides the rules; its brief is unchanged"
hook "$R" pre-agent "$(agent_event tester "$BRIEF ===== Project rules for this change =====")"
[ -z "$OUT" ] || fail "rules must not be added twice"
rm "$R/$RULE_WS/implementation-plan.md"
printf '# Intent\n\n## Rule Applicability\n\n| Rule ID | Decision | Why |\n|---|---|---|\n| ARCH | Required | x |\n| L10N | Required | x |\n| API | Not applicable — none | x |\n' > "$R/$RULE_WS/intent.md"
hook "$R" pre-agent "$(agent_event evaluator "$BRIEF")"
expect_rules "a standard change uses the table in intent.md" "$BRIEF" ARCH L10N TEST-PRACTICES
hook "$R" pre-agent "$(agent_event tester "Test the android app")"
expect_rules "without a workspace the always-required rules are added" "Test the android app" ARCH IMPL TEST TEST-PRACTICES

# --- post-edit: syntax feedback goes back to the model (exit 2 + stderr) -----
printf 'if then fi\n' > "$P/bad.sh"
hook "$P" post-edit "$(edit_event "$P" bad.sh default)"
[ "$CODE" -eq 2 ] && printf '%s' "$ERR" | grep -q "Syntax error after editing bad.sh" || fail "broken shell script must be reported (code $CODE: $ERR)"
printf '{"a": }\n' > "$P/bad.json"
hook "$P" post-edit "$(edit_event "$P" bad.json default)"
[ "$CODE" -eq 2 ] && printf '%s' "$ERR" | grep -q "bad.json:1" || fail "broken JSON must be reported with its location"
printf 'def f(:\n' > "$P/bad.py"
hook "$P" post-edit "$(edit_event "$P" bad.py default)"
[ "$CODE" -eq 2 ] || fail "broken Python must be reported"
printf 'echo ok\n' > "$P/good.sh"
hook "$P" post-edit "$(edit_event "$P" good.sh default)"
[ "$CODE" -eq 0 ] || fail "valid shell script must pass ($ERR)"

# --- stop: gates only on a dirty tree; never re-enter; bounded retries -------
C="$TEST_ROOT/clean-invalid"; make_project "$C" invalid
hook "$C" stop "{\"session_id\":\"$SESSION-clean\"}"
[ "$CODE" -eq 0 ] && [ -z "$OUT" ] || fail "read-only session must stop freely even with a broken tracker"
echo dirty > "$C/new-file.txt"
hook "$C" stop "{\"session_id\":\"$SESSION-dirty\",\"stop_hook_active\":true}"
[ -z "$OUT" ] || fail "stop hook must not re-enter while stop_hook_active"
for attempt in 1 2; do
  hook "$C" stop "{\"session_id\":\"$SESSION-dirty\"}"
  printf '%s' "$OUT" | grep -q '"decision": "block"' || fail "dirty session with failing lifecycle must be blocked (attempt $attempt): $OUT"
  printf '%s' "$OUT" | grep -q "check-feature-lifecycle.sh" || fail "block reason must name the failing gate"
done
hook "$C" stop "{\"session_id\":\"$SESSION-dirty\"}"
printf '%s' "$OUT" | grep -q '"systemMessage"' && ! printf '%s' "$OUT" | grep -q '"decision"' ||
  fail "circuit breaker must release the stop after MAX_STOP_BLOCKS attempts: $OUT"
rm -f "${TMPDIR:-/tmp}"/claude-harness-stop-"$SESSION"-*.count
echo dirty > "$P/new-file.txt"
hook "$P" stop "{\"session_id\":\"$SESSION-ok\"}"
[ -z "$OUT" ] || fail "dirty session with passing gates must stop freely: $OUT"

# A standard-mode row has no plan hash or stage receipts: the stop gate runs check-quick-change.sh on
# its intent.md for each listed platform, and --complete once the row is Complete.
S="$TEST_ROOT/standard"; make_project "$S"
mkdir -p "$S/android" "$S/ios"  # the gate loads each app's platform adapter
ln -s "$PROJECT_ROOT/android/harness" "$S/android/harness"; ln -s "$PROJECT_ROOT/ios/harness" "$S/ios/harness"
SW="$S/.scratch/2026-01-02-std"; mkdir -p "$SW"
python3 - "$S/docs/product/product.md" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1])
row = "| std | Std | [.scratch/2026-01-02-std/](../../.scratch/2026-01-02-std/) | In Progress | 2026-01-02 | Android + iOS. |\n"
p.write_text(p.read_text().replace("<!-- HARNESS_TRACKER_END -->", row + "<!-- HARNESS_TRACKER_END -->"))
PY
{ printf '# std\n\n**Mode**: standard\n**Status**: Approved — user, 2026-01-02\n**Platforms**: android, ios\n\n'
  for h in Intent "Mode Reason" Scope Decisions; do printf '## %s\n\nFilled.\n\n' "$h"; done
  printf '## Impact\n\n- **Code**: android: app/src/main/java/a/NotesViewModel.kt — list\n- **Related requirements (must not regress)**: notes.md#AC-001\n\n'
  printf '## Acceptance Criteria\n\n- notes.md#AC-001 keeps passing\n\n## Rule Applicability\n\n| Rule ID | Decision | Reason |\n|---|---|---|\n'
  for r in ARCH IMPL TEST; do printf '| %s | Required | x |\n' "$r"; done
  for r in SUI L10N NAV API OBS ANL SEC; do printf '| %s | Not applicable — none | |\n' "$r"; done
  printf '\n## Verification\n\n| AC | Android | iOS | Level |\n|---|---|---|---|\n| AC-001 | `T.a` | `T.b` | unit |\n\n## Open Questions\n\nNone.\n\n## Result\n\n<later>\n'
} > "$SW/intent.md"
echo dirty > "$S/new-file.txt"
hook "$S" stop "{\"session_id\":\"$SESSION-std-ok\"}"
[ -z "$OUT" ] || fail "a valid active standard record must let the session stop: $OUT"
sed -i.bak '/^## Decisions/,/^Filled\./d' "$SW/intent.md"; rm -f "$SW/intent.md.bak"
hook "$S" stop "{\"session_id\":\"$SESSION-std-bad\"}"
printf '%s' "$OUT" | grep -q '"decision": "block"' && printf '%s' "$OUT" | grep -q "standard record for 'std' (android)" &&
  printf '%s' "$OUT" | grep -q "missing '## Decisions'" || fail "a broken standard record must block the stop: $OUT"
printf '## Decisions\n\nNone.\n' >> "$SW/intent.md"
sed -i.bak 's/| In Progress | 2026-01-02 |/| Complete | 2026-01-02 |/' "$S/docs/product/product.md"; rm -f "$S/docs/product/product.md.bak"
hook "$S" stop "{\"session_id\":\"$SESSION-std-done\"}"
printf '%s' "$OUT" | grep -q -- "--complete) fails check-quick-change.sh" ||
  fail "a Complete standard row must be checked with --complete: $OUT"
rm -f "${TMPDIR:-/tmp}"/claude-harness-stop-"$SESSION"-*.count

# --- session-start: status bar computed by code ------------------------------
hook "$PROJECT_ROOT" session-start '{"source":"startup"}'
printf '%s' "$OUT" | grep -q "<harness_status>" && printf '%s' "$OUT" | grep -q "Lifecycle tracker:" ||
  fail "session-start must print the harness status bar"
printf '%s' "$OUT" | grep -q "^App checkouts: android .* · ios " ||
  fail "session-start must report the app submodule checkouts (worktree-setup-contract-test.sh covers empty ones)"
hook "$C" session-start '{"source":"compact"}'
printf '%s' "$OUT" | grep -q "Lifecycle tracker: INVALID" || fail "status bar must surface an invalid tracker"

# --- launcher: time limit and no permission bypass ---------------------------
set +e
( bash "$PROJECT_ROOT/harness/scripts/lib/with-timeout.sh" 1 sleep 5 ) 2>/dev/null; code=$?
set -e
[ "$code" -eq 142 ] || fail "with-timeout.sh must stop an overrunning command (got $code)"
bash "$PROJECT_ROOT/harness/scripts/lib/with-timeout.sh" 5 true || fail "with-timeout.sh must pass through success"
! grep -q -- "--dangerously-skip-permissions" "$PROJECT_ROOT/harness/scripts/claude-harness-generator.sh" ||
  fail "the Claude launcher must not bypass permissions"
grep -q -- "--max-budget-usd" "$PROJECT_ROOT/harness/scripts/claude-harness-generator.sh" ||
  fail "the headless Claude launch must cap spend"
set +e
HARNESS_CLAUDE_PERMISSION_MODE=bypassPermissions bash "$PROJECT_ROOT/harness/scripts/claude-harness-generator.sh" --check >/dev/null 2>"$TEST_ROOT/err"; code=$?
set -e
[ "$code" -eq 1 ] && grep -q "not allowed" "$TEST_ROOT/err" || fail "launcher must refuse bypassPermissions (got $code)"

# --- settings.json wiring ----------------------------------------------------
python3 - "$PROJECT_ROOT/.claude/settings.json" <<'PY' || fail ".claude/settings.json must wire every hook event and never pre-approve git push"
import json, sys
s = json.load(open(sys.argv[1]))
want = {"SessionStart": "session-start", "PreToolUse": "pre-edit", "PostToolUse": "post-edit",
        "Stop": "stop", "SubagentStop": "stop"}
for event, arg in want.items():
    cmds = [h["command"] for m in s["hooks"][event] for h in m["hooks"]]
    assert any("claude_hooks.py" in c and c.endswith(arg) for c in cmds), event
assert any(m.get("matcher") == "Agent" and m["hooks"][0]["command"].endswith("pre-agent")
           for m in s["hooks"]["PreToolUse"]), "pre-agent"
# git push is never pre-approved: an interactive session asks the user, and the headless launcher
# (--permission-prompts none) refuses anything that would ask. A deny rule is the user's choice.
def pre_approves_push(rule):
    if rule in ("Bash", "Bash(*)"):
        return True
    if not (rule.startswith("Bash(") and rule.endswith(")")):
        return False
    pattern = rule[5:-1].replace(":*", "*")
    return pattern.startswith("git push") or (pattern.endswith("*") and "git push".startswith(pattern[:-1].rstrip()))
allowed = [r for r in s["permissions"].get("allow", []) if pre_approves_push(r)]
assert not allowed, f"git push must never be pre-approved: {allowed}"
PY

echo "PASS: Claude hooks enforce instruction approval, source-edit authorization, edit feedback, bounded completion gates, and launcher limits."
