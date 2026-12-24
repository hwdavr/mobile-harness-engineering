#!/usr/bin/env python3
"""Record a workflow stage and regenerate the workspace's Stage Progress table.

The Stage Progress table in `<workspace>/summary.md` is generated from
`<workspace>/evidence/stage-receipts.jsonl` (see harness/scripts/lib/stage_progress.py). Stage gates
(`check-stage-artifacts.sh`) record themselves when they pass; use this script for every other stage.

Record:
  record-stage.py <workspace> --stage <Stage> [--slice <ID> | --fix] [--platform android|ios] [--note <text>] -- <command...>
      runs the command; records the stage only when it exits 0; exits with the command's status.
      Its combined output is also written to one fixed log per stage, scope, and platform,
      evidence/logs/<scope>/<stage>[.<platform>].log, which a rerun overwrites; the receipts
      keep the history.
  record-stage.py <workspace> --stage <Stage> ... --evidence <path>     existing artifact proves the stage
  record-stage.py <workspace> --stage <Stage> ... --na "<reason>"       stage does not apply
  record-stage.py <workspace> --stage <Stage> ... --blocked "<reason>"  stage cannot pass (missing device, runtime…)

Inspect:
  record-stage.py <workspace> --render                 regenerate the table and Status line in summary.md
  record-stage.py <workspace> --check [--require-complete [--through <Stage>]] [--slice <ID> | --fix]
      exit 1 when the table differs from the receipts, a stage is open while a later one is done,
      or (with --require-complete) any stage in scope is not Complete / N/A
  record-stage.py <workspace> --status                 one-line progress
  record-stage.py <workspace> --import-legacy          convert a hand-written table into legacy receipts

<workspace> is `.scratch/<YYYY-MM-DD>-<feature-id>` (relative to the current directory or absolute).
Exit codes: 0 ok, 1 check failed / command failed, 2 usage error.
"""

from __future__ import annotations

import os
import argparse
import re
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent / "lib"))
import stage_progress as sp  # noqa: E402


def stage_log(ws: Path, scope: str, stage: str, platform: str) -> Path:
    """The one output file of a stage for this scope and platform (overwritten on rerun)."""
    slug = re.sub(r"[^a-z0-9]+", "-", stage.lower()).strip("-")
    return ws / "evidence" / "logs" / scope / f"{slug}{'.' + platform if platform else ''}.log"


def run_logged(command: list[str], log: Path) -> int:
    """Run the command, streaming its combined output to the terminal and to `log`."""
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except OSError as exc:
        log.write_text(f"{exc}\n", encoding="utf-8")
        print(f"FAIL: cannot run {shlex.join(command)}: {exc}", file=sys.stderr)
        return 127
    with log.open("wb") as fh:
        assert proc.stdout is not None
        for chunk in iter(lambda: proc.stdout.read1(65536), b""):
            sys.stdout.buffer.write(chunk)
            sys.stdout.buffer.flush()
            fh.write(chunk)
    return proc.wait()


def main(argv: list[str]) -> int:
    command: list[str] = []
    if "--" in argv:
        i = argv.index("--")
        argv, command = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("workspace")
    ap.add_argument("--stage")
    scope = ap.add_mutually_exclusive_group()
    scope.add_argument("--slice")
    scope.add_argument("--fix", action="store_true")
    ap.add_argument("--platform", choices=("android", "ios"), default="")
    ap.add_argument("--note", default="")
    outcome = ap.add_mutually_exclusive_group()
    outcome.add_argument("--evidence")
    outcome.add_argument("--na")
    outcome.add_argument("--blocked")
    ap.add_argument("--source", default="record", choices=("record", "gate"), help=argparse.SUPPRESS)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--render", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--status", action="store_true")
    mode.add_argument("--import-legacy", action="store_true")
    ap.add_argument("--require-complete", action="store_true")
    ap.add_argument("--through", help="with --require-complete: only stages up to and including this one")
    args = ap.parse_args(argv)

    ws = Path(args.workspace).resolve()
    if not ws.is_dir() or ws.parent.name != ".scratch":
        print(f"FAIL: {args.workspace} is not a .scratch/<YYYY-MM-DD>-<feature-id> workspace", file=sys.stderr)
        return 2
    scope_name = sp.FIX_SCOPE if args.fix else (args.slice or None)

    try:
        if args.render:
            changed = sp.render(ws)
            print(f"{'Updated' if changed else 'Unchanged'}: {sp.summary_path(ws)} · {sp.status_line(ws)}")
            return 0
        if args.check:
            problems = sp.check(ws, require_complete=args.require_complete, scope=scope_name, through=args.through)
            for p in problems:
                print(f"FAIL: {p}", file=sys.stderr)
            if not problems:
                print(f"PASS: stage progress matches receipts · {sp.status_line(ws)}")
            return 1 if problems else 0
        if args.status:
            print(sp.status_line(ws))
            return 0
        if args.import_legacy:
            imported = sp.import_legacy(ws)
            sp.render(ws)
            print(f"Imported {len(imported)} legacy stage(s): {', '.join(imported) or 'none'}")
            return 0

        if not args.stage:
            print("FAIL: --stage is required to record (or use --render/--check/--status)", file=sys.stderr)
            return 2
        known = sp.all_profile_stages()
        if args.stage not in known:
            print(f"FAIL: unknown stage '{args.stage}'. Stages: {', '.join(sorted(known))}", file=sys.stderr)
            return 2
        given = [x for x in (command, args.evidence, args.na, args.blocked) if x]
        if len(given) != 1:
            print("FAIL: give exactly one of: -- <command>, --evidence <path>, --na <reason>, --blocked <reason>",
                  file=sys.stderr)
            return 2
        kw = dict(scope=scope_name or sp.FEATURE_SCOPE, platform=args.platform, source=args.source)
        if command:
            log = stage_log(ws, kw["scope"], args.stage, args.platform)
            code = run_logged(command, log)
            if code != 0:
                print(f"NOT RECORDED: '{args.stage}' — command exited {code} (output: {log})", file=sys.stderr)
                return code
            sp.append_receipt(ws, args.stage, "complete", command=shlex.join(command), note=args.note,
                              evidence=log.relative_to(ws).as_posix(), **kw)
        elif args.evidence:
            ev = Path(args.evidence)
            candidates = [ev] if ev.is_absolute() else [Path.cwd() / ev, ws / ev]
            if not any(c.exists() for c in candidates):
                print(f"FAIL: evidence path not found: {args.evidence}", file=sys.stderr)
                return 1
            sp.append_receipt(ws, args.stage, "complete", evidence=args.evidence, note=args.note, **kw)
        elif args.na:
            sp.append_receipt(ws, args.stage, "na", note=args.na, **kw)
        else:
            sp.append_receipt(ws, args.stage, "blocked", note=args.blocked, **kw)
        if sp.summary_path(ws).is_file():
            sp.render(ws)
        print(f"Recorded '{args.stage}'{' [' + scope_name + ']' if scope_name else ''}"
              f"{' (' + args.platform + ')' if args.platform else ''} · {sp.status_line(ws)}")
        return 0
    except sp.ProgressError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
