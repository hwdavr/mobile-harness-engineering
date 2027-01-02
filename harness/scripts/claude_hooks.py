#!/usr/bin/env python3
"""Agent hooks (Claude Code and Codex) that enforce AGENTS.md rules inside the agent loop.

Wired from `.claude/settings.json` (Claude Code) and `.codex/hooks.json` (Codex, `--agent codex`).
Each event reads the hook JSON on stdin. Codex edits arrive as `apply_patch` with the patch text in
`tool_input.command`; every file the patch touches is checked, and the strictest decision wins.

  pre-edit       PreToolUse  (Claude: Edit|Write|MultiEdit|NotebookEdit; Codex: apply_patch)
                 - `.agents/{rules,workflows,skills}/` (common or app) → deny when unattended; otherwise
                   allowed (the user approves the file list in chat, per AGENTS.md)
                 - app production source without an approved plan or fast/standard intent → ask; deny when unattended
                 - app secrets files → deny
                 - subagent roles (payload agent_type): evaluator writes only review artifacts, planner no
                   app or harness code, tester no production source → deny
                 Codex hooks cannot ask, so "ask" becomes deny there.
  pre-shell      PreToolUse  (Codex: Bash) — commands naming an app secrets file → deny
                 (Claude Code denies those reads through settings.json and its sandbox)
  pre-agent      PreToolUse  (Claude: Agent) — adds the text of the change's Required and excepted rules to
                 the brief of an implementer, tester or evaluator. A subagent starts with an empty context,
                 so rules the main agent read do not reach it. The brief names the workspace; its Rule
                 Applicability table selects the rules. Codex has no such event here.
  post-shell     PostToolUse (Claude and Codex: Bash) — after a command that records a stage
                 (record-stage.py, check-stage-artifacts.sh), runs the fixed gate that stage triggers
                 (lib/stage_gates.py): Code Quality Fix after the stage before it, Verify Baseline after
                 Setup (reused when the app source is unchanged since the last green Test and Code
                 Quality Fix). Pass → one line of context; fail → the findings, fed back to the agent.
  post-edit      PostToolUse (Edit|Write|MultiEdit)
                 - syntax of edited harness files (.sh, .py, .json)
                 - app source-rule checkers, reported only for the edited file
                 - hand edits to a generated Stage Progress table; progress line after summary/slice edits
  stop           Stop / SubagentStop
                 - when the tree is dirty: lifecycle tracker + approved-artifact hashes of active workspaces
                   + generated Stage Progress matches receipts, with no stage skipped (record-stage.py)
                   + standard-mode rows pass check-quick-change.sh per platform (--complete when Complete)
                 - blocks at most MAX_STOP_BLOCKS times per session (circuit breaker), never re-enters
  session-start  SessionStart (startup|resume|clear|compact)
                 - prints a status bar computed by code: branch, dirty files, tracker rows, approvals

Unattended means permission_mode bypassPermissions or dontAsk, or HARNESS_UNATTENDED=1 (set by the
generator launchers): nobody can answer an "ask", so the hook denies instead.

Usage: claude_hooks.py <pre-edit|pre-shell|pre-agent|post-shell|post-edit|stop|session-start> [--agent claude|codex]
       (hook JSON on stdin; project root = $CLAUDE_PROJECT_DIR, $HARNESS_PROJECT_DIR, or this repo)
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(os.path.abspath(__file__)).parent
ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.environ.get("HARNESS_PROJECT_DIR")
            or SCRIPT_DIR.parents[1]).resolve()
sys.path.insert(0, str(SCRIPT_DIR / "lib"))
AGENT = "claude"  # set from --agent in __main__
SECRET_PATH = re.compile(r"(?:^|[/\s'\"=])(?:local\.properties|Secrets\.xcconfig|[\w.-]*\.local\.xcconfig|\.env[\w.-]*)(?=$|[\s'\";|&)<>])")
PATCH_FILE = re.compile(r"^\*\*\* (?:Add|Update|Delete) File: (.+?)\s*$|^\*\*\* Move to: (.+?)\s*$", re.M)

PLATFORMS = ("android", "ios")
UNATTENDED_MODES = {"bypassPermissions", "dontAsk"}
INSTRUCTION_PATH = re.compile(r"^(?:(?:android|ios)/)?\.agents/(?:rules|workflows|skills)/")
STATUS_LINE = re.compile(r"^\*\*Status\*\*:\s*(.+)$", re.M)
TRACKER_START, TRACKER_END = "<!-- HARNESS_TRACKER_START -->", "<!-- HARNESS_TRACKER_END -->"
ACTIVE_STATUSES = {"In Progress", "To be reviewed", "To be fixed", "To be human reviewed"}
MAX_STOP_BLOCKS = int(os.environ.get("HARNESS_MAX_STOP_BLOCKS", "2"))
CHECKERS = {
    "android": ("architecture", "compose", "localization", "navigation"),
    "ios": ("architecture", "swiftui", "localization", "navigation"),
}
CHECKER_TIMEOUT = 30
PROGRESS_FILE = re.compile(r"^(\.scratch/[^/]+)/(summary\.md|feature_list\.json|evidence/stage-receipts\.jsonl)$")


# --- shared helpers -----------------------------------------------------------

def read_event() -> dict:
    raw = sys.stdin.read()
    return json.loads(raw) if raw.strip() else {}


def edited_paths(event: dict) -> list[str]:
    """Raw paths a tool call writes: Claude's file_path, or every file in a Codex apply_patch."""
    tool_input = event.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        return []
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    if raw:
        return [raw]
    command = tool_input.get("command") or tool_input.get("patch") or tool_input.get("input") or ""
    if isinstance(command, list):
        command = "\n".join(str(c) for c in command)
    return [a or b for a, b in PATCH_FILE.findall(str(command))]


