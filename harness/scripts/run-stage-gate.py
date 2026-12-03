#!/usr/bin/env python3
"""Run a fixed stage gate (Verify Baseline or Code Quality Fix) and record its receipt, in one call.

  run-stage-gate.py <workspace> --stage "Code Quality Fix"|"Verify Baseline" --platform android|ios [--slice <ID>]
  run-stage-gate.py <workspace> --due      run every gate the newest receipts trigger (what the hook runs)

Prints one line per gate; on failure, the failing commands with the tail of their output, and the
full log path under <workspace>/evidence/stage-gates/. Commands and reuse rules: lib/stage_gates.py.
Exit codes: 0 pass (or nothing due), 1 a gate failed or is blocked, 2 usage error.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import stage_gates as sg  # noqa: E402
import stage_progress as sp  # noqa: E402


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("workspace")
    ap.add_argument("--stage", choices=sg.GATED)
    ap.add_argument("--platform", choices=sg.PLATFORMS)
    ap.add_argument("--slice")
    ap.add_argument("--due", action="store_true")
    args = ap.parse_args(argv)
    ws = Path(args.workspace).resolve()
    if not ws.is_dir() or ws.parent.name != ".scratch":
        print(f"FAIL: {args.workspace} is not a .scratch/<YYYY-MM-DD>-<feature-id> workspace", file=sys.stderr)
        return 2
    if args.due == bool(args.stage or args.platform or args.slice):
        print("FAIL: give --due, or --stage with --platform (and --slice for a slice)", file=sys.stderr)
        return 2
    try:
        if args.due:
            gates = sg.due(ws)
        elif not (args.stage and args.platform):
            print("FAIL: --stage and --platform are both required", file=sys.stderr)
            return 2
        else:
            gates = [(args.stage, args.slice or sp.FEATURE_SCOPE, args.platform)]
        if not gates:
            print("No stage gate due.")
            return 0
        results = [sg.run_gate(ws, stage, scope, platform) for stage, scope, platform in gates]
    except sp.ProgressError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    for r in results:
        print(r.line())
    return 1 if any(r.status in ("failed", "blocked") for r in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
