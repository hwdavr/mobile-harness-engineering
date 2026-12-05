#!/usr/bin/env python3
"""Strict Verification Gate for a sliced-lane slice: may it be set to `passing`?

  check-slice-passing.py --platform android|ios <workspace> <slice-id>

The slice passes on a platform only when all of these hold, checked in order (every check runs, so
the output lists every failure):

  1. Fresh Test evidence: the slice's newest complete `Test` receipt for the platform has the app's
     current `source_sha256`. Source changed since Test → rerun the acceptance tests and record Test.
  2. Every acceptance row of the slice's `### US-n` section has successful evidence scoped to its
     test suite in feature_list.json (`check-acceptance-test-traceability.sh --evaluate`).
  3. Real platform boundary evidence for any boundary test the slice owns
     (`check-platform-evidence.sh --evaluate --slice`; it passes non-owners and non-platform features).
  4. When the slice has `requires_visual_verification: true`, an approved conformance review for every
     UI_contract state (`check-visual-evidence-contract.sh --evaluate`).

Exit codes: 0 the slice may be set to passing, 1 it may not, 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS / "lib"))
import stage_progress as sp  # noqa: E402

PLATFORMS = ("android", "ios")
TAIL = 15


def fresh_test_problem(ws: Path, slice_id: str, platform: str) -> str | None:
    current = sp.source_fingerprint(ws.parent.parent / platform)
    if not current:
        return f"cannot fingerprint {platform}/ (not a git checkout); Test evidence freshness is unproven"
    # A slice may have a later aggregate Test receipt after platform-specific receipts.
    # That receipt has no source fingerprint, so it must not supersede this platform's evidence.
    tests = [r for r in sp.read_receipts(ws)
             if r["stage"] == "Test" and r.get("scope") == slice_id and r.get("platform") == platform]
    if not tests or tests[-1].get("status") != "complete":
        return f"no complete Test receipt for {slice_id} ({platform}); record Test first"
    if tests[-1].get("source_sha256") != current:
        return (f"{platform} source changed since Test was recorded at {tests[-1]['time']}; rerun the "
                f"slice's acceptance tests and record Test again")
    return None


def run(cmd: list[str], cwd: Path) -> str | None:
    try:
        res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    except OSError as exc:
        return f"{' '.join(cmd)} → {exc}"
    if res.returncode == 0:
        return None
    tail = "\n".join((res.stdout + res.stderr).strip().splitlines()[-TAIL:])
    return f"{' '.join(cmd)} → exit {res.returncode}\n{tail}"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--platform", choices=PLATFORMS, required=True)
    ap.add_argument("workspace")
    ap.add_argument("slice_id")
    args = ap.parse_args(argv)
    ws = Path(args.workspace).resolve()
    features_path = ws / "feature_list.json"
    if not ws.is_dir() or ws.parent.name != ".scratch" or not features_path.is_file():
        print(f"FAIL: {args.workspace} is not a sliced-lane .scratch workspace with feature_list.json",
              file=sys.stderr)
        return 2
    try:
        features = json.loads(features_path.read_text())["features"]
        entry = next(f for f in features if f.get("id") == args.slice_id)
    except (ValueError, KeyError, StopIteration):
        print(f"FAIL: feature_list.json has no slice {args.slice_id}", file=sys.stderr)
        return 2

    root, p, ws_arg = ws.parent.parent, ["--platform", args.platform], str(ws)
    problems = [fresh_test_problem(ws, args.slice_id, args.platform)]
    problems.append(run(["bash", str(SCRIPTS / "check-acceptance-test-traceability.sh"), *p, ws_arg,
                         "--evaluate", args.slice_id], root))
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
    print(f"PASS: {label} may be set to passing: fresh Test evidence, every acceptance row proven, "
          f"boundary and visual evidence where owned.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
