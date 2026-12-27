#!/usr/bin/env python3
"""Strict Verification Gate for a sliced-lane slice: may it be set to `passing`?

  check-slice-passing.py --platform android|ios <workspace> <slice-id>

The slice passes on a platform only when all of these hold, checked in order (every check runs, so
the output lists every failure):

  1. Fresh exit gates: the slice's newest `Implement`, `Test` and `Code Quality Fix` receipts for the
     platform are complete and carry the app's current `source_sha256`. The slice may be built in any
     order, so this, not stage order, proves all three gates passed on the final code. Source changed
     since a gate → rerun that gate and every gate after it.
  2. Every acceptance row of the slice's Tests table has successful evidence scoped to its test suite
     in the slice's Test Evidence table in summary.md (legacy: feature_list.json)
     (`check-acceptance-test-traceability.sh --evaluate`), and so has every row of the slices that
     already passed on the platform: this slice may have added or moved tests that prove them.
  3. Real platform boundary evidence for any boundary test the slice owns
     (`check-platform-evidence.sh --evaluate --slice`; it passes non-owners and non-platform features).
  4. When the slice owns the visual verification (Slices table, legacy `requires_visual_verification`), an approved conformance review for every
     UI_contract state (`check-visual-evidence-contract.sh --evaluate`).

Exit codes: 0 the slice may be set to passing, 1 it may not, 2 usage error.
"""

from __future__ import annotations

import os
import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(os.path.abspath(__file__)).parent
sys.path.insert(0, str(SCRIPTS / "lib"))
import stage_progress as sp  # noqa: E402
import slice_plan  # noqa: E402

PLATFORMS = ("android", "ios")
TAIL = 15


EXIT_GATES = ("Implement", "Test", "Code Quality Fix")


def fresh_gate_problem(ws: Path, slice_id: str, platform: str, stage: str, current: str) -> str | None:
    # A slice may have a later aggregate receipt after platform-specific receipts.
    # That receipt has no source fingerprint, so it must not supersede this platform's evidence.
    recs = [r for r in sp.read_receipts(ws)
            if r["stage"] == stage and r.get("scope") == slice_id and r.get("platform") == platform]
    if not recs or recs[-1].get("status") != "complete":
        return f"no complete {stage} receipt for {slice_id} ({platform}); run the {stage} gate"
    if recs[-1].get("source_sha256") != current:
        return (f"{platform} source changed since {stage} was recorded at {recs[-1]['time']}; rerun the "
                f"{stage} gate and every exit gate after it")
    return None


def fresh_gate_problems(ws: Path, slice_id: str, platform: str) -> list[str | None]:
    current = sp.source_fingerprint(ws.parent.parent / platform)
    if not current:
        return [f"cannot fingerprint {platform}/ (not a git checkout); exit-gate freshness is unproven"]
    return [fresh_gate_problem(ws, slice_id, platform, stage, current) for stage in EXIT_GATES]


def run(cmd: list[str], cwd: Path) -> str | None:
    try:
        res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    except OSError as exc:
        return f"{' '.join(cmd)} → {exc}"
    if res.returncode == 0:
        return None
    lines = (res.stdout + res.stderr).strip().splitlines()
    failures = [line for line in lines if line.startswith("FAIL")]
    shown = failures if len(failures) > TAIL else lines[-TAIL:]
    return "\n".join([f"{' '.join(cmd)} → exit {res.returncode}", *shown])


def passed_slices(ws: Path, features: list[dict], slice_id: str, platform: str) -> list[str]:
    """The other slices that are passing and were tested on this platform."""
    tested = {r.get("scope") for r in sp.read_receipts(ws) if r["stage"] == "Test" and r.get("platform") == platform}
    return [f["id"] for f in features if f["id"] != slice_id and f["id"] in tested and f.get("status") == "passing"]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--platform", choices=PLATFORMS, required=True)
    ap.add_argument("workspace")
    ap.add_argument("slice_id")
    args = ap.parse_args(argv)
    ws = Path(args.workspace).resolve()
    features_path = ws / "feature_list.json"
    if not ws.is_dir() or ws.parent.name != ".scratch" or not (features_path.is_file() or slice_plan.is_sliced(ws)):
        print(f"FAIL: {args.workspace} is not a sliced-lane .scratch workspace (implementation-plan.md "
              f"## Slices, or a legacy feature_list.json)", file=sys.stderr)
        return 2
    try:
        if features_path.is_file():
            features = json.loads(features_path.read_text())["features"]
        else:
            features = slice_plan.features(ws)["features"]
        entry = next(f for f in features if f.get("id") == args.slice_id)
    except (ValueError, KeyError, StopIteration, slice_plan.PlanError):
        print(f"FAIL: the slice contract has no slice {args.slice_id}", file=sys.stderr)
        return 2

    root, p, ws_arg = ws.parent.parent, ["--platform", args.platform], str(ws)
    problems = fresh_gate_problems(ws, args.slice_id, args.platform)
    problems.append(run(["bash", str(SCRIPTS / "check-acceptance-test-traceability.sh"), *p, ws_arg,
                         "--evaluate", args.slice_id,
                         *passed_slices(ws, features, args.slice_id, args.platform)], root))
    problems.append(run(["bash", str(SCRIPTS / "check-platform-evidence.sh"), *p, ws_arg, "--evaluate",
                         "--slice", args.slice_id], root))
    if entry.get("requires_visual_verification") is True:
        problems.append(run(["bash", str(SCRIPTS / "check-visual-evidence-contract.sh"), *p, ws_arg,
                             "--evaluate"], root))
    problems = [x for x in problems if x]
    label = f"{args.slice_id} ({args.platform})"
    if problems:
        print(f"FAIL: {label} may not be set to passing:", file=sys.stderr)
        for x in problems:
            print(f"- {x}", file=sys.stderr)
        return 1
    print(f"PASS: {label} may be set to passing: fresh Implement, Test and Code Quality Fix gates, every acceptance row proven, "
          f"boundary and visual evidence where owned.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
