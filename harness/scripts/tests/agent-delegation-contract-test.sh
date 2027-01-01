#!/usr/bin/env bash
# Contract test for stage delegation (.agents/agents/delegation.md) and its measurement in
# harness/scripts/session-report.py.
# Invariant: every delegating workflow and every role definition (common, Claude Code, Codex) points
# to the one delegation contract, the contract is not restated elsewhere, and the session report
# flags a harness-role subagent that touched more than one stage or returned a report longer than
# the contract allows, or ran a stage its stage profile's Role column assigns to someone else (the
# main session included, as `orchestrator`). A Codex subagent is measured on its own work, not the parent history it was
# forked with, and approval reviewers are not counted as subagents.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
REPORT="$PROJECT_ROOT/harness/scripts/session-report.py"
CONTRACT="$PROJECT_ROOT/.agents/agents/delegation.md"
T=$(mktemp -d "${TMPDIR:-/tmp}/agent-delegation-contract.XXXXXX")
trap 'rm -rf "$T"' EXIT
fail() { echo "FAIL: $1" >&2; exit 1; }
field() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(json.dumps(eval(sys.argv[2], {}, {"d": d})))' "$1" "$2"; }

# --- One authoritative contract ------------------------------------------------------
[ -f "$CONTRACT" ] || fail "missing $CONTRACT"
grep -q '^## Report$' "$CONTRACT" || fail "delegation.md must have a '## Report' section (linked as #report)"
max=$(python3 -c "import sys; sys.path.insert(0,'$PROJECT_ROOT/harness/scripts/lib'); import session_log; print(session_log.REPORT_MAX_LINES)")
grep -q "at most $max lines" "$CONTRACT" || fail "delegation.md and session_log.REPORT_MAX_LINES ($max) must agree"

# Workflows linking the contract (and not restating it) is checked by agent-routing-contract-test.sh.
# --- Stage roles: profiles own them, generator workflows link them -------------------------
roles() { python3 -c "import sys; sys.path.insert(0,'$PROJECT_ROOT/harness/scripts/lib'); import stage_progress as sp, json; print(json.dumps(sp.profile_roles(sys.argv[1]), sort_keys=True))" "$1"; }
[ "$(python3 -c "import json,sys; d=json.loads(sys.argv[1]); print(d['Implement'], d['Test'], d['Code Quality Fix'], d['Orient'])" "$(roles sliced-lane-generator)")" = "orchestrator orchestrator orchestrator orchestrator" ] ||
  fail "sliced-lane profile must give its exit gates (Implement, Test, Code Quality Fix) to the orchestrator: $(roles sliced-lane-generator)"
for lane in sliced-lane-generator; do
  python3 -c "import sys; sys.path.insert(0,'$PROJECT_ROOT/harness/scripts/lib'); import stage_progress as sp; r=sp.profile_roles('$lane'); assert set(r)==set(sp.profile_stages('$lane')), r" ||
    fail "$lane profile must give every stage a Role"
  wf="$PROJECT_ROOT/.agents/workflows/$lane.md"
  grep -q "](../../harness/templates/summary-profiles/$lane.md)" "$wf" || fail "$lane.md must link its stage profile for roles"
  grep -q '](../agents/delegation.md#test-fix-loop)' "$wf" || fail "$lane.md must route production-code test failures through the Test-fix loop"
  grep -q 'acting as the \*\*Generator\*\*' "$wf" && fail "$lane.md must not make one implementer run the whole lane"
done
grep -q '^## Test-fix loop$' "$CONTRACT" || fail "delegation.md must define the Test-fix loop"

