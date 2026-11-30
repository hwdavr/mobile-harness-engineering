#!/usr/bin/env bash
# Contract test for the Codex side of the harness hooks: .codex/hooks.json, .codex/rules/harness.rules,
# harness/scripts/claude_hooks.py --agent codex, and the Codex launchers (lib/codex-launch.sh,
# lib/codex-headless.sh).
# Invariant: Codex sessions get the same AGENTS.md enforcement as Claude Code. apply_patch edits are
# checked per file. Hooks cannot ask, so unapproved instruction or source edits are denied unless
# the user approved the exact instruction files at launch. Secrets files are never read or edited,
# destructive commands are forbidden, and no launcher bypasses approvals, the sandbox, or reviewed
# hooks. Requires the codex CLI (rules are verified with `codex execpolicy`); a missing CLI fails.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
HOOKS="$PROJECT_ROOT/harness/scripts/claude_hooks.py"
TEST_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/codex-hooks-contract.XXXXXX")
trap 'rm -rf "$TEST_ROOT"' EXIT
unset HARNESS_UNATTENDED HARNESS_APPROVED_INSTRUCTION_FILES

fail() { echo "FAIL: $1" >&2; exit 1; }
command -v codex >/dev/null 2>&1 || fail "codex CLI not installed: Codex rules and hooks cannot be verified (not a pass)"

P="$TEST_ROOT/project"
mkdir -p "$P/docs/product" "$P/.scratch"
ln -s "$PROJECT_ROOT/harness" "$P/harness"
cat > "$P/docs/product/product.md" <<'MD'
# Product
<!-- HARNESS_TRACKER_START -->
| ID | Feature | Workspace | Status | Updated | Notes |
|---|---|---|---|---|---|
| demo | Demo | [.scratch/2026-01-01-demo/](../../.scratch/2026-01-01-demo/) | Planning | 2026-01-01 | Fixture. |
<!-- HARNESS_TRACKER_END -->
MD
mkdir -p "$P/.scratch/2026-01-01-demo" && printf '# demo\n' > "$P/.scratch/2026-01-01-demo/intent.md"
git -C "$P" init -q && git -C "$P" -c user.email=t@t -c user.name=t add -A >/dev/null &&
  git -C "$P" -c user.email=t@t -c user.name=t commit -qm init

hook() {  # hook <event> <json> → $OUT $CODE $ERR
  set +e
  OUT=$(printf '%s' "$2" | HARNESS_PROJECT_DIR="$P" python3 "$HOOKS" "$1" --agent codex 2>"$TEST_ROOT/err"); CODE=$?
  set -e
  ERR=$(cat "$TEST_ROOT/err")
}
json() { python3 -c 'import json,sys; print(json.dumps(sys.argv[1]))' "$1"; }
patch_event() {  # patch_event <permission_mode> <patch text>
  printf '{"session_id":"cx-%s","turn_id":"t1","hook_event_name":"PreToolUse","model":"m","tool_name":"apply_patch","permission_mode":"%s","cwd":"%s","tool_input":{"command":%s}}' \
    "$$" "$1" "$P" "$(json "$2")"
}
shell_event() {
  printf '{"session_id":"cx-%s","tool_name":"Bash","permission_mode":"default","cwd":"%s","tool_input":{"command":%s}}' "$$" "$P" "$(json "$1")"
}
decision() { printf '%s' "$OUT" | python3 -c 'import json,sys; d=sys.stdin.read().strip(); print(json.loads(d)["hookSpecificOutput"]["permissionDecision"] if d else "allow")'; }
expect() {  # expect <event> <json> <decision> <label>
  hook "$1" "$2"
  [ "$CODE" -eq 0 ] || fail "$4: hook exited $CODE ($ERR)"
  local got; got=$(decision)
  [ "$got" = "$3" ] || fail "$4: expected '$3', got '$got' ($OUT)"
}
update() { printf '*** Begin Patch\n*** Update File: %s\n@@\n-a\n+b\n*** End Patch\n' "$1"; }

ANDROID_SRC="android/$(python3 "$PROJECT_ROOT/harness/scripts/lib/harness_platform.py" android get MAIN_SOURCE_DIR)/java/x/Foo.kt"

# --- pre-edit: apply_patch paths, deny instead of ask ---------------------------
expect pre-edit "$(patch_event default "$(update .agents/rules/x.md)")" deny "instruction edit is denied (Codex cannot ask)"
printf '%s' "$OUT" | grep -q "HARNESS_APPROVED_INSTRUCTION_FILES" || fail "the deny reason must say how the user approves files"
HARNESS_APPROVED_INSTRUCTION_FILES=".agents/rules/x.md, ios/.agents/skills/y/SKILL.md" \
  expect pre-edit "$(patch_event default "$(update .agents/rules/x.md)")" allow "a launch-approved instruction file is allowed"