def to_rel(raw: str, event: dict) -> str | None:
    path = Path(raw)
    if not path.is_absolute():
        path = Path(event.get("cwd") or ROOT) / path
    try:
        rel = path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return None  # outside this project: not ours to gate
    return linked_path(rel)


def linked_path(rel: str) -> str:
    """The project path of a file in the shared harness submodule, so its edits meet the same rules."""
    return re.sub(r"^harness-core/(?:platforms/(?=(?:android|ios)/))?", "", rel)


def rel_paths(event: dict) -> list[str]:
    return [r for r in (to_rel(p, event) for p in edited_paths(event)) if r is not None]


def unattended(event: dict) -> bool:
    # HARNESS_UNATTENDED=1 is set by the generator launchers: no human answers prompts there.
    return event.get("permission_mode") in UNATTENDED_MODES or os.environ.get("HARNESS_UNATTENDED") == "1"


def status_of(md: Path) -> str:
    if not md.is_file():
        return ""
    m = STATUS_LINE.search(md.read_text(encoding="utf-8", errors="replace"))
    return m.group(1).strip() if m else ""


def tracker_rows() -> list[dict]:
    product = ROOT / "docs/product/product.md"
    if not product.is_file():
        return []
    rows, inside = [], False
    for line in product.read_text(encoding="utf-8").splitlines():
        if line.strip() == TRACKER_START:
            inside = True
            continue
        if line.strip() == TRACKER_END:
            break
        if not inside or not line.startswith("|") or line.startswith("| ID |") or line.startswith("|---"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            continue
        ws = re.sub(r"^\[([^\]]+)\].*$", r"\1", cells[2]).rstrip("/")
        rows.append({"id": cells[0], "workspace": ws, "status": cells[3]})
    return rows


def approved_workspaces() -> list[str]:
    """Workspaces that authorize implementation: an Approved plan, an Approved fast or standard intent,
    or a fast intent the user requested (kinds that decide no product behavior)."""
    found = []
    scratch = ROOT / ".scratch"
    if not scratch.is_dir():
        return found
    for ws in sorted(p for p in scratch.iterdir() if p.is_dir()):
        plan_status = status_of(ws / "implementation-plan.md")
        intent = ws / "intent.md"
        text = intent.read_text(encoding="utf-8", errors="replace") if intent.is_file() else ""
        fast = "## Entry Check" in text
        standard = re.search(r"^\*\*Mode\*\*:\s*standard\s*$", text, re.M) is not None
        intent_status = status_of(intent) if intent.is_file() else ""
        if (plan_status.startswith("Approved") or ((fast or standard) and intent_status.startswith("Approved"))
                or (fast and intent_status.startswith("Requested by user"))):
            found.append(ws.relative_to(ROOT).as_posix())
    return found


def progress_workspaces() -> list[tuple[dict, Path]]:
    """Tracker rows not yet Complete whose workspace has a summary.md (generated Stage Progress)."""
    return [(row, ROOT / row["workspace"]) for row in tracker_rows()
            if row["status"] != "Complete" and (ROOT / row["workspace"] / "summary.md").is_file()]


def stage_progress_module():
    import stage_progress  # noqa: E402  (lib/ on sys.path)
    return stage_progress


def main_source_dirs() -> dict[str, str]:
    import harness_platform  # noqa: E402  (lib/ on sys.path)
    return {p: f"{p}/{harness_platform.load(p).MAIN_SOURCE_DIR.rstrip('/')}/" for p in PLATFORMS}


def run(cmd: list[str], cwd: Path, timeout: int = CHECKER_TIMEOUT) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, (proc.stdout + proc.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s: {' '.join(cmd)}"


def emit(payload: dict) -> int:
    print(json.dumps(payload))
    return 0


# --- pre-edit -----------------------------------------------------------------

def pre_decision(decision: str, reason: str) -> int:
    return emit({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason,
    }})


# --- subagent-start -----------------------------------------------------------

RULE_ROLES = ("implementer", "tester", "evaluator")
ALWAYS_RULES = ["ARCH", "IMPL", "TEST"]


def active_rules(ws: Path) -> list[str]:
    """IDs the workspace's Rule Applicability table marks Required or excepted (plan first, then intent)."""
    for name in ("implementation-plan.md", "intent.md"):
        path = ws / name
        text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        m = re.search(r"^## Rule Applicability\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
        ids = []
        for line in (m.group(1) if m else "").splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            # The decision is the second cell, or the third when the table also names the rule document.
            if re.fullmatch(r"[A-Z0-9]+", cells[0]) and any(
                    c.startswith(("Required", "Exception — approved by ")) for c in cells[1:3]):
                ids.append(cells[0])
        if ids:
            return ids
    return []


def role_rules(platform: str, workspace: str = "") -> int:
    """Print the rule files a role must read for a change, for `android`, `ios` or `both`."""
    ids = active_rules(ROOT / ".scratch" / Path(workspace).name) if workspace else []
    ids = list(dict.fromkeys((ids or ALWAYS_RULES) + ["TEST-PRACTICES"]))
    paths: list[str] = []
    for name in PLATFORMS if platform == "both" else (platform,):
        code, out = run([sys.executable, "harness/scripts/resolve-rules.py", "--platform", name, *ids], ROOT)
        if code:
            print(out, file=sys.stderr)
            return code
        paths += [p for p in out.splitlines() if p not in paths]
    print("\n".join(paths))
    return 0


def subagent_start(event: dict) -> int:
    """Tell a role to load its change's rules. Hook context is capped at 10,000 characters, far less than
    the rules, and rewriting the Agent call instead makes auto mode refuse the launch."""
    if event.get("agent_type") not in RULE_ROLES:
        return 0
    return emit({"hookSpecificOutput": {"hookEventName": "SubagentStart", "additionalContext": (
        "Required before any other work: run "
        "`python3 harness/scripts/claude_hooks.py role-rules <android|ios|both> <FEATURE_DIR>` from the repository "
        "root, with the platform and the .scratch workspace your brief names (omit FEATURE_DIR if it names none), "
        "then Read every file it lists, in full. Your work is judged against those rules.")}})


SEVERITY = {"allow": 0, "ask": 1, "deny": 2}
SECRETS_REASON = ("{0} is an app secrets file. AGENTS.md: no secrets in source; agents never read or edit "
                  "the untracked secrets config. Ask the user to change it themselves.")


def role_decision(rel: str, event: dict) -> tuple[str, str] | None:
    """Write scope of the harness subagent roles (.claude/agents, .codex/agents), by the caller's agent_type.

    evaluator  review artifacts only: `.scratch/**` and the tracker in `docs/product/product.md`
    planner    planning artifacts: anything except the app trees (`android/`, `ios/`) and `harness/`
    designer   the UI contract, design evidence (`.scratch/**`), and candidate design files (`UX/**`)
    tester     test code and evidence: never app production source, even with an approved plan
    implementer and the main agent: no extra limit (the approval gates above still apply)
    """
    role = str(event.get("agent_type") or "")
    if role == "evaluator" and not (rel.startswith(".scratch/") or rel == "docs/product/product.md"):
        return "deny", (f"The evaluator reviews; it does not change {rel}. It may write only review artifacts "
                        "under .scratch/ and the tracker row in docs/product/product.md. Record the finding instead.")
    if role == "planner" and rel.split("/", 1)[0] in ("android", "ios", "harness"):
        return "deny", (f"The planner does not implement: {rel} is app or harness code. Put the change in the "
                        "implementation plan for the implementer.")
    if role == "designer" and not (rel.startswith(".scratch/") or rel.startswith("UX/")):
        return "deny", (f"The designer writes only the UI contract, design evidence under .scratch/, and "
                        f"candidate design files under UX/, not {rel}. Route spec or plan changes to the main agent.")
    if role == "tester" and any(rel.startswith(src) for src in main_source_dirs().values()):
        return "deny", (f"The tester writes tests and evidence, not production source ({rel}). Report the "
                        "defect for the implementer instead.")
    return None


def edit_decision(rel: str, event: dict) -> tuple[str, str]:
    if SECRET_PATH.search("/" + rel):
        return "deny", SECRETS_REASON.format(rel)
    role = role_decision(rel, event)
    if role:
        return role
    if INSTRUCTION_PATH.match(rel):
        # Attended sessions rely on the AGENTS.md chat approval (the user approves the file list once);
        # only a run nobody watches is blocked, because nobody can approve there.
        if unattended(event):
            return "deny", (f"AGENTS.md: editing instruction file {rel} needs explicit user approval, and "
                            "unattended sessions may not edit instruction files.")
        return "allow", ""
    for platform, src in main_source_dirs().items():
        if rel.startswith(src):
            if approved_workspaces():
                return "allow", ""
            reason = (f"AGENTS.md: {rel} is {platform} production source, but no .scratch workspace has an "
                      "implementation-plan.md or fast/standard intent.md with **Status**: Approved (or a fast "
                      "intent Requested by user).")
            if unattended(event):
                return "deny", reason
            if AGENT == "codex":
                return "deny", reason + " Get the user's approval of the plan or intent first."
            return "ask", reason + " Approve only if you have approved this change."
    return "allow", ""


def pre_edit(event: dict) -> int:
    decisions = [edit_decision(rel, event) for rel in rel_paths(event)]
    if not decisions:
        return 0
    worst = max(SEVERITY[d] for d, _ in decisions)
    if worst == 0:
        return 0
    decision = next(d for d, _ in decisions if SEVERITY[d] == worst)
    reason = "\n".join(dict.fromkeys(r for d, r in decisions if SEVERITY[d] == worst))
    return pre_decision(decision, reason)


def pre_shell(event: dict) -> int:
    """Codex Bash commands that name an app secrets file (Claude Code denies these via settings.json)."""
    tool_input = event.get("tool_input") or {}
    command = tool_input.get("command", "") if isinstance(tool_input, dict) else ""
    if isinstance(command, list):
        command = " ".join(str(c) for c in command)
    m = SECRET_PATH.search(" " + str(command))
    if m:
        return pre_decision("deny", SECRETS_REASON.format(m.group(0).strip(" /'\"=")))
    return 0


# --- post-shell ---------------------------------------------------------------

GATE_SCRIPTS = {"record-stage.py", "check-stage-artifacts.sh"}
READ_ONLY_RECORD_MODES = {"--status", "--check", "--render"}
INTERPRETERS = {"python", "python3", "bash", "sh", "zsh"}
COMMAND_WRAPPERS = {"env", "timeout", "time", "nohup", "exec", "command"}
SHELL_SEPARATORS = re.compile(r"&&|\|\||;|\||\n")
LEADING_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
WORKSPACE_ARG = re.compile(r"(?:^|[\s'\"=])((?:[^\s'\"=]*/)?\.scratch/[^/\s'\";|&)]+)")


def shell_command(event: dict) -> str:
    tool_input = event.get("tool_input") or {}
    command = tool_input.get("command", "") if isinstance(tool_input, dict) else ""
    return " ".join(str(c) for c in command) if isinstance(command, list) else str(command)


def invokes_stage_gate(command: str) -> bool:
    """True only when a command segment runs a stage-gate script as its program.

    A read-only command that merely names the script (grep, sed, cat, git log) must not run every gate.
    """
    for segment in SHELL_SEPARATORS.split(command):
        try:
            tokens = shlex.split(segment)
        except ValueError:
            continue
        while tokens and (LEADING_ASSIGNMENT.match(tokens[0]) or tokens[0] in COMMAND_WRAPPERS
                          or tokens[0].startswith("-") or tokens[0].isdigit()):
            tokens = tokens[1:]
        if not tokens:
            continue
        if any(arg in ("-h", "--help") for arg in tokens[1:]):
            continue  # asking for usage runs no gate
        program = Path(tokens[0]).name
        if program in INTERPRETERS:
            program = Path(next((arg for arg in tokens[1:] if not arg.startswith("-")), "")).name
        if program == "record-stage.py" and any(arg in READ_ONLY_RECORD_MODES for arg in tokens[1:]):
            continue  # reading progress or rendering the table records no stage
        if program in GATE_SCRIPTS:
            return True
    return False


def recorded_workspaces(command: str, event: dict) -> list[Path]:
    """Workspaces the command names, else every active workspace (e.g. it used $FEATURE_DIR)."""
    found: list[Path] = []
    for raw in WORKSPACE_ARG.findall(command):
        path = Path(raw)
        if not path.is_absolute():
            path = Path(event.get("cwd") or ROOT) / path
        path = path.resolve()
        if path.is_dir() and path.parent == (ROOT / ".scratch").resolve() and path not in found:
            found.append(path)
    return found or [ws for _row, ws in progress_workspaces()]


def post_shell(event: dict) -> int:
    command = shell_command(event)
    if not invokes_stage_gate(command) or "run-stage-gate.py" in command:
        return 0
    import stage_gates  # noqa: E402  (lib/ on sys.path)
    sp = stage_progress_module()
    passed, problems = [], []
    for ws in recorded_workspaces(command, event):
        try:
            for stage, scope, platform in stage_gates.due(ws):
                result = stage_gates.run_gate(ws, stage, scope, platform)
                (passed if result.status in ("complete", "reused") else problems).append(f"{sp.ws_rel(ws)}: {result.line()}")
        except sp.ProgressError as exc:
            problems.append(f"{sp.ws_rel(ws)}: stage gate could not run (not a pass): {exc}")
    if problems:
        print("The harness ran the stage gate this receipt triggers, and it did not pass. Fix the findings, "
              "then rerun it with `python3 harness/scripts/run-stage-gate.py <workspace> --stage \"<Stage>\" "
              "--platform <android|ios> [--slice <ID>]`:\n\n" + "\n\n".join(problems + passed), file=sys.stderr)
        return 2
    if passed:
        return emit({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "\n".join(passed)}})
    return 0


# --- post-edit ----------------------------------------------------------------

def syntax_error(rel: str) -> str | None:
    path = ROOT / rel
    if not path.is_file():
        return None
    if rel.endswith(".sh"):
        code, out = run(["bash", "-n", str(path)], ROOT)
        return out if code else None
    if rel.endswith(".py"):
        try:
            compile(path.read_text(encoding="utf-8"), rel, "exec")
        except SyntaxError as exc:
            return f"{rel}:{exc.lineno}: {exc.msg}"
        return None
    if rel.endswith(".json"):
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            return f"{rel}:{exc.lineno}:{exc.colno}: {exc.msg}"
    return None


def app_rule_findings(rel: str) -> tuple[list[str], list[str]]:
    """Run the app's changed-file checkers; keep only lines naming the edited file."""
    findings, infra = [], []
    platform = rel.split("/", 1)[0]
    if platform not in CHECKERS or not rel.endswith((".kt", ".swift")):
        return findings, infra
    app = ROOT / platform
    app_rel = rel.split("/", 1)[1]
    for name in CHECKERS[platform]:
        script = app / f"harness/scripts/check-{name}-rules.sh"
        if not script.is_file():
            infra.append(f"{platform} {name} checker missing: {script.relative_to(ROOT)}")
            continue
        code, out = run(["bash", str(script)], app)
        if code == 0:
            continue
        hits = [ln for ln in out.splitlines() if app_rel in ln or rel in ln]
        if hits:
            findings.extend(f"[{name}] {ln.strip()}" for ln in hits)
        elif code == 124 or ("error:" in out.lower() and "FAIL" not in out):
            infra.append(f"{platform} {name} checker could not run: {out.splitlines()[-1] if out else code}")
    return findings, infra


def progress_feedback(rel: str) -> tuple[str | None, str | None]:
    """(problem, context) after editing a workspace's summary, slices, or receipts."""
    m = PROGRESS_FILE.match(rel)
    if not m or not (ROOT / m.group(1) / "summary.md").is_file():
        return None, None
    sp = stage_progress_module()
    ws = ROOT / m.group(1)
    try:
        text = (ws / "summary.md").read_text(encoding="utf-8")
        stale = sp.START in text and sp.rendered_summary(ws) != text
        line = sp.status_line(ws)
    except sp.ProgressError as exc:
        return f"Stage progress for {m.group(1)} cannot be computed: {exc}", None
    if stale and m.group(2) == "summary.md":
        return (f"{rel}: the Stage Progress table and **Status** line are generated from "
                f"evidence/stage-receipts.jsonl and were changed by hand. Do not edit them: record the stage "
                f"with `python3 harness/scripts/record-stage.py {m.group(1)} --stage \"<Stage>\" ... -- <command>` "
                f"(or --evidence/--na/--blocked), then `--render`."), None
    if stale:
        return None, (f"{m.group(1)}: Stage Progress is out of date after this edit; run "
                      f"`python3 harness/scripts/record-stage.py {m.group(1)} --render`. Now: {line}")
    return None, f"{m.group(1)} progress: {line}"


def post_edit(event: dict) -> int:
    problems, context = [], []
    for rel in rel_paths(event):
        progress_problem, progress_context = progress_feedback(rel)
        if progress_problem:
            problems.append(progress_problem)
        err = syntax_error(rel)
        if err:
            problems.append(f"Syntax error after editing {rel}:\n{err}")
        findings, infra = app_rule_findings(rel)
        if findings:
            problems.append(f"Source-rule violations in {rel} (fix before continuing):\n" + "\n".join(findings[:40]))
        if infra:
            context.append("Source-rule checkers did not run (not a pass):\n" + "\n".join(infra))
        if progress_context:
            context.append(progress_context)
    if problems:
        print("\n\n".join(problems), file=sys.stderr)
        return 2
    if context:
        return emit({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "\n".join(context)}})
    return 0


