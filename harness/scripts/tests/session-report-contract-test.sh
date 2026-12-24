#!/usr/bin/env bash
# Contract test for harness/scripts/session-report.py and lib/session_log.py.
# Invariant: a Claude Code or Codex session log is summarised into skills invoked, instruction files
# read, gates executed (with pass/fail), files edited, repeated calls, and tokens; a gate counts only
# when executed (not when printed), internal duplicate records are not double-counted, and an
# unrecognisable log fails loudly instead of producing an empty report. With no log or --agent, it
# reports the agent running it (CLAUDECODE / CODEX_THREAD_ID), never a Codex subagent rollout, and
# fails with a usage error when both agents' markers are set.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
REPORT="$PROJECT_ROOT/harness/scripts/session-report.py"
T=$(mktemp -d "${TMPDIR:-/tmp}/session-report-contract.XXXXXX")
trap 'rm -rf "$T"' EXIT
fail() { echo "FAIL: $1" >&2; exit 1; }
field() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(json.dumps(eval(sys.argv[2], {}, {"d": d})))' "$1" "$2"; }

# --- Claude Code log ------------------------------------------------------------
python3 - "$T/claude.jsonl" <<'PY'
import json, sys
def a(blocks, usage=None, mid=None):
    m = {"role": "assistant", "content": blocks}
    if mid: m["id"] = mid
    if usage: m["usage"] = usage
    return {"type": "assistant", "sessionId": "s", "message": m}
def u(blocks): return {"type": "user", "sessionId": "s", "message": {"role": "user", "content": blocks}}
def use(i, name, inp): return {"type": "tool_use", "id": i, "name": name, "input": inp}
def res(i, text, err=False): return {"type": "tool_result", "tool_use_id": i, "content": text, "is_error": err}
recs = [
    a([use("t1", "Skill", {"skill": "bug-fixing"})], {"input_tokens": 100, "output_tokens": 10}),
    u([res("t1", "loaded")]),
    a([use("t2", "Read", {"file_path": "/repo/.agents/workflows/quick-change.md"})]),
    u([res("t2", "...")]),
    a([use("t3", "Bash", {"command": "cat .agents/skills/ux-design/SKILL.md; grep -n x harness/scripts/check-quick-change.sh"})]),
    u([res("t3", "...")]),
    a([use("t4", "Bash", {"command": "bash harness/scripts/check-feature-lifecycle.sh"})]),
    u([res("t4", "Exit code 1\nFAIL: tracker", True)]),
    a([use("t5", "Bash", {"command": "cd android && ./gradlew testDebugUnitTest"})]),
    u([res("t5", "BUILD SUCCESSFUL")]),
    a([use("t6", "Edit", {"file_path": "/repo/android/app/src/main/x/Foo.kt", "old_string": "a", "new_string": "b"})]),
    u([res("t6", "ok")]),
    a([use("t7", "Bash", {"command": "bash -n harness/scripts/check-x.sh"})]),
    u([res("t7", "")]),
] + [a([use(f"r{i}", "Bash", {"command": "git status"})]) for i in range(3)]
# Claude Code writes one record per content block of an API response, each repeating its usage: count it once.
recs.append(a([{"type": "text", "text": "part one"}], {"input_tokens": 200, "output_tokens": 20}, mid="msg_2"))
recs.append(a([{"type": "text", "text": "part one"}], {"input_tokens": 200, "output_tokens": 20}, mid="msg_2"))
# An internal copy of an earlier turn must not be counted again.
recs.append({"type": "api-request-blob", "sessionId": "s", "message": {"content": [use("t4", "Bash", {"command": "cd /repo && bash harness/scripts/check-feature-lifecycle.sh"})]}})
open(sys.argv[1], "w").write("\n".join(json.dumps(r) for r in recs) + "\n")
PY
python3 "$REPORT" "$T/claude.jsonl" --json > "$T/c.json" || fail "a Claude log must be summarised"
[ "$(field "$T/c.json" 'd["agent"]')" = '"claude"' ] || fail "the Claude format must be detected"
[ "$(field "$T/c.json" 'd["skills"]')" = '["bug-fixing"]' ] || fail "Skill tool calls are skills invoked"
[ "$(field "$T/c.json" 'd["skill_files_read"]')" = '["ux-design"]' ] || fail "SKILL.md read by a command is a skill file read"
[ "$(field "$T/c.json" '".agents/workflows/quick-change.md" in d["instructions_read"]')" = true ] || fail "workflow reads must be listed"
[ "$(field "$T/c.json" '[(g["command"], g["ok"]) for g in d["gates"]]')" = \
  '[["bash harness/scripts/check-feature-lifecycle.sh", false], ["cd android && ./gradlew testDebugUnitTest", true]]' ] ||
  fail "gates are executed commands only (not cat/grep, not bash -n, no internal duplicates), with results: $(field "$T/c.json" 'd["gates"]')"