# --- Token cost: waiting, context size, and quality checks before device tests ------------
GENERATOR="$PROJECT_ROOT/.agents/workflows/sliced-lane-generator.md"
grep -q "^- \*\*Wait once, don't poll\*\*" "$PROJECT_ROOT/AGENTS.md" || fail "AGENTS.md must own the Wait once rule"
grep -q '`AGENTS.md`, "Wait once"' "$CONTRACT" || fail "delegation.md must point to the Wait once rule"
grep -q '^\*\*One slice per session\.\*\*' "$GENERATOR" || fail "the generator must run one slice per session"
grep -q 'run-stage-gate.py "$FEATURE_DIR" --stage Implement ' "$GENERATOR" || fail "the generator must record Implement with the harness gate"
grep -q 'with `--no-record`' "$GENERATOR" || fail "new test code must be checked before device runs"
grep -q 'no feature-level RED/TDD' "$GENERATOR" && fail "the generator must not forbid test-first work inside a slice"
grep -q '^### Stage 4 — Build the slice$' "$GENERATOR" || fail "the generator must let the slice be built in any order"
grep -q 'check-slice-passing.py' "$GENERATOR" || fail "the generator must end on the Strict Verification Gate"

grep -q 'The main session runs Specify and Implementation Plan itself; one `designer` runs UX Design until its gates pass.' \
  "$PROJECT_ROOT/.agents/workflows/harness-planning.md" ||
  fail "harness-planning must keep Specify and Implementation Plan in the main session and give UX Design to one designer"
grep -q 'have the user start a fresh session' "$PROJECT_ROOT/.agents/workflows/harness-planning.md" ||
  fail "harness-planning must hand off to a fresh implementation session"
grep -q 'Unfinished work is not `Blocked`' "$CONTRACT" || fail "delegation.md must keep unfinished work apart from Blocked"
for stage in 'Specify & Clarify' 'Implementation Plan & Analyze'; do
  grep -q "^| $stage | .* | orchestrator |\$" "$PROJECT_ROOT/harness/templates/summary-profiles/harness-planning.md" ||
    fail "the harness-planning profile must run $stage in the main session"
done
grep -q '^| UX Design | .* | designer |$' "$PROJECT_ROOT/harness/templates/summary-profiles/harness-planning.md" ||
  fail "the harness-planning profile must run UX Design as designer"
grep -q '^model: sonnet$' "$PROJECT_ROOT/.claude/agents/designer.md" &&
  grep -q '^effort: medium$' "$PROJECT_ROOT/.claude/agents/designer.md" ||
  fail "the designer runs on sonnet at medium effort"
grep -q '^model = "gpt-6.2-sol"$' "$PROJECT_ROOT/.codex/agents/designer.toml" &&
  grep -q '^model_reasoning_effort = "medium"$' "$PROJECT_ROOT/.codex/agents/designer.toml" ||
  fail "the Codex designer runs on gpt-6.2-sol at medium effort"

for f in "$PROJECT_ROOT"/.agents/agents/{planner,designer,generator,tester,evaluator}.md; do
  grep -q '](delegation.md#report)' "$f" || fail "$(basename "$f") must link delegation.md#report"