# --- stop ---------------------------------------------------------------------

def dirty_paths() -> list[str]:
    paths = []
    for repo, prefix in ((ROOT, ""), (ROOT / "android", "android/"), (ROOT / "ios", "ios/"),
                         (ROOT / "harness-core", "harness-core/")):
        if not (repo / ".git").exists():
            continue
        code, out = run(["git", "status", "--porcelain", "--ignore-submodules=all"], repo, timeout=20)
        if code == 0:
            paths += [prefix + ln[3:] for ln in out.splitlines() if ln.strip()]
    return paths


def gate_failures() -> list[str]:
    failures = []
    code, out = run(["bash", "harness/scripts/check-feature-lifecycle.sh"], ROOT)
    if code:
        failures.append(f"check-feature-lifecycle.sh: {out}")
    for row in tracker_rows():
        ws = ROOT / row["workspace"]
        if row["status"] in ACTIVE_STATUSES and (ws / "implementation-plan.md").is_file():
            code, out = run([sys.executable, "harness/scripts/check-spec-plan-consistency.py", row["workspace"]], ROOT)
            if code:
                failures.append(f"approved artifacts for '{row['id']}' no longer match their recorded "
                                f"SHA-256 or plan (re-approval needed):\n{out}")
    failures += standard_record_failures()
    sp = stage_progress_module()
    for row, ws in progress_workspaces():
        try:
            problems = sp.check(ws)
        except sp.ProgressError as exc:
            problems = [str(exc)]
        if problems:
            failures.append(f"stage progress for '{row['id']}' ({row['workspace']}):\n" + "\n".join(problems))
    code, out = run(["git", "diff", "--check"], ROOT, timeout=20)
    if code:
        failures.append(f"git diff --check:\n{out}")
    return failures


