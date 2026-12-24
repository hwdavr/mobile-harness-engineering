#!/usr/bin/env python3
"""Run a fixed stage gate (Verify Baseline, Implement, or Code Quality Fix) and record its receipt, in one call.

  run-stage-gate.py <workspace> --stage "Code Quality Fix"|"Verify Baseline"|Implement --platform android|ios [--slice <ID>]
  run-stage-gate.py <workspace> --due      run every gate the newest receipts trigger (what the hook runs)

--stage Implement builds, lints, and runs the source rules and the new-clone check (--jscpd-exceptions
applies). With --no-record it checks without a receipt: run it on new test code before device tests.

With --stage 'Code Quality Fix': --jscpd-report adds the advisory duplication report, and --jscpd-gate
fails the run when the app gained clones since the app commit of the scope's Verify Baseline
receipt (or --jscpd-base REF).

Prints one line per gate; on failure, the failing commands with the tail of their output, and the
full log path under <workspace>/evidence/stage-gates/. Commands and reuse rules: lib/stage_gates.py.
Exit codes: 0 pass (or nothing due), 1 a gate failed or is blocked, 2 usage error.
"""

from __future__ import annotations

import os
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent / "lib"))
import stage_gates as sg  # noqa: E402
import stage_progress as sp  # noqa: E402
import duplication  # noqa: E402


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("workspace")
    ap.add_argument("--stage", choices=sg.GATED)
    ap.add_argument("--platform", choices=sg.PLATFORMS)
    ap.add_argument("--slice")
    ap.add_argument("--due", action="store_true")
    ap.add_argument("--jscpd-report", action="store_true", help="Report duplicate code with local jscpd")
    ap.add_argument("--jscpd-gate", action="store_true", help="Fail on clones added since the Verify Baseline commit")
    ap.add_argument("--jscpd-base", metavar="REF", help="App commit to compare with instead of the Verify Baseline one")
    ap.add_argument("--jscpd-exceptions", metavar="JSON", help="approved report-bound exceptions for --jscpd-gate")
    ap.add_argument("--no-record", action="store_true", help="Implement only: run the checks, write no receipt")
    args = ap.parse_args(argv)
    implement = args.stage == sg.IMPLEMENT and not args.due
    if args.no_record and not implement:
        ap.error("--no-record goes with --stage Implement")
    if (args.jscpd_report or args.jscpd_gate) and (args.stage != "Code Quality Fix" or not args.platform or args.due):
        ap.error("--jscpd-report and --jscpd-gate require --stage 'Code Quality Fix' and --platform")
    if args.jscpd_base and not args.jscpd_gate:
        ap.error("--jscpd-base goes with --jscpd-gate")
    if args.jscpd_exceptions and not (args.jscpd_gate or implement):
        ap.error("--jscpd-exceptions goes with --jscpd-gate or --stage Implement")
    ws = Path(args.workspace).resolve()
    if not ws.is_dir() or ws.parent.name != ".scratch":
        print(f"FAIL: {args.workspace} is not a .scratch/<YYYY-MM-DD>-<feature-id> workspace", file=sys.stderr)
        return 2
    if args.due == bool(args.stage or args.platform or args.slice):
        print("FAIL: give --due, or --stage with --platform (and --slice for a slice)", file=sys.stderr)
        return 2
    defer_receipt = bool(args.jscpd_report or args.jscpd_gate)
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
        options = {"exceptions": args.jscpd_exceptions} if implement and args.jscpd_exceptions else {}
        results = [sg.run_gate(ws, stage, scope, platform, record=not (defer_receipt or args.no_record),
                               **options) for stage, scope, platform in gates]
    except sp.ProgressError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    failed = any(r.status in ("failed", "blocked") for r in results)
    status = 0
    if args.jscpd_gate:
        base = args.jscpd_base or sg.baseline_app_commit(ws, args.slice or sp.FEATURE_SCOPE, args.platform)
        if not base:
            print("FAIL: --jscpd-gate needs a Verify Baseline receipt with an app commit, or --jscpd-base REF",
                  file=sys.stderr)
            status = 1
        elif args.jscpd_exceptions:
            status = max(status, duplication.new_clones(args.platform, base, args.jscpd_exceptions))
        else:
            status = max(status, duplication.new_clones(args.platform, base))
    if args.jscpd_report:
        status = max(status, duplication.report(args.platform))
    if defer_receipt and not failed and status == 0:
        for result in results:
            if result.status == "complete":
                sg.record_gate_success(ws, result)
    for result in results:
        print(result.line())
    return 1 if failed else status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
