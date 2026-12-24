#!/usr/bin/env python3
"""Report what an agent session did, from its Claude Code or Codex session log.

Shows the skills and instruction files it loaded, the harness gates it ran (and whether they
passed), the stages those gates name, files it edited, repeated identical tool calls, token use, and
one row per subagent (role, stages, tool calls, tokens, report length) flagged against
.agents/agents/delegation.md. This is the raw data for
harness retrospectives and for grading the behavioural evals (harness/evals/).

  session-report.py                          latest session of the agent running it (+ subagents);
                                             from a plain terminal, the agent with the newest session
  session-report.py --agent claude|codex     latest session of that agent whose cwd is this project
  session-report.py --latest 5               the five latest sessions, one report each
  session-report.py <log.jsonl> [...]        specific logs (agent detected from the format)
  session-report.py ... --json               machine-readable output

The log formats are internal to each agent; unrecognised records are counted, never hidden.
Exit codes: 0 ok, 1 no session found or unreadable log, 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent / "lib"))
import session_log as sl  # noqa: E402

ROOT = Path(os.path.abspath(__file__)).parents[2].resolve()


def latest_claude(project: Path, n: int) -> list[list[Path]]:
    d = sl.claude_project_dir(project)
    mains = sorted(d.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)[:n]
    return [sl.claude_session_files(m) for m in mains]


def latest_codex(project: Path, n: int) -> list[list[Path]]:
    """The n newest top-level Codex sessions whose cwd is the project (subagent rollouts excluded)."""
    found = []
    logs = sorted(sl.codex_sessions_root().glob("*/*/*/rollout-*.jsonl"),
                  key=lambda p: p.stat().st_mtime, reverse=True)
    for log in logs:
        meta = sl._codex_meta(log)
        if not meta or sl.is_codex_subagent(meta):
            continue
        cwd = str(meta.get("cwd", ""))
        if cwd == str(project) or cwd.startswith(str(project) + "/"):
            found.append([log])
            if len(found) == n:
                break
    return found


LATEST = {"claude": latest_claude, "codex": latest_codex}


def choose_agent(project: Path) -> tuple[str | None, str]:
    """(agent, why) for a report with no --agent: the agent running this command, or outside
    both agents the one with the newest session for the project. (None, why) when ambiguous."""
    running = sl.running_agents(dict(os.environ))
    if len(running) == 1:
        return running[0], f"running under {running[0]}"
    if running:
        return None, "both Claude Code and Codex markers are set"
    newest = {a: g[0][0].stat().st_mtime for a, f in LATEST.items() if (g := f(project, 1))}
    if not newest:
        return "claude", "no session found for either agent"
    agent = max(newest, key=newest.get)
    return agent, f"not run by an agent; {agent} has the newest session for this project"


def render(s: dict) -> str:
    gates_ok = sum(1 for g in s["gates"] if g["ok"])
    gates_bad = sum(1 for g in s["gates"] if g["ok"] is False)
    lines = [f"# Session report — {s['agent']}", ""]
    lines += [f"- Log: `{p}`" for p in s["sessions"]]
    lines += ["", f"**Tool calls:** {sum(s['tool_calls'].values())} — " +
              ", ".join(f"{k} {v}" for k, v in list(s["tool_calls"].items())[:12])]
    lines += [f"**Skills invoked:** {', '.join(s['skills']) or 'none'}"]
    lines += [f"**Skill files read directly:** {', '.join(s['skill_files_read']) or 'none'}"]
    lines += [f"**Instruction files read:** {len(s['instructions_read'])}"]
    lines += [f"  - `{p}`" for p in s["instructions_read"][:40]]
    lines += [f"**Gates run:** {len(s['gates'])} ({gates_ok} passed, {gates_bad} failed, "
              f"{len(s['gates']) - gates_ok - gates_bad} unknown)"]
    lines += [f"  - {'PASS' if g['ok'] else 'FAIL' if g['ok'] is False else '????'} `{g['command'][:160]}`"
              for g in s["gates"][:40]]
    lines += [f"**Stages named by gates:** {', '.join(s['stages']) or 'none'}"]
    lines += [f"**Files edited:** {len(s['edited_files'])}"]
    lines += [f"  - `{p}`" for p in s["edited_files"][:40]]
    lines += [f"**Repeated identical calls (≥{sl.REPEAT_THRESHOLD}):** {len(s['repeated_calls'])}"]
    lines += [f"  - {r['count']}× {r['tool']} `{r['input'][:120]}`" for r in s["repeated_calls"][:10]]
    lines += [f"**Tokens:** " + (", ".join(f"{k} {v:,}" for k, v in s["tokens"].items()) or "not recorded")]
    lines += [f"**Unrecognised records:** {s['unparsed']}"]
    lines += [f"**Orchestrator stage flags:** " + ("; ".join(s.get("orchestrator_flags", [])) or "none")]
    subs = s.get("subagents", [])
    lines += ["", f"**Subagents:** {len(subs)}"]
    if subs:
        lines += ["", "| Role | Subagent | Stages | Tool calls | Tokens | Report lines | Flags |",
                  "|---|---|---|---|---|---|---|"]
        lines += [f"| {r['role']} | {r['label'][:50]} | {', '.join(r['stages']) or '—'} | {r['tool_calls']} | "
                  f"{r['tokens']:,} | {r['report_lines']} | {'; '.join(r['flags']) or 'ok'} |" for r in subs]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("logs", nargs="*", type=Path)
    ap.add_argument("--agent", choices=("claude", "codex"),
                    help="default: the agent running this command (CLAUDECODE / CODEX_THREAD_ID)")
    ap.add_argument("--project", type=Path, default=ROOT)
    ap.add_argument("--latest", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.latest < 1:
        print("FAIL: --latest must be at least 1", file=sys.stderr)
        return 2

    if args.logs:
        groups = [[p] for p in args.logs]
    else:
        agent, why = (args.agent, "--agent") if args.agent else choose_agent(args.project.resolve())
        if agent is None:
            print(f"FAIL: cannot tell which agent to report ({why}); pass --agent claude or --agent codex",
                  file=sys.stderr)
            return 2
        groups = LATEST[agent](args.project.resolve(), args.latest)
        if not groups:
            other = "codex" if agent == "claude" else "claude"
            print(f"FAIL: no {agent} session log found for {args.project} ({why}); "
                  f"try --agent {other} or pass a log path", file=sys.stderr)
            return 1
    try:
        summaries = []
        for g in groups:
            s = sl.summarize(g)
            s["subagents"] = sl.subagent_rows(sl.subagents(s["agent"], g[0]))
            main_stages = s["stages"] if len(g) == 1 else sl.summarize([g[0]])["stages"]
            s["orchestrator_flags"] = sl.orchestrator_flags(main_stages)
            summaries.append(s)
    except (sl.LogFormatError, OSError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(summaries if len(summaries) > 1 else summaries[0], indent=2))
    else:
        print("\n\n".join(render(s) for s in summaries))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