STANDARD_MODE = re.compile(r"^\*\*Mode\*\*:\s*standard\s*$", re.M)
PLATFORMS_LINE = re.compile(r"^\*\*Platforms\*\*:\s*(.*)$", re.M)


def standard_record_failures() -> list[str]:
    """Standard-mode rows have no plan hash or stage receipts; their gate is check-quick-change.sh on
    intent.md, per listed platform: the record while the row is active, --complete once it is Complete."""
    failures = []
    for row in tracker_rows():
        complete = row["status"] == "Complete"
        intent = ROOT / row["workspace"] / "intent.md"
        if not (complete or row["status"] in ACTIVE_STATUSES) or not intent.is_file():
            continue
        text = intent.read_text(encoding="utf-8", errors="replace")
        if not STANDARD_MODE.search(text):
            continue
        m = PLATFORMS_LINE.search(text)
        listed = m.group(1).lower() if m else ""
        platforms = [p for p in ("android", "ios") if p in listed] or ["android"]  # gate reports a missing line
        for platform in platforms:
            cmd = ["bash", "harness/scripts/check-quick-change.sh", "--platform", platform, row["workspace"]]
            code, out = run(cmd + (["--complete"] if complete else []), ROOT)
            if code:
                failures.append(f"standard record for '{row['id']}' ({platform}"
                                f"{', --complete' if complete else ''}) fails check-quick-change.sh:\n{out}")
    return failures


