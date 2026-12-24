"""Read Claude Code and Codex session logs into one harness-oriented summary.

Both formats are internal to their agents and change between versions (Claude Code's docs say so
explicitly). This module therefore never guesses silently: records it cannot interpret are counted
in `unparsed`, and a log with no recognisable records raises LogFormatError.

Claude Code:  ~/.claude/projects/<cwd with non-alphanumerics as '-'>/<session>.jsonl
              (+ <session>/subagents/agent-*.jsonl). assistant message.content[] tool_use
              {id, name, input}; user message.content[] tool_result {tool_use_id, content, is_error};
              message.usage token counts.
Codex:        ~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl. response_item payloads
              custom_tool_call {call_id, name, input} (code mode: `tools.exec_command({cmd: ...})`,
              apply_patch text) / function_call {call_id, name, arguments} and their *_output
              records; event_msg token_count {info.total_token_usage}.

summarize(paths) returns a dict with: agent, sessions, tool_calls (by name), skills, instructions_read,
commands, gates (command, ok), stages, edited_files, repeated_calls, tokens, unparsed, final_text.

subagents(agent, main) finds a session's subagent logs (Claude: <session>/subagents/agent-*.jsonl with
its .meta.json agentType; Codex: rollouts whose session_meta names the session as parent_thread_id,
excluding approval "guardian" reviewers), and subagent_rows() measures each against
.agents/agents/delegation.md: one stage per subagent, a report of at most REPORT_MAX_LINES lines, and
only stages whose stage-profile Role is that subagent's role. orchestrator_flags() flags stages the
main session ran itself although the profile assigns them to a role.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent))
import stage_progress  # noqa: E402

# A gate counts only when executed (interpreter or ./gradlew / xcodebuild at a command start), not when
# a script is merely printed with cat/sed/grep.
_START = r"(?:^|[;&|(]\s*|&&\s*|\|\|\s*)"
GATE = re.compile(_START + r"(?:env\s+\S+=\S+\s+)*(?:(?:bash|sh|zsh|python3?)\s+(?!-n\b)(?:-\S+\s+)*\S*"
                  r"(?:check-[\w-]+\.(?:sh|py)|record-stage\.py|run-[\w-]+\.sh|[\w-]+-contract-test\.(?:sh|py)|"
                  r"archive-change\.py|print-context-index\.sh)|\S*gradlew\s+\S+|xcodebuild\b)", re.M)
READER = re.compile(_START + r"(?:cat|sed|head|tail|less|more|grep|rg|awk|bat|nl)\b[^;&|]*", re.M)
INSTRUCTION = re.compile(r"(?:^|[/\s'\"=])(AGENTS\.md|CLAUDE\.md|\.agents/(?:workflows|rules|skills|agents|gates|prompts)/[\w./-]+\.md)")
SKILL_FILE = re.compile(r"\.agents/skills/([\w-]+)/SKILL\.md")
PATCH_FILE = re.compile(r"^\*\*\* (?:Add|Update|Delete) File: (.+?)\s*$|^\*\*\* Move to: (.+?)\s*$", re.M)
CODEX_CMD = re.compile(r"""\bcmd\s*:\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`)""")
CODEX_EXIT = re.compile(r'exit_code\\?"?\s*:\s*(-?\d+)')
CLAUDE_EXIT = re.compile(r"Exit code (\d+)")
REPEAT_THRESHOLD = 3
REPORT_MAX_LINES = 15
HARNESS_ROLES = ("planner", "designer", "implementer", "tester", "evaluator")
# The stage a gate names: check-stage-artifacts.sh [--opt val] <workflow> <stage>, record-stage.py ... --stage S
STAGE_ARTIFACTS = re.compile(r"check-stage-artifacts\.sh\s+(?:--[\w-]+\s+\S+\s+)*([\w-]+)\s+([\w-]+)")
RECORD_STAGE = re.compile(r"record-stage\.py\b.*?--stage[\s=]+(\"[^\"]+\"|'[^']+'|\S+)", re.S)
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?^\s*\2\s*$", re.M | re.S)
QUOTED = re.compile(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"")


def executed_text(cmd: str) -> str:
    """The command with heredoc bodies and quoted strings removed: what the shell runs, not data."""
    return QUOTED.sub("''", HEREDOC.sub("<<HEREDOC", cmd))


STAGE_GATE_SCRIPT = Path(os.path.abspath(__file__)).parents[1] / "check-stage-artifacts.sh"
RECEIPT_CASE = re.compile(r'^\s*([\w/|-]+)\)\s*RECEIPT_STAGE="([^"]+)"', re.M)
_gate_stages: dict[str, str] | None = None


def gate_stages() -> dict[str, str]:
    """{"workflow/stage": receipt stage name}, read from check-stage-artifacts.sh's receipt mapping so
    gate slugs and record-stage.py names count as one stage. Gates without a receipt map to nothing."""
    global _gate_stages
    if _gate_stages is None:
        _gate_stages = {}
        for keys, stage in RECEIPT_CASE.findall(STAGE_GATE_SCRIPT.read_text()):
            for key in keys.split("|"):
                _gate_stages[key] = stage
        if not _gate_stages:
            raise LogFormatError(f"no RECEIPT_STAGE mapping found in {STAGE_GATE_SCRIPT}")
    return _gate_stages


def stages_in(gates: list[dict]) -> list[str]:
    """Summary stages named by the gates a session ran, in first-seen order."""
    found = []
    for g in gates:
        cmd = g["command"]
        for m in STAGE_ARTIFACTS.finditer(cmd):
            stage = gate_stages().get(f"{m.group(1)}/{m.group(2)}")
            if stage:
                found.append(stage)
        for m in RECORD_STAGE.finditer(cmd):
            name = m.group(1).strip("'\"")
            if not name.startswith("$"):
                found.append(name)
    return list(dict.fromkeys(found))


class LogFormatError(Exception):
    pass


def claude_project_dir(project: Path) -> Path:
    return Path.home() / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(project.resolve()))


def detect_agent(path: Path) -> str:
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("type") in ("session_meta", "response_item", "event_msg", "turn_context"):
                return "codex"
            if "sessionId" in rec or rec.get("type") in ("user", "assistant", "summary", "system"):
                return "claude"
    raise LogFormatError(f"{path}: not a recognisable Claude Code or Codex session log")


def _unquote_js(literal: str) -> str:
    body = literal[1:-1]
    try:
        return json.loads('"' + body.replace('\\\'', "'").replace("\\`", "`").replace('"', '\\"').replace('\\\\"', '\\"') + '"')
    except json.JSONDecodeError:
        return body.encode("utf-8", "replace").decode("unicode_escape", "replace")


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(_text(c.get("text", c.get("content", ""))) if isinstance(c, dict) else str(c) for c in content)
    return str(content)


class _Acc:
    def __init__(self) -> None:
        self.tool_calls: Counter = Counter()
        self.skills: list[str] = []          # invoked through the agent's skill mechanism
        self.skill_files: list[str] = []     # SKILL.md files read directly
        self.instructions: list[str] = []
        self.commands: list[dict] = []
        self.edited: list[str] = []
        self.signatures: Counter = Counter()
        self.tokens: Counter = Counter()
        self.unparsed = 0
        self.recognised = 0
        self.pending: dict[str, dict] = {}
        self.seen_ids: set[str] = set()
        self.final_text = ""
        self.last_text = ""                  # last assistant text in any record (a subagent log is all sidechain)

    def command(self, call_id: str, cmd: str) -> None:
        entry = {"command": cmd, "ok": None}
        self.commands.append(entry)
        if call_id:
            self.pending[call_id] = entry
        for segment in READER.finditer(cmd):
            for m in INSTRUCTION.finditer(segment.group(0)):
                self.instructions.append(m.group(1))
            for m in SKILL_FILE.finditer(segment.group(0)):
                self.skill_files.append(m.group(1))

    def read(self, path: str) -> None:
        m = INSTRUCTION.search(path)
        if m:
            self.instructions.append(m.group(1))
        m = SKILL_FILE.search(path)
        if m:
            self.skill_files.append(m.group(1))

    def result(self, call_id: str, ok: bool | None) -> None:
        entry = self.pending.pop(call_id, None)
        if entry is not None and ok is not None:
            entry["ok"] = ok


TOKEN_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def _add_usage(acc: _Acc, usage: dict) -> None:
    for k in TOKEN_KEYS:
        if isinstance(usage.get(k), int):
            acc.tokens[k] += usage[k]


def _claude(path: Path, acc: _Acc) -> None:
    by_message: dict[str, dict] = {}
    for line in path.open(encoding="utf-8", errors="replace"):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            acc.unparsed += 1
            continue
        if rec.get("type") not in ("user", "assistant"):
            continue  # metadata, summaries, and internal copies (e.g. api-request-blob) of earlier turns
        msg = rec.get("message")
        if not isinstance(msg, dict):
            acc.unparsed += 1
            continue
        acc.recognised += 1
        usage = msg.get("usage") or {}
        # Claude Code writes one record per content block of an API response, each repeating its usage:
        # count a response once (keyed by message id, last record wins); records without an id count as they are.
        if msg.get("id"):
            by_message[msg["id"]] = usage
        else:
            _add_usage(acc, usage)
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        texts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        if msg.get("role") == "assistant" and texts:
            acc.last_text = "\n".join(texts)
            if not rec.get("isSidechain"):
                acc.final_text = acc.last_text
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use":
                if block.get("id") in acc.seen_ids:
                    continue
                acc.seen_ids.add(block.get("id"))
                name, inp = block.get("name", "?"), block.get("input") or {}
                acc.tool_calls[name] += 1
                acc.signatures[(name, json.dumps(inp, sort_keys=True)[:2000])] += 1
                if name == "Skill":
                    acc.skills.append(str(inp.get("skill", "?")))
                elif name == "Bash":
                    acc.command(block.get("id", ""), str(inp.get("command", "")))
                elif name in ("Read", "Grep", "Glob"):
                    acc.read(str(inp.get("file_path") or inp.get("path") or ""))
                elif name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
                    acc.edited.append(str(inp.get("file_path") or inp.get("notebook_path") or "?"))
            elif block.get("type") == "tool_result":
                text = _text(block.get("content"))
                m = CLAUDE_EXIT.search(text)
                ok = False if block.get("is_error") or (m and m.group(1) != "0") else True
                acc.result(block.get("tool_use_id", ""), ok)
    for usage in by_message.values():
        _add_usage(acc, usage)


def _codex(path: Path, acc: _Acc) -> None:
    last_total: dict = {}
    # A spawned subagent's rollout starts with a copy of its parent's history; only records from
    # subagent_history_start_ordinal on are its own work.
    start = int(_codex_meta(path).get("subagent_history_start_ordinal") or 0)
    for line in path.open(encoding="utf-8", errors="replace"):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            acc.unparsed += 1
            continue
        if start and isinstance(rec.get("ordinal"), int) and rec.get("type") != "session_meta" and rec["ordinal"] < start:
            continue
        payload = rec.get("payload") if isinstance(rec.get("payload"), dict) else {}
        kind = payload.get("type")
        if rec.get("type") in ("session_meta", "turn_context", "response_item", "event_msg"):
            acc.recognised += 1
        if kind == "task_complete" and payload.get("last_agent_message"):
            acc.final_text = str(payload["last_agent_message"])
        elif kind == "message" and payload.get("role") == "assistant":
            parts = [c.get("text", "") for c in payload.get("content") or [] if isinstance(c, dict)]
            if any(parts):
                acc.final_text = "\n".join(parts)
        if kind == "token_count":
            info = payload.get("info") or {}
            if isinstance(info, dict) and isinstance(info.get("total_token_usage"), dict):
                last_total = info["total_token_usage"]
        elif kind in ("custom_tool_call", "function_call"):
            name = payload.get("name", "?")
            raw = str(payload.get("input") if kind == "custom_tool_call" else payload.get("arguments") or "")
            acc.tool_calls[name] += 1
            acc.signatures[(name, raw[:2000])] += 1
            call_id = payload.get("call_id", "")
            if name == "exec" or name in ("exec_command", "shell", "local_shell"):
                cmds = [_unquote_js(m.group(1)) for m in CODEX_CMD.finditer(raw)]
                if not cmds and name != "exec":
                    try:
                        args = json.loads(raw)
                        c = args.get("cmd") or args.get("command")
                        cmds = [" ".join(c) if isinstance(c, list) else str(c)] if c else []
                    except (json.JSONDecodeError, AttributeError):
                        pass
                for c in cmds:
                    acc.command(call_id, c)
            patch_text = raw.replace("\\n", "\n")
            for a, b in PATCH_FILE.findall(patch_text):
                acc.edited.append(a or b)
        elif kind in ("custom_tool_call_output", "function_call_output"):
            out = str(payload.get("output", ""))
            codes = CODEX_EXIT.findall(out)
            ok = None
            if codes:
                ok = all(c == "0" for c in codes)
            elif "Script failed" in out:
                ok = False
            acc.result(payload.get("call_id", ""), ok)
        elif rec.get("type") not in ("session_meta", "turn_context", "response_item", "event_msg", "world_state",
                                      "token_usage_record", "compacted", "inter_agent_communication_metadata"):
            acc.unparsed += 1
    for k, v in last_total.items():
        if isinstance(v, int):
            acc.tokens[k] += v


def summarize(paths: list[Path]) -> dict:
    if not paths:
        raise LogFormatError("no session log given")
    agents = {detect_agent(p) for p in paths}
    if len(agents) != 1:
        raise LogFormatError(f"mixed agents in one summary: {sorted(agents)}")
    agent = agents.pop()
    acc = _Acc()
    for p in paths:
        (_claude if agent == "claude" else _codex)(p, acc)
    if acc.recognised == 0:
        raise LogFormatError(f"no recognisable {agent} records in {', '.join(map(str, paths))}")
    gates = [c for c in acc.commands if GATE.search(executed_text(c["command"]))]
    final_text = acc.final_text or acc.last_text
    return {
        "agent": agent,
        "sessions": [str(p) for p in paths],
        "tool_calls": dict(acc.tool_calls.most_common()),
        "skills": list(dict.fromkeys(acc.skills)),
        "skill_files_read": list(dict.fromkeys(acc.skill_files)),
        "instructions_read": list(dict.fromkeys(acc.instructions)),
        "commands": acc.commands,
        "gates": [{"command": g["command"][:300], "ok": g["ok"]} for g in gates],
        "stages": stages_in(gates),
        "edited_files": list(dict.fromkeys(acc.edited)),
        "repeated_calls": [{"tool": n, "input": i[:200], "count": c}
                           for (n, i), c in acc.signatures.most_common() if c >= REPEAT_THRESHOLD],
        "tokens": dict(acc.tokens),
        "unparsed": acc.unparsed,
        "final_text": final_text,
    }


def claude_session_files(main: Path) -> list[Path]:
    """A Claude session log plus its subagent logs."""
    sub = main.with_suffix("") / "subagents"
    return [main] + (sorted(sub.glob("agent-*.jsonl")) if sub.is_dir() else [])


def codex_sessions_root() -> Path:
    return Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "sessions"


# Variables each agent exports to the commands it runs: Claude Code sets CLAUDECODE; Codex sets
# CODEX_THREAD_ID (and CODEX_SANDBOX* when sandboxed). CODEX_HOME is user config, not a marker.
AGENT_MARKERS = {"claude": ("CLAUDECODE",),
                 "codex": ("CODEX_THREAD_ID", "CODEX_SANDBOX", "CODEX_SANDBOX_NETWORK_DISABLED")}


def running_agents(env: dict[str, str]) -> list[str]:
    """The agents whose markers are set in env: [] outside both, two entries if ambiguous."""
    return [agent for agent, keys in AGENT_MARKERS.items() if any(env.get(k) for k in keys)]


def is_codex_subagent(meta: dict) -> bool:
    """A spawned subagent or guardian rollout, not a top-level Codex session."""
    source = meta.get("source")
    return isinstance(source, dict) and "subagent" in source


def _codex_meta(path: Path) -> dict:
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                return {}
            return rec.get("payload", {}) if rec.get("type") == "session_meta" else {}
    return {}


def _role(name: str) -> str:
    n = name.lower()
    for role, keys in (("designer", ("design",)), ("planner", ("plan",)), ("implementer", ("implement", "generator")),
                       ("tester", ("test",)), ("evaluator", ("eval", "review"))):
        if any(k in n for k in keys):
            return role
    return name or "unknown"


def subagents(agent: str, main: Path, codex_root: Path | None = None) -> list[dict]:
    """[{path, role, label}] for each subagent the session started (Codex: recursively)."""
    if agent == "claude":
        out = []
        for log in claude_session_files(main)[1:]:
            meta_path = log.with_suffix(".meta.json")
            meta = json.loads(meta_path.read_text()) if meta_path.is_file() else {}
            kind = str(meta.get("agentType") or "unknown")
            out.append({"path": log, "role": _role(kind) if kind in HARNESS_ROLES else kind,
                        "label": meta.get("description") or log.stem})
        return out
    root = codex_root or codex_sessions_root()
    children: dict[str, list[tuple[Path, dict]]] = {}
    for log in root.glob("*/*/*/rollout-*.jsonl"):
        meta = _codex_meta(log)
        spawn = ((meta.get("source") or {}).get("subagent") or {}).get("thread_spawn") if isinstance(meta.get("source"), dict) else None
        if spawn and spawn.get("parent_thread_id"):
            children.setdefault(spawn["parent_thread_id"], []).append((log, {**spawn, "id": meta.get("id")}))
    out, queue = [], [_codex_meta(main).get("id")]
    while queue:
        for log, spawn in sorted(children.get(queue.pop(0), []), key=lambda x: x[0].name):
            path = str(spawn.get("agent_path") or "")
            out.append({"path": log, "role": spawn.get("agent_role") or _role(path.rsplit("/", 1)[-1]),
                        "label": f"{spawn.get('agent_nickname') or '?'} {path}".strip()})
            queue.append(spawn.get("id"))
    return out


def _total_tokens(tokens: dict) -> int:
    if "total_tokens" in tokens:
        return int(tokens["total_tokens"])
    return sum(v for k, v in tokens.items() if k in ("input_tokens", "output_tokens",
                                                       "cache_creation_input_tokens", "cache_read_input_tokens"))


def role_flags(stages: list[str], role: str) -> list[str]:
    """Stages the profile assigns to someone other than `role`."""
    assigned = stage_progress.all_profile_roles()
    return [f"{stage} run by {role}; profile assigns {assigned[stage]}"
            for stage in stages if assigned.get(stage) and assigned[stage] != role]


def orchestrator_flags(main_stages: list[str]) -> list[str]:
    return role_flags(main_stages, "orchestrator")


def subagent_rows(subs: list[dict]) -> list[dict]:
    """Per-subagent measures and delegation flags (harness roles only)."""
    rows = []
    for sub in subs:
        s = summarize([sub["path"]])
        report_lines = len([ln for ln in s["final_text"].splitlines() if ln.strip()])
        flags = []
        if sub["role"] in HARNESS_ROLES:
            if len(s["stages"]) > 1:
                flags.append(f"touched {len(s['stages'])} stages")
            if report_lines > REPORT_MAX_LINES:
                flags.append(f"report {report_lines} lines (max {REPORT_MAX_LINES})")
            flags += role_flags(s["stages"], sub["role"])
        rows.append({"role": sub["role"], "label": sub["label"], "log": str(sub["path"]),
                     "tool_calls": sum(s["tool_calls"].values()), "tokens": _total_tokens(s["tokens"]),
                     "stages": s["stages"], "report_lines": report_lines, "flags": flags})
    return rows