done
for f in "$PROJECT_ROOT"/.claude/agents/*.md "$PROJECT_ROOT"/.codex/agents/*.toml; do
  grep -q '.agents/agents/delegation.md#report' "$f" || fail "${f#"$PROJECT_ROOT"/} must point to the delegation report"
done

# --- Claude Code: subagent logs with .meta.json agentType ------------------------------
mkdir -p "$T/claude/main/subagents"
python3 - "$T/claude" <<'PY'
import json, sys, pathlib
d = pathlib.Path(sys.argv[1])
def a(blocks, side=False, usage=None):
    m = {"role": "assistant", "content": blocks, "usage": usage or {"input_tokens": 10, "output_tokens": 5}}
    return {"type": "assistant", "sessionId": "s", "isSidechain": side, "message": m}
def u(blocks, side=False): return {"type": "user", "sessionId": "s", "isSidechain": side, "message": {"role": "user", "content": blocks}}
def bash(i, cmd): return {"type": "tool_use", "id": i, "name": "Bash", "input": {"command": cmd}}
def res(i): return {"type": "tool_result", "tool_use_id": i, "content": "ok"}
def text(t): return {"type": "text", "text": t}
def write(path, recs): path.write_text("\n".join(json.dumps(r) for r in recs) + "\n")
write(d / "main.jsonl", [
    a([bash("m1", 'python3 harness/scripts/record-stage.py "$F" --stage "UX Design" --evidence x.md')]), u([res("m1")]),
    a([text("orchestrating")])])
sub = d / "main/subagents"
# A planner that ran two stage gates (UX Design belongs to the designer) and returned a 20-line report: all flagged.
write(sub / "agent-p1.jsonl", [
    a([bash("p1", 'bash harness/scripts/check-stage-artifacts.sh --platform android harness-planning specify "$F"')], True), u([res("p1")], True),
    a([bash("p2", 'python3 harness/scripts/record-stage.py "$F" --stage "UX Design" --evidence x.md')], True), u([res("p2")], True),
    a([text("\n".join(f"line {i}" for i in range(20)))], True)])
(sub / "agent-p1.meta.json").write_text(json.dumps({"agentType": "planner", "description": "Plan pins"}))
# A tester on one stage (gate slug and receipt name are the same stage) with a short report: ok.
write(sub / "agent-t1.jsonl", [
    a([bash("t1", 'bash harness/scripts/check-stage-artifacts.sh --platform ios bug-fixing testing "$F"')], True), u([res("t1")], True),
    a([bash("t2", 'python3 harness/scripts/record-stage.py "$F" --stage Testing -- true')], True), u([res("t2")], True),
    a([text("Stage: Testing — Complete\nGate: check-stage-artifacts.sh → exit 0")], True)])
(sub / "agent-t1.meta.json").write_text(json.dumps({"agentType": "tester", "description": "Run tests"}))
# A non-harness helper with a long answer: listed, never flagged.
write(sub / "agent-w1.jsonl", [a([text("\n".join(f"fact {i}" for i in range(30)))], True)])
(sub / "agent-w1.meta.json").write_text(json.dumps({"agentType": "web-fetch", "description": "Read docs"}))
# An implementer that recorded the UX Design stage: the planning profile assigns it to the designer.
write(sub / "agent-x1.jsonl", [
    a([bash("x1", 'python3 harness/scripts/record-stage.py "$F" --stage "UX Design" --evidence x.md')], True), u([res("x1")], True),
    a([text("Stage: Implementation — Complete")], True)])
(sub / "agent-x1.meta.json").write_text(json.dumps({"agentType": "implementer", "description": "Implement pins"}))
PY
CODEX_HOME="$T/empty-codex" python3 "$REPORT" "$T/claude/main.jsonl" --json > "$T/c.json" || fail "a Claude session with subagents must be summarised"
[ "$(field "$T/c.json" '[r["role"] for r in d["subagents"]]')" = '["planner", "tester", "web-fetch", "implementer"]' ] ||
  fail "Claude subagents are found with their agentType: $(field "$T/c.json" 'd["subagents"]')"
[ "$(field "$T/c.json" 'd["subagents"][0]["stages"]')" = '["Specify & Clarify", "UX Design"]' ] ||
  fail "gate slugs map to receipt stage names: $(field "$T/c.json" 'd["subagents"][0]["stages"]')"
[ "$(field "$T/c.json" 'd["subagents"][0]["flags"]')" = '["touched 2 stages", "report 20 lines (max 15)", "Specify & Clarify run by planner; profile assigns orchestrator", "UX Design run by planner; profile assigns designer"]' ] ||
  fail "a planner on two stages, one of them the designer's, with a long report is flagged: $(field "$T/c.json" 'd["subagents"][0]["flags"]')"
[ "$(field "$T/c.json" '(d["subagents"][1]["stages"], d["subagents"][1]["flags"])')" = '[["Testing"], []]' ] ||
  fail "a gate and its receipt name count as one stage; a short report is ok: $(field "$T/c.json" 'd["subagents"][1]')"
[ "$(field "$T/c.json" 'd["subagents"][2]["flags"]')" = '[]' ] || fail "non-harness subagents are never flagged"
[ "$(field "$T/c.json" 'd["subagents"][3]["flags"]')" = '["UX Design run by implementer; profile assigns designer"]' ] ||
  fail "an implementer recording the designer's stage is flagged: $(field "$T/c.json" 'd["subagents"][3]["flags"]')"
[ "$(field "$T/c.json" 'd["orchestrator_flags"]')" = '["UX Design run by orchestrator; profile assigns designer"]' ] ||
  fail "the main session running a designer stage is flagged (subagent gates are not attributed to it): $(field "$T/c.json" 'd["orchestrator_flags"]')"
[ "$(field "$T/c.json" 'd["subagents"][1]["tokens"]')" = 45 ] || fail "subagent tokens are summed per log"
python3 "$REPORT" "$T/claude/main.jsonl" | grep -q '| planner | Plan pins | Specify & Clarify, UX Design |' ||
  fail "the text report shows a subagent table"

# --- Codex: forked child rollouts, guardians excluded ------------------------------------
mkdir -p "$T/codex/sessions/2026/12/01"
python3 - "$T/codex/sessions/2026/12/01" <<'PY'
import json, sys, pathlib
d = pathlib.Path(sys.argv[1])
def meta(i, source, **kw): return {"ordinal": 1, "type": "session_meta", "payload": {"id": i, "cwd": "/repo", "source": source, **kw}}
def call(o, cid, cmd): return {"ordinal": o, "type": "response_item", "payload": {"type": "function_call", "call_id": cid, "name": "exec_command", "arguments": json.dumps({"cmd": cmd})}}
def out(o, cid): return {"ordinal": o, "type": "response_item", "payload": {"type": "function_call_output", "call_id": cid, "output": '{"exit_code":0}'}}
def tokens(o, n): return {"ordinal": o, "type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": n, "output_tokens": 1, "total_tokens": n + 1}}}}
def done(o, msg): return {"ordinal": o, "type": "event_msg", "payload": {"type": "task_complete", "last_agent_message": msg}}
def write(name, recs): (d / name).write_text("\n".join(json.dumps(r) for r in recs) + "\n")
parent_gate = call(2, "c1", "bash harness/scripts/check-stage-artifacts.sh --platform android harness-planning specify .scratch/x")
write("rollout-2026-12-01T00-00-00-parent.jsonl", [meta("P", "vscode"), parent_gate, out(3, "c1"), tokens(4, 100), done(5, "done")])
# Forked implementer: ordinals 2-3 copy the parent's history (a planning gate); its own work starts at 10.
write("rollout-2026-12-01T00-01-00-impl.jsonl", [
    meta("I", {"subagent": {"thread_spawn": {"parent_thread_id": "P", "depth": 1, "agent_path": "/root/implement_pins", "agent_nickname": "Ada", "agent_role": None}}},
         subagent_history_start_ordinal=10),
    parent_gate, out(3, "c1"),
    call(10, "i1", "cd android && ./gradlew assembleDebug"), out(11, "i1"), tokens(12, 50),
    done(13, "Stage: Implementation — Complete")])
# Approval reviewer: not a subagent.
write("rollout-2026-12-01T00-02-00-guardian.jsonl", [meta("G", {"subagent": {"other": "guardian"}}), tokens(2, 5)])
PY
CODEX_HOME="$T/codex" python3 "$REPORT" "$T/codex/sessions/2026/12/01/rollout-2026-12-01T00-00-00-parent.jsonl" --json > "$T/x.json" ||
  fail "a Codex session with subagents must be summarised"
[ "$(field "$T/x.json" '[(r["role"], r["label"]) for r in d["subagents"]]')" = '[["implementer", "Ada /root/implement_pins"]]' ] ||
  fail "Codex children are found by parent_thread_id, role inferred from agent_path, guardians excluded: $(field "$T/x.json" 'd["subagents"]')"
[ "$(field "$T/x.json" '(d["subagents"][0]["stages"], d["subagents"][0]["tool_calls"], d["subagents"][0]["tokens"])')" = '[[], 1, 51]' ] ||
  fail "a forked Codex subagent is measured on its own work only: $(field "$T/x.json" 'd["subagents"][0]')"
[ "$(field "$T/x.json" 'd["stages"]')" = '["Specify & Clarify"]' ] || fail "the parent's own stages are reported"

echo "PASS: one delegation contract (with the Test-fix loop) is linked from every delegating workflow and role definition, stage profiles assign a role to every generator stage, and session-report measures each subagent's stages, tokens, report length, and role mismatches (Claude Code and Codex, forked history and approval reviewers excluded)."