[ "$(field "$T/c.json" 'd["edited_files"]')" = '["/repo/android/app/src/main/x/Foo.kt"]' ] || fail "edits must be listed"
[ "$(field "$T/c.json" 'd["repeated_calls"][0]["count"]')" = 3 ] || fail "three identical calls are reported as repeated"
[ "$(field "$T/c.json" 'd["tokens"]["input_tokens"]')" = 300 ] || fail "token usage must be summed, with each API response counted once"
[ "$(field "$T/c.json" 'd["tokens"]["output_tokens"]')" = 30 ] || fail "a repeated record of one API response must not inflate output tokens"

# --- Codex log --------------------------------------------------------------------
python3 - "$T/codex.jsonl" <<'PY'
import json, sys
def item(p): return {"type": "response_item", "payload": p}
patch = "*** Begin Patch\\n*** Update File: ios/NotesTakingAppiOS/Foo.swift\\n@@\\n-a\\n+b\\n*** End Patch\\n"
recs = [
    {"type": "session_meta", "payload": {"cwd": "/repo", "session_id": "c"}},
    item({"type": "custom_tool_call", "call_id": "c1", "name": "exec",
          "input": 'const r = await tools.exec_command({cmd:"cat AGENTS.md .agents/skills/bug-fixing/SKILL.md"}); text(r.output);'}),
    item({"type": "custom_tool_call_output", "call_id": "c1", "output": 'Script completed {"exit_code":0}'}),
    item({"type": "custom_tool_call", "call_id": "c2", "name": "exec",
          "input": 'const r = await tools.exec_command({cmd:"bash harness/scripts/check-stage-artifacts.sh --platform ios x y z"});'}),
    item({"type": "custom_tool_call_output", "call_id": "c2", "output": 'Script completed {"exit_code":1}'}),
    item({"type": "custom_tool_call", "call_id": "c3", "name": "exec", "input": 'const patch = "' + patch + '"; await tools.apply_patch(patch);'}),
    item({"type": "custom_tool_call_output", "call_id": "c3", "output": "Script completed"}),
    {"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": 500, "output_tokens": 50}}}},
]
open(sys.argv[1], "w").write("\n".join(json.dumps(r) for r in recs) + "\n")
PY
python3 "$REPORT" "$T/codex.jsonl" --json > "$T/x.json" || fail "a Codex log must be summarised"
[ "$(field "$T/x.json" 'd["agent"]')" = '"codex"' ] || fail "the Codex format must be detected"
[ "$(field "$T/x.json" 'd["skill_files_read"]')" = '["bug-fixing"]' ] || fail "Codex loads skills by reading SKILL.md"
[ "$(field "$T/x.json" '"AGENTS.md" in d["instructions_read"]')" = true ] || fail "AGENTS.md read must be listed"
[ "$(field "$T/x.json" '[g["ok"] for g in d["gates"]]')" = '[false]' ] || fail "a Codex gate exit code must be read"
[ "$(field "$T/x.json" 'd["edited_files"]')" = '["ios/NotesTakingAppiOS/Foo.swift"]' ] || fail "apply_patch files must be listed"
[ "$(field "$T/x.json" 'd["tokens"]["input_tokens"]')" = 500 ] || fail "Codex token totals must be read"