def stop(event: dict) -> int:
    if event.get("stop_hook_active"):
        return 0  # already continuing because of this hook; never re-enter
    if not dirty_paths():
        return 0  # read-only session: nothing to verify
    failures = gate_failures()
    if not failures:
        return 0
    counter = Path(tempfile.gettempdir()) / f"claude-harness-stop-{event.get('session_id', 'unknown')}.count"
    blocks = int(counter.read_text()) if counter.is_file() else 0
    if blocks >= MAX_STOP_BLOCKS:
        return emit({"systemMessage": f"Harness gates still failing after {blocks} attempts; stopping. "
                                      "Report these failures to the user:\n" + "\n".join(failures)})
    counter.write_text(str(blocks + 1))
    return emit({"decision": "block", "reason": (
        f"Harness completion check failed (attempt {blocks + 1}/{MAX_STOP_BLOCKS}). Fix these, or if they "
        "cannot be fixed in scope, tell the user what is failing and why:\n" + "\n".join(failures))})


# --- session-start ------------------------------------------------------------

def app_checkouts() -> str | None:
    """One status line for the app submodules; a new git worktree leaves them empty."""
    gitmodules = ROOT / ".gitmodules"
    if not gitmodules.is_file():
        return None
    paths = re.findall(r"^\s*path\s*=\s*(\S+)\s*$", gitmodules.read_text(), re.M)
    parts, missing = [], []
    for path in paths:
        if (ROOT / path / ".git").exists():
            parts.append(f"{path} ok")
        else:
            parts.append(f"{path} NOT CHECKED OUT")
            missing.append(path)
    line = "App checkouts: " + (" · ".join(parts) or "none")
    if missing:
        line += (" — app rules, builds and gates cannot run there; run `bash harness/scripts/setup-worktree.sh "
                 f"--feature <id> --platform {missing[0] if len(missing) == 1 else 'both'}`")
    return line