HARNESS_APPROVED_INSTRUCTION_FILES=".agents/rules/x.md" \
  expect pre-edit "$(patch_event default "$(update .agents/rules/other.md)")" deny "approval covers only the listed files"
HARNESS_APPROVED_INSTRUCTION_FILES=".agents/rules/x.md" HARNESS_UNATTENDED=1 \
  expect pre-edit "$(patch_event default "$(update .agents/rules/x.md)")" deny "unattended runs never edit instruction files"
MULTI=$(printf '*** Begin Patch\n*** Add File: README2.md\n+hi\n*** Update File: docs/a.md\n@@\n-a\n+b\n*** Delete File: .agents/workflows/w.md\n*** End Patch\n')
expect pre-edit "$(patch_event default "$MULTI")" deny "one instruction file in a multi-file patch denies the patch"
MOVE=$(printf '*** Begin Patch\n*** Update File: notes.md\n*** Move to: ios/.agents/skills/s/SKILL.md\n@@\n-a\n+b\n*** End Patch\n')
expect pre-edit "$(patch_event default "$MOVE")" deny "moving a file into an instruction path is denied"
expect pre-edit "$(patch_event default "$(update "$ANDROID_SRC")")" deny "unapproved production source is denied"
expect pre-edit "$(patch_event default "$(update android/app/src/test/x/FooTest.kt)")" allow "test sources are not gated"
expect pre-edit "$(patch_event default "$(update android/local.properties)")" deny "secrets files are never edited"
expect pre-edit "$(patch_event default "$(update README.md)")" allow "ordinary files are allowed"
mkdir -p "$P/.scratch/2026-01-01-feat"
printf '# Plan\n\n**Status**: Approved — user, 2026-01-01\n' > "$P/.scratch/2026-01-01-feat/implementation-plan.md"
expect pre-edit "$(patch_event default "$(update "$ANDROID_SRC")")" allow "an approved plan authorizes source edits"
rm -rf "$P/.scratch/2026-01-01-feat"

# --- pre-shell: secrets ----------------------------------------------------------
expect pre-shell "$(shell_event 'cat android/local.properties')" deny "reading local.properties is denied"
expect pre-shell "$(shell_event "sed -n 1p 'ios/Config/Secrets.xcconfig'")" deny "reading Secrets.xcconfig is denied"
expect pre-shell "$(shell_event 'source .env && ./gradlew build')" deny "reading .env is denied"
expect pre-shell "$(shell_event 'grep -rn properties android/app/build.gradle.kts')" allow "ordinary commands are allowed"
expect pre-shell "$(shell_event 'echo $ENVIRONMENT')" allow "words that only resemble .env are allowed"

# --- post-edit: per-file feedback --------------------------------------------------
printf 'if then fi\n' > "$P/bad.sh"; printf 'echo ok\n' > "$P/good.sh"
hook post-edit "$(patch_event default "$(printf '*** Begin Patch\n*** Update File: good.sh\n*** Update File: bad.sh\n*** End Patch\n')")"
[ "$CODE" -eq 2 ] && printf '%s' "$ERR" | grep -q "Syntax error after editing bad.sh" || fail "a broken file in a patch must be reported ($CODE: $ERR)"

# --- stop and session-start --------------------------------------------------------
hook stop "{\"session_id\":\"cx-$$\",\"turn_id\":\"t1\",\"stop_hook_active\":false,\"last_assistant_message\":\"done\"}"
[ "$CODE" -eq 0 ] || fail "stop must exit 0 on Codex ($ERR)"
hook session-start '{"source":"startup","session_id":"cx"}'
printf '%s' "$OUT" | grep -q "<harness_status>" || fail "session-start must print the status bar for Codex"

# --- .codex/hooks.json wiring: every event, and the root resolves from subdirectories -----
python3 - "$PROJECT_ROOT/.codex/hooks.json" <<'PY' || fail ".codex/hooks.json must wire every event with --agent codex"
import json, sys
h = json.load(open(sys.argv[1]))["hooks"]
want = {"SessionStart": ["session-start"], "PreToolUse": ["pre-edit", "pre-shell"], "PostToolUse": ["post-edit"],
        "Stop": ["stop"], "SubagentStop": ["stop"]}
for event, args in want.items():
    cmds = [x["command"] for m in h[event] for x in m["hooks"]]
    for arg in args:
        assert any("claude_hooks.py" in c and c.endswith(f" {arg} --agent codex") for c in cmds), (event, arg)
