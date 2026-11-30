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
commands, gates (command, ok), edited_files, repeated_calls, tokens, unparsed.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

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
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?^\s*\2\s*$", re.M | re.S)
QUOTED = re.compile(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"")


def executed_text(cmd: str) -> str:
    """The command with heredoc bodies and quoted strings removed: what the shell runs, not data."""
    return QUOTED.sub("''", HEREDOC.sub("<<HEREDOC", cmd))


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


def _claude(path: Path, acc: _Acc) -> None:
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
        for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
            if isinstance(usage.get(k), int):
                acc.tokens[k] += usage[k]
        content = msg.get("content")
        if not isinstance(content, list):
            continue
        texts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        if msg.get("role") == "assistant" and texts and not rec.get("isSidechain"):
            acc.final_text = "\n".join(texts)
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


def _codex(path: Path, acc: _Acc) -> None:
    last_total: dict = {}
    for line in path.open(encoding="utf-8", errors="replace"):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            acc.unparsed += 1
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
    return {
        "agent": agent,
        "sessions": [str(p) for p in paths],
        "tool_calls": dict(acc.tool_calls.most_common()),
        "skills": list(dict.fromkeys(acc.skills)),
        "skill_files_read": list(dict.fromkeys(acc.skill_files)),
        "instructions_read": list(dict.fromkeys(acc.instructions)),
        "commands": acc.commands,
        "gates": [{"command": g["command"][:300], "ok": g["ok"]} for g in gates],
        "edited_files": list(dict.fromkeys(acc.edited)),
        "repeated_calls": [{"tool": n, "input": i[:200], "count": c}
                           for (n, i), c in acc.signatures.most_common() if c >= REPEAT_THRESHOLD],
        "tokens": dict(acc.tokens),
        "unparsed": acc.unparsed,
        "final_text": acc.final_text,
    }


def claude_session_files(main: Path) -> list[Path]:
    """A Claude session log plus its subagent logs."""
    sub = main.with_suffix("") / "subagents"
    return [main] + (sorted(sub.glob("agent-*.jsonl")) if sub.is_dir() else [])
