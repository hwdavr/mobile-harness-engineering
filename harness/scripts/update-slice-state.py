#!/usr/bin/env python3
"""Deterministic file edits of the Update State stage of a sliced-lane slice.

  update-slice-state.py <workspace> --slice US-n

Run it after `commit-slice.py` recorded the slice's android and ios commits and before the common
commit that carries the edited `tasks.md`. It:
  1. requires the Implement, Test and Code Quality Fix receipts of the slice to be complete;
  2. checks off every task of the slice's `## US-n` section in `tasks.md`, appending the recorded
     android/ios commit hashes (the `summary.md` section, requirement reconciliation and journey registration stay manual);
  3. moves the feature's tracker row to `To be reviewed` when every other slice is already passing,
     otherwise keeps it `In Progress` (never `To be human reviewed`; only an `Awaiting implementation
     approval` or `In Progress` row is changed).

It prints each edited file. The result is idempotent. Exit 0 ok, 1 precondition failed, 2 usage error.
"""
from __future__ import annotations

import os
import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(os.path.abspath(__file__)).parent
sys.path.insert(0, str(HERE / "lib"))
from slice_commits import manifest_path  # noqa: E402

TRACKER_START = "<!-- HARNESS_TRACKER_START -->"
TRACKER_END = "<!-- HARNESS_TRACKER_END -->"
CHANGEABLE = ("Awaiting implementation approval", "In Progress")


def commit_suffix(records: dict) -> str:
    parts = [f"{name} {records[name]['commit'][:7]}" for name in ("android", "ios") if records.get(name)]
    return " — " + ", ".join(parts) if parts else ""


def tick_tasks(text: str, scope: str, suffix: str) -> str:
    """Check off the open tasks of the `## <scope> — ...` section and append the commit hashes."""
    out, in_section = [], False
    for line in text.splitlines(keepends=True):
        if line.startswith("## "):
            in_section = re.match(rf"## {re.escape(scope)}\b", line) is not None
        match = re.match(r"(\s*- )\[ \]( T\d+\b.*?)(\r?\n?)$", line) if in_section else None
        if match:
            body = match.group(2)
            if suffix and not body.rstrip().endswith(suffix.strip()):
                body = body.rstrip() + suffix
            line = f"{match.group(1)}[x]{body}{match.group(3)}"
        out.append(line)
    return "".join(out)


def target_status(statuses: dict[str, str], scope: str) -> str:
    """`To be reviewed` once the other slices are passing, else `In Progress`."""
    others = [status for slice_id, status in statuses.items() if slice_id != scope]
    return "To be reviewed" if all(status == "passing" for status in others) else "In Progress"


def set_tracker(text: str, feature_id: str, status: str, date: str) -> tuple[str, bool]:
    """Edit the status and date cells of the feature's row inside the tracker block."""
    lines = text.splitlines(keepends=True)
    try:
        start = next(i for i, line in enumerate(lines) if line.strip() == TRACKER_START)
        end = next(i for i, line in enumerate(lines) if line.strip() == TRACKER_END)
    except StopIteration:
        raise ValueError("The product index has no lifecycle tracker block")
    for i in range(start, end):
        cells = lines[i].rstrip("\n").split("|")
        if len(cells) > 6 and cells[1].strip() == feature_id:
            current = cells[4].strip()
            if current == status:
                return text, False
            if current not in CHANGEABLE:
                raise ValueError(f"Tracker status '{current}' is not changed by this script")
            cells[4], cells[5] = f" {status} ", f" {date} "
            lines[i] = "|".join(cells) + ("\n" if lines[i].endswith("\n") else "")
            return "".join(lines), True
    raise ValueError(f"Tracker has no row for {feature_id}")


def slice_statuses(ws: Path) -> dict[str, str]:
    result = subprocess.run([sys.executable, str(HERE / "lib" / "slice_plan.py"), "status", str(ws)],
                            capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or "slice_plan.py status failed")
    return {parts[0]: parts[1] for parts in (line.split("\t") for line in result.stdout.splitlines()) if len(parts) > 1}


def require_exit_gates(ws: Path, scope: str) -> None:
    result = subprocess.run([sys.executable, str(HERE / "record-stage.py"), str(ws), "--check", "--require-complete",
                             "--through", "Code Quality Fix", "--slice", scope], capture_output=True, text=True)
    if result.returncode:
        raise ValueError("The Implement, Test and Code Quality Fix receipts are not complete on every platform:\n"
                         + (result.stdout + result.stderr).strip())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--slice", required=True)
    args = parser.parse_args()
    ws = args.workspace.resolve()
    try:
        if ws.parent.name != ".scratch" or not ws.is_dir():
            raise ValueError("Expected an existing .scratch workspace")
        feature_id = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", ws.name)
        record = manifest_path(ws, args.slice)
        if not record.is_file():
            raise ValueError(f"{args.slice} has no commit record. Run harness/scripts/commit-slice.py for the android and ios commits first")
        records = json.loads(record.read_text())
        require_exit_gates(ws, args.slice)
        edited = []
        tasks = ws / "tasks.md"
        before = tasks.read_text(encoding="utf-8")
        after = tick_tasks(before, args.slice, commit_suffix(records))
        if after != before:
            tasks.write_text(after, encoding="utf-8")
            edited.append(tasks)
        product = ws.parent.parent / "docs" / "product" / "product.md"
        text = product.read_text(encoding="utf-8")
        new_text, changed = set_tracker(text, feature_id, target_status(slice_statuses(ws), args.slice),
                                        datetime.date.today().isoformat())
        if changed:
            product.write_text(new_text, encoding="utf-8")
            edited.append(product)
        for path in edited:
            print(f"Updated {path.relative_to(ws.parent.parent)}")
        if not edited:
            print("Nothing to update")
        return 0
    except (ValueError, OSError, KeyError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