assert [m["matcher"] for m in h["PreToolUse"]] == ["^apply_patch$", "^Bash$"]
PY
PRE_CMD=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["hooks"]["PreToolUse"][0]["hooks"][0]["command"])' "$PROJECT_ROOT/.codex/hooks.json")
for sub in harness/scripts android; do
  [ -d "$PROJECT_ROOT/$sub" ] || fail "missing $sub for the root-resolution check"
  out=$(cd "$PROJECT_ROOT/$sub" && printf '{"tool_name":"apply_patch","cwd":"%s","tool_input":{"command":%s}}' \
    "$PROJECT_ROOT" "$(json "$(update .agents/rules/x.md)")" | sh -c "$PRE_CMD")
  printf '%s' "$out" | grep -q '"permissionDecision": "deny"' || fail "the hook command must resolve the harness root from $sub: $out"
done

# --- .codex/rules: destructive commands forbidden ------------------------------------
RULES="$PROJECT_ROOT/.codex/rules/harness.rules"
policy() { codex execpolicy check --rules "$RULES" -- "$@" 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin).get("decision","none"))'; }
# shellcheck disable=SC2086  # $c is split into the command's words on purpose
for c in "git push origin main" "git reset --hard HEAD" "git clean -fd" "rm -rf build" "rm -fr build"; do
  [ "$(policy $c)" = forbidden ] || fail "rules must forbid: $c"
done
for c in "git status" "git commit -m x" "rm file.txt"; do
  [ "$(policy $c)" != forbidden ] || fail "rules must not forbid: $c"
done

# --- launchers: never --yolo; headless only with reviewed hooks ---------------------------
! grep -rqE -- '--yolo|--dangerously-bypass-approvals-and-sandbox' "$PROJECT_ROOT/harness/scripts/codex-harness-generator.sh" \
  "$PROJECT_ROOT/harness/scripts/auto-harness-generator.sh" "$PROJECT_ROOT/harness/scripts/lib/codex-launch.sh" \
  "$PROJECT_ROOT/harness/scripts/lib/codex-headless.sh" || fail "no Codex launcher may bypass approvals or the sandbox"
set +e
HARNESS_CODEX_SANDBOX=danger-full-access bash "$PROJECT_ROOT/harness/scripts/codex-harness-generator.sh" --check >/dev/null 2>"$TEST_ROOT/err"; code=$?
set -e
[ "$code" -eq 1 ] && grep -q "not allowed" "$TEST_ROOT/err" || fail "the Codex launcher must refuse danger-full-access (got $code)"

L="$TEST_ROOT/launch"
mkdir -p "$L/harness/scripts/lib" "$L/.codex" "$L/bin"
cp "$PROJECT_ROOT/harness/scripts/lib/codex-headless.sh" "$PROJECT_ROOT/harness/scripts/lib/with-timeout.sh" "$L/harness/scripts/lib/"
printf '{"hooks":{}}\n' > "$L/.codex/hooks.json"
cat > "$L/bin/codex" <<'FAKE'
#!/usr/bin/env bash
printf '%s\n' "HARNESS_UNATTENDED=${HARNESS_UNATTENDED:-} $*" > "$CODEX_ARGS"
FAKE
chmod +x "$L/bin/codex"
git -C "$L" init -q && git -C "$L" -c user.email=t@t -c user.name=t add -A >/dev/null &&
  git -C "$L" -c user.email=t@t -c user.name=t commit -qm init
CODEX_ARGS="$L/args" PATH="$L/bin:$PATH" bash "$L/harness/scripts/lib/codex-headless.sh" "do the task" ||
  fail "headless Codex must run when hook sources match HEAD"
grep -qx 'HARNESS_UNATTENDED=1 exec --sandbox workspace-write -c approval_policy=never --dangerously-bypass-hook-trust do the task' "$L/args" ||
  fail "headless Codex must run sandboxed, unattended, without approvals: $(cat "$L/args")"
rm -f "$L/args"; printf '{"hooks":{"Stop":[]}}\n' > "$L/.codex/hooks.json"
set +e
CODEX_ARGS="$L/args" PATH="$L/bin:$PATH" bash "$L/harness/scripts/lib/codex-headless.sh" "do the task" 2>"$TEST_ROOT/err"; code=$?
set -e
[ "$code" -eq 1 ] && [ ! -f "$L/args" ] && grep -q "differ from HEAD" "$TEST_ROOT/err" ||
  fail "headless Codex must refuse unreviewed hook sources (got $code)"

echo "PASS: Codex hooks enforce instruction approval, source authorization, secrets, edit feedback, and completion gates; rules forbid destructive commands; launchers never bypass approvals, the sandbox, or reviewed hooks."