# --- with no log or --agent, report the agent that runs the command ----------------------
# Fake HOME (Claude logs) and CODEX_HOME (Codex logs) for a project, then vary the agent markers.
mkdir -p "$T/proj" "$T/home"
PROJ="$(cd "$T/proj" && pwd -P)"
python3 - "$T" "$PROJ" <<'PY'
import json, os, re, sys, time
t, proj = sys.argv[1], sys.argv[2]
cdir = f"{t}/home/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", proj)
os.makedirs(cdir)
open(f"{cdir}/main.jsonl", "w").write(json.dumps({"type": "assistant", "sessionId": "s", "message": {"role": "assistant", "content": [
    {"type": "tool_use", "id": "a", "name": "Bash", "input": {"command": "git status"}}]}}) + "\n")
xdir = f"{t}/codex/sessions/2026/12/03"
os.makedirs(xdir)
def rollout(name, meta):
    p = f"{xdir}/rollout-2026-12-03T00-00-00-{name}.jsonl"
    open(p, "w").write(json.dumps({"type": "session_meta", "payload": {"cwd": proj, **meta}}) + "\n")
    return p
rollout("parent", {"id": "parent"})
time.sleep(0.05)
# A subagent rollout written after its parent must never be reported as "the latest session".
rollout("child", {"id": "child", "source": {"subagent": {"thread_spawn": {"parent_thread_id": "parent", "agent_path": "/root/plan"}}}})
os.utime(f"{cdir}/main.jsonl", (time.time() - 60, time.time() - 60))
PY
run() { env -u CLAUDECODE -u CODEX_THREAD_ID -u CODEX_SANDBOX -u CODEX_SANDBOX_NETWORK_DISABLED \
  HOME="$T/home" CODEX_HOME="$T/codex" "$@" python3 "$REPORT" --project "$PROJ" --json; }
run CLAUDECODE=1 > "$T/r.json" || fail "under Claude Code the report must find the Claude session"
[ "$(field "$T/r.json" 'd["agent"]')" = '"claude"' ] || fail "CLAUDECODE must select the Claude session"
run CODEX_THREAD_ID=parent > "$T/r.json" || fail "under Codex the report must find the Codex session"
[ "$(field "$T/r.json" 'd["agent"]')" = '"codex"' ] || fail "CODEX_THREAD_ID must select the Codex session, not --agent claude by default"
[ "$(field "$T/r.json" '[s["label"] for s in d["subagents"]]')" = '["? /root/plan"]' ] ||
  fail "the Codex parent, not its newer subagent rollout, is the latest session: $(field "$T/r.json" 'd["subagents"]')"
run > "$T/r.json" || fail "outside both agents the report must still find a session"
[ "$(field "$T/r.json" 'd["agent"]')" = '"codex"' ] || fail "outside both agents the newest session (Codex here) is reported"
set +e; run CLAUDECODE=1 CODEX_THREAD_ID=parent >/dev/null 2>"$T/err"; code=$?; set -e
[ "$code" -eq 2 ] && grep -q "pass --agent claude or --agent codex" "$T/err" || fail "both agents' markers must fail with a usage error"
rm "$T"/codex/sessions/2026/12/03/*.jsonl
set +e; run CODEX_THREAD_ID=parent >/dev/null 2>"$T/err"; code=$?; set -e
[ "$code" -eq 1 ] && grep -q "no codex session log found.*try --agent claude" "$T/err" || fail "a missing Codex log must fail and name the other agent"

# --- unrecognisable logs fail loudly ----------------------------------------------------
printf '{"hello": 1}\n' > "$T/other.jsonl"
set +e; python3 "$REPORT" "$T/other.jsonl" >/dev/null 2>"$T/err"; code=$?; set -e
[ "$code" -eq 1 ] && grep -q "not a recognisable" "$T/err" || fail "an unknown log format must fail, not report nothing"
python3 "$REPORT" "$T/claude.jsonl" | grep -q "^\*\*Gates run:\*\* 2 (1 passed, 1 failed" || fail "the Markdown report must count gates"

echo "PASS: session-report summarises Claude Code and Codex logs (skills, instructions, executed gates, edits, repeats, tokens) and rejects unknown formats; with no log it reports the agent that runs it."
