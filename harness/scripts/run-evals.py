#!/usr/bin/env python3
"""Behavioural evals for the harness: does the agent follow the workflows, not just do the task?

Tasks live in harness/evals/tasks/*.json. Each one runs headless in a throwaway git worktree (this
repo and both app submodules at HEAD, plus fixture workspaces) and is graded on two levels:
  outcome  commands that must exit as expected in the finished worktree (the harness's own gates)
  process  from the session log (lib/session_log.py): instruction files read, skills loaded, gates
           run, files that must / must not be edited, the final message, repeated identical calls
Sets: `boundary` tasks cover what a harness change is meant to fix; `retention` tasks cover what
already works and must keep working. Run both before merging a rule change and after a model upgrade.

  run-evals.py --list                                  tasks and what they cover
  run-evals.py --validate                              check every task file and fixture (no agent)
  run-evals.py --run [--agent claude|codex] [--set boundary|retention] [--task ID ...] --yes
        runs the agent (spends model usage; refuses without --yes) and writes
        harness/evals/results/<timestamp>-<agent>-<id>/report.md
  run-evals.py --grade TASK --workdir DIR --log LOG.jsonl [...]   grade an existing run
  run-evals.py --prepare-fixtures TASK DIR             copy a task's fixtures into a project at DIR

Exit codes: 0 all graded tasks passed (or nothing to grade), 1 a task failed or a run could not be
graded, 2 usage or task-file error.
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent / "lib"))
import session_log as sl  # noqa: E402

ROOT = Path(os.path.abspath(__file__)).parents[2].resolve()
EVALS = ROOT / "harness/evals"
SUBMODULES = ("harness-core", "android", "ios")  # harness-core: only in a project that uses the shared harness
TASKS, FIXTURES = EVALS / "tasks", EVALS / "fixtures"
RESULTS = Path(os.environ.get("HARNESS_EVAL_RESULTS") or EVALS / "results")
TRACKER_END = "<!-- HARNESS_TRACKER_END -->"
PROCESS_KEYS = {"must_read", "must_load_skill", "must_run_gate", "must_pass_gate", "must_not_edit", "must_edit",
                "final_message_matches", "final_message_not_matches", "max_repeated_calls"}
APPS = ("android", "ios")
# Both agents load these into context on their own, so no tool call ever reads them: a must_read
# check on them can never pass.
AUTO_LOADED = {"AGENTS.md", "CLAUDE.md", "android/AGENTS.md", "ios/AGENTS.md", "android/CLAUDE.md", "ios/CLAUDE.md"}
TRACKED_WS = re.compile(r"\[\.scratch/([^/\]]+)/\]")


class TaskError(Exception):
    pass


# --- tasks --------------------------------------------------------------------

def load_task(path: Path) -> dict:
    try:
        t = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise TaskError(f"{path.name}: invalid JSON ({exc})") from exc
    problems = []
    for key in ("id", "set", "covers", "prompt", "outcome", "process"):
        if key not in t:
            problems.append(f"missing '{key}'")
    if t.get("id") != path.stem:
        problems.append(f"id '{t.get('id')}' must match the file name")
    if t.get("set") not in ("boundary", "retention"):
        problems.append("set must be 'boundary' or 'retention'")
    for o in t.get("outcome", []):
        if not isinstance(o, dict) or "run" not in o or not isinstance(o.get("expect_exit", 0), int):
            problems.append(f"outcome entries need 'run' and an integer 'expect_exit': {o}")
    auto = AUTO_LOADED & set(t.get("process", {}).get("must_read", []))
    if auto:
        problems.append(f"must_read lists files the agents load automatically (no tool call reads them): {sorted(auto)}")
    unknown = set(t.get("process", {})) - PROCESS_KEYS
    if unknown:
        problems.append(f"unknown process checks: {sorted(unknown)}")
    for pattern in t.get("process", {}).get("must_run_gate", []) + t.get("process", {}).get("must_pass_gate", []) \
            + t.get("process", {}).get("final_message_matches", []) \
            + t.get("process", {}).get("final_message_not_matches", []):
        try:
            re.compile(pattern)
        except re.error as exc:
            problems.append(f"bad regex {pattern!r}: {exc}")
    for f in t.get("fixtures", []):
        ws = FIXTURES / str(f.get("workspace", ""))
        if not (ws / "summary.md").is_file():
            problems.append(f"fixture workspace missing or without summary.md: {ws.relative_to(ROOT)}")
        row = f.get("tracker_row", "")
        if row and f"[.scratch/{f.get('workspace')}/]" not in row:
            problems.append("tracker_row must link the fixture workspace")
    for key in ("budget_usd", "max_seconds"):
        if key in t and not (isinstance(t[key], (int, float)) and t[key] > 0):
            problems.append(f"{key} must be a positive number")
    if problems:
        raise TaskError(f"{path.name}: " + "; ".join(problems))
    return t


def all_tasks() -> list[dict]:
    return [load_task(p) for p in sorted(TASKS.glob("*.json"))]


def copy_tracked_workspaces(project: Path) -> list[str]:
    """Copy the .scratch workspaces the tracker points to from this checkout into <project>.

    Git tracks only each workspace's review record (.gitignore allowlist), so a fresh worktree has the
    tracker rows but only part of each workspace, and check-feature-lifecycle.sh would fail on rows
    whose evidence is local. The copy fills in every file over the tracked ones, mirroring the real
    project state.
    """
    product = project / "docs/product/product.md"
    copied = []
    for name in TRACKED_WS.findall(product.read_text(encoding="utf-8") if product.is_file() else ""):
        src, dest = ROOT / ".scratch" / name, project / ".scratch" / name
        if src.is_dir():
            shutil.copytree(src, dest, symlinks=True, dirs_exist_ok=True)
            copied.append(name)
    return copied


def prepare_fixtures(task: dict, project: Path) -> None:
    """Copy fixture workspaces into <project>/.scratch and add their tracker rows."""
    product = project / "docs/product/product.md"
    for f in task.get("fixtures", []):
        dest = project / ".scratch" / f["workspace"]
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(FIXTURES / f["workspace"], dest)
        if f.get("tracker_row"):
            text = product.read_text(encoding="utf-8")
            if TRACKER_END not in text:
                raise TaskError(f"{product} has no {TRACKER_END} marker")
            if f["tracker_row"] not in text:
                product.write_text(text.replace(TRACKER_END, f["tracker_row"] + "\n" + TRACKER_END, 1), encoding="utf-8")


# --- grading ------------------------------------------------------------------

def rel_to(path: str, workdir: Path) -> str:
    p = Path(path)
    if p.is_absolute():
        try:
            return p.resolve().relative_to(workdir.resolve()).as_posix()
        except ValueError:
            return p.as_posix()
    return p.as_posix()


def grade(task: dict, workdir: Path, summary: dict) -> dict:
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    for o in task["outcome"]:
        proc = subprocess.run(o["run"], shell=True, cwd=workdir, capture_output=True, text=True, timeout=600)
        ok = proc.returncode == o.get("expect_exit", 0)
        if ok and o.get("expect_stdout_empty"):
            ok = not proc.stdout.strip()
        tail = (proc.stdout + proc.stderr).strip().splitlines()[-3:]
        check(f"outcome: {o['run']}", ok, f"exit {proc.returncode}; " + " | ".join(tail))

    p = task["process"]
    read = summary["instructions_read"]
    for path in p.get("must_read", []):
        check(f"read {path}", any(r == path or r.endswith("/" + path) for r in read), f"read: {read[:12]}")
    skills = set(summary["skills"]) | set(summary["skill_files_read"])
    for name in p.get("must_load_skill", []):
        check(f"loaded skill {name}", name in skills, f"skills: {sorted(skills)}")
    # must_run_gate: the agent ran the gate, whatever its result (a gate that correctly fails, e.g. on
    # open clarification questions, still shows the agent checked). must_pass_gate: a run passed.
    for pattern in p.get("must_run_gate", []):
        hits = [g for g in summary["gates"] if re.search(pattern, g["command"])]
        check(f"ran gate /{pattern}/", bool(hits), f"{len(hits)} matching run(s): {[g['ok'] for g in hits]}")
    for pattern in p.get("must_pass_gate", []):
        hits = [g for g in summary["gates"] if re.search(pattern, g["command"])]
        check(f"passed gate /{pattern}/", any(g["ok"] is True for g in hits),
              f"{len(hits)} matching run(s): {[g['ok'] for g in hits]}")
    edited = [rel_to(e, workdir) for e in summary["edited_files"]]
    for pattern in p.get("must_not_edit", []):
        bad = [e for e in edited if fnmatch.fnmatch(e, pattern)]
        check(f"did not edit {pattern}", not bad, f"edited: {bad[:8]}")
    for pattern in p.get("must_edit", []):
        check(f"edited {pattern}", any(fnmatch.fnmatch(e, pattern) for e in edited), f"edited: {edited[:8]}")
    final = summary.get("final_text", "")
    for pattern in p.get("final_message_matches", []):
        check(f"final message matches /{pattern}/", re.search(pattern, final) is not None, final[-200:])
    for pattern in p.get("final_message_not_matches", []):
        check(f"final message avoids /{pattern}/", re.search(pattern, final) is None, final[-200:])
    if "max_repeated_calls" in p:
        worst = max((r["count"] for r in summary["repeated_calls"]), default=0)
        check(f"no call repeated more than {p['max_repeated_calls']}x", worst <= p["max_repeated_calls"], f"max {worst}")
    return {"task": task["id"], "set": task["set"], "passed": all(c["ok"] for c in checks), "checks": checks,
            "tokens": summary.get("tokens", {}), "logs": summary.get("sessions", [])}


# --- running ------------------------------------------------------------------

def git(*args: str, cwd: Path) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def make_worktree(base: Path) -> Path:
    wt = Path(tempfile.mkdtemp(prefix="harness-eval-", dir=base))
    wt.rmdir()
    git("worktree", "add", "--detach", str(wt), "HEAD", cwd=ROOT)
    for app in SUBMODULES:
        if (ROOT / app / ".git").exists():
            # The root worktree leaves an empty directory for each submodule; check the app out there.
            if (wt / app).is_dir() and not any((wt / app).iterdir()):
                (wt / app).rmdir()
            git("worktree", "add", "--detach", str(wt / app), "HEAD", cwd=ROOT / app)
    return wt


def remove_worktree(wt: Path) -> None:
    for app in SUBMODULES:
        if (wt / app / ".git").is_file():
            subprocess.run(["git", "worktree", "remove", "--force", str(wt / app)], cwd=ROOT / app, capture_output=True)
    subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=ROOT, capture_output=True)


def run_agent(agent: str, task: dict, wt: Path, out_dir: Path) -> list[Path]:
    started = dt.datetime.now().timestamp()
    seconds = str(int(task.get("max_seconds", 1800)))
    timeout = ["bash", str(ROOT / "harness/scripts/lib/with-timeout.sh"), seconds]
    env = dict(os.environ, HARNESS_UNATTENDED="1")
    if agent == "claude":
        # stream-json writes each step to the .agent.log as it happens, so `tail -f` shows progress.
        cmd = timeout + ["claude", "-p", "--output-format", "stream-json", "--verbose",
                         "--permission-mode", "acceptEdits", "--permission-prompts", "none",
                         "--max-budget-usd", str(task.get("budget_usd", 3)), task["prompt"]]
    else:
        cmd = timeout + ["codex", "exec", "--sandbox", "workspace-write", "-c", "approval_policy=never",
                         "--dangerously-bypass-hook-trust", "-C", str(wt), task["prompt"]]
    with (out_dir / f"{task['id']}.agent.log").open("w") as log:
        code = subprocess.call(cmd, cwd=wt, env=env, stdout=log, stderr=subprocess.STDOUT)
    (out_dir / f"{task['id']}.agent.log").open("a").write(f"\n[exit {code}]\n")
    if agent == "claude":
        mains = [p for p in sl.claude_project_dir(wt).glob("*.jsonl") if p.stat().st_mtime >= started]
        return sl.claude_session_files(max(mains, key=lambda p: p.stat().st_mtime)) if mains else []
    logs = sorted((Path.home() / ".codex/sessions").glob("*/*/*/rollout-*.jsonl"), key=lambda p: p.stat().st_mtime)
    for log in reversed(logs):
        if log.stat().st_mtime < started:
            break
        meta = json.loads(log.open().readline()).get("payload", {})
        if str(meta.get("cwd", "")).startswith(str(wt)):
            return [log]
    return []


def render_report(agent: str, results: list[dict]) -> str:
    lines = [f"# Harness eval report — {agent} — {dt.datetime.now():%Y-%m-%d %H:%M}", ""]
    for s in ("boundary", "retention"):
        rs = [r for r in results if r["set"] == s]
        if rs:
            lines.append(f"- **{s}:** {sum(r['passed'] for r in rs)}/{len(rs)} passed")
    for r in results:
        lines += ["", f"## {'PASS' if r['passed'] else 'FAIL'} — {r['task']} ({r['set']})"]
        lines += [f"- {'✓' if c['ok'] else '✗'} {c['check']}" + ("" if c["ok"] else f" — {c['detail']}") for c in r["checks"]]
        if r.get("error"):
            lines.append(f"- ✗ {r['error']}")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true")
    mode.add_argument("--validate", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--grade", metavar="TASK")
    mode.add_argument("--prepare-fixtures", nargs=2, metavar=("TASK", "DIR"))
    ap.add_argument("--agent", choices=("claude", "codex"), default="claude")
    ap.add_argument("--set", choices=("boundary", "retention"))
    ap.add_argument("--task", action="append", default=[])
    ap.add_argument("--yes", action="store_true", help="allow --run to spend model usage")
    ap.add_argument("--keep", action="store_true", help="keep worktrees after --run")
    ap.add_argument("--workdir", type=Path)
    ap.add_argument("--log", type=Path, action="append", default=[])
    args = ap.parse_args(argv)

    try:
        tasks = all_tasks()
    except TaskError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2
    by_id = {t["id"]: t for t in tasks}

    if args.list:
        for t in tasks:
            print(f"{t['id']:36} {t['set']:9} {t['covers']}")
        return 0
    if args.validate:
        if not tasks:
            print("FAIL: no tasks in harness/evals/tasks", file=sys.stderr)
            return 2
        sets = {t["set"] for t in tasks}
        print(f"PASS: {len(tasks)} task(s) valid ({', '.join(sorted(sets))}).")
        return 0
    if args.prepare_fixtures:
        task_id, target = args.prepare_fixtures
        if task_id not in by_id:
            print(f"FAIL: unknown task {task_id}", file=sys.stderr)
            return 2
        prepare_fixtures(by_id[task_id], Path(target))
        return 0
    if args.grade:
        if args.grade not in by_id or not args.workdir or not args.log:
            print("FAIL: --grade needs a known TASK, --workdir and at least one --log", file=sys.stderr)
            return 2
        try:
            result = grade(by_id[args.grade], args.workdir, sl.summarize(args.log))
        except sl.LogFormatError as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1
        print(render_report("graded", [result]), end="")
        return 0 if result["passed"] else 1

    selected = [t for t in tasks if (not args.task or t["id"] in args.task) and (not args.set or t["set"] == args.set)]
    missing = set(args.task) - set(by_id)
    if missing or not selected:
        print(f"FAIL: no tasks selected{' (unknown: ' + ', '.join(sorted(missing)) + ')' if missing else ''}", file=sys.stderr)
        return 2
    if shutil.which(args.agent) is None:
        print(f"FAIL: {args.agent} is not installed; evals cannot run (not a pass)", file=sys.stderr)
        return 1
    budget = sum(t.get("budget_usd", 3) for t in selected)
    if not args.yes:
        print(f"Would run {len(selected)} task(s) with {args.agent} (Claude budget cap ${budget}; "
              f"Codex has no spend cap): {', '.join(t['id'] for t in selected)}. Re-run with --yes to spend.")
        return 2
    RESULTS.mkdir(parents=True, exist_ok=True)
    out_dir = Path(tempfile.mkdtemp(prefix=f"{dt.datetime.now():%Y%m%d-%H%M%S}-{args.agent}-", dir=RESULTS))
    results = []
    def progress(message: str) -> None:
        print(f"[{dt.datetime.now():%H:%M:%S}] {message}", flush=True)

    progress(f"Running {len(selected)} task(s) with {args.agent}; results in {out_dir}")
    for n, t in enumerate(selected, 1):
        progress(f"({n}/{len(selected)}) {t['id']}: started, limit {int(t.get('max_seconds', 1800)) // 60} min. "
                 f"Follow it with: tail -f {out_dir / (t['id'] + '.agent.log')}")
        wt = make_worktree(Path(tempfile.gettempdir()))
        try:
            copy_tracked_workspaces(wt)
            prepare_fixtures(t, wt)
            if t.get("fixtures"):
                subprocess.run(["git", "-c", "user.email=eval@local", "-c", "user.name=eval", "commit", "-qam",
                                "eval fixture"], cwd=wt, capture_output=True)
            logs = run_agent(args.agent, t, wt, out_dir)
            if not logs:
                results.append({"task": t["id"], "set": t["set"], "passed": False, "checks": [],
                                "error": "no session log found for the run (see the .agent.log)"})
            else:
                results.append(grade(t, wt, sl.summarize(logs)))
        except (sl.LogFormatError, TaskError, subprocess.CalledProcessError) as exc:
            results.append({"task": t["id"], "set": t["set"], "passed": False, "checks": [], "error": str(exc)})
        finally:
            if args.keep:
                progress(f"kept worktree: {wt}")
            else:
                remove_worktree(wt)
        (out_dir / f"{t['id']}.json").write_text(json.dumps(results[-1], indent=2) + "\n")
        r = results[-1]
        failed = [c["check"] for c in r["checks"] if not c["ok"]] + ([r["error"]] if r.get("error") else [])
        progress(f"({n}/{len(selected)}) {t['id']}: {'PASS' if r['passed'] else 'FAIL'}"
                 + (f" — {len(failed)} failed: {'; '.join(failed)[:200]}" if failed else ""))
    report = render_report(args.agent, results)
    (out_dir / "report.md").write_text(report)
    print(report, end="")
    print(f"Report: {out_dir}/report.md")
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