def session_start(_event: dict) -> int:
    lines = ["<harness_status>"]
    code, branch = run(["git", "branch", "--show-current"], ROOT, timeout=10)
    dirty = dirty_paths()
    lines.append(f"Branch: {branch or '(detached)'} · uncommitted paths: {len(dirty)}")
    checkouts = app_checkouts()
    if checkouts:
        lines.append(checkouts)
    code, out = run(["bash", "harness/scripts/check-feature-lifecycle.sh"], ROOT)
    lines.append("Lifecycle tracker: " + ("valid" if code == 0 else f"INVALID — {out}"))
    for row in tracker_rows():
        ws = ROOT / row["workspace"]
        present = [n for n in ("intent.md", "design.md", "specs", "UI_contract.md", "implementation-plan.md",
                               "test-plan.md", "tasks.md", "feature_list.json", "summary.md") if (ws / n).exists()]
        line = f"- {row['id']} [{row['status']}] {row['workspace']} · has: {', '.join(present) or 'nothing'}"
        plan_status = status_of(ws / "implementation-plan.md")
        if plan_status:
            line += f" · plan: {plan_status}"
            if row["status"] in ACTIVE_STATUSES:
                ok, _ = run([sys.executable, "harness/scripts/check-spec-plan-consistency.py", row["workspace"]], ROOT)
                line += " · approvals: " + ("consistent" if ok == 0 else "DRIFTED (re-approval needed)")
        if (ws / "summary.md").is_file():
            sp = stage_progress_module()
            try:
                line += "\n  " + sp.status_line(ws)
            except sp.ProgressError as exc:
                line += f"\n  stage progress unavailable: {exc}"
        lines.append(line)
    authorized = approved_workspaces()
    lines.append("Workspaces authorizing app source edits: " + (", ".join(authorized) or "none"))
    lines.append("Enforced by hooks: instruction-file edits and unapproved source edits prompt the user; "
                 "edits are syntax/rule-checked; stage progress is generated from gate receipts (record-stage.py); "
                 "stopping with a dirty tree runs the lifecycle, approval and stage-progress gates.")
    lines.append("</harness_status>")
    print("\n".join(lines))
    return 0


EVENTS = {"pre-edit": pre_edit, "pre-shell": pre_shell, "subagent-start": subagent_start, "post-shell": post_shell, "post-edit": post_edit, "stop": stop,
          "session-start": session_start}

if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 3 and args[1] == "--agent" and args[2] in ("claude", "codex"):
        AGENT = args[2]
        args = args[:1]
    if len(args) in (2, 3) and args[0] == "role-rules" and args[1] in ("android", "ios", "both"):
        sys.exit(role_rules(*args[1:]))
    if len(args) != 1 or args[0] not in EVENTS:
        print(f"usage: {Path(__file__).name} <{'|'.join(EVENTS)}> [--agent claude|codex]", file=sys.stderr)
        sys.exit(64)
    sys.exit(EVENTS[args[0]](read_event()))
