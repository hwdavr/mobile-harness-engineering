#!/usr/bin/env python3
"""Commit explicit reviewed paths and record their slice provenance."""
import os
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent / "lib"))
from slice_commits import git, manifest_path
from stage_progress import read_receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--slice", required=True)
    parser.add_argument("--repository", choices=("common", "android", "ios"), required=True)
    parser.add_argument("--message", required=True)
    parser.add_argument("--path", action="append", required=True)
    args = parser.parse_args()
    ws = args.workspace.resolve()
    try:
        if ws.parent.name != ".scratch" or not ws.is_dir():
            raise ValueError("Expected an existing .scratch workspace")
        path = manifest_path(ws, args.slice)
        records = json.loads(path.read_text()) if path.exists() else {}
        root = ws.parent.parent
        repo = root if args.repository == "common" else root / args.repository
        baseline_key = "commit" if args.repository == "common" else "app_commit"
        baselines = [r[baseline_key] for r in read_receipts(ws)
                     if r.get("scope") == args.slice and r.get(baseline_key)
                     and (args.repository == "common" or r.get("platform") == args.repository)]
        if not baselines:
            raise ValueError("Missing slice baseline receipt")
        for file in args.path:
            relative = Path(file)
            if relative.is_absolute() or ".." in relative.parts or not relative.parts or file.startswith(":"):
                raise ValueError(f"Expected an explicit repository-relative path: {file}")
            if (repo / relative).is_dir():
                raise ValueError(f"List individual reviewed files: {file}")
            if (repo / relative).resolve() == path:
                raise ValueError(f"The commit record cannot list itself; it changes after every commit: {file}")
        # Slice paths are explicit user-approved inputs. The common repo ignores .scratch by
        # default, so ordinary `git add` would reject workspace records even when selected.
        git(repo, "add", "-f", "--", *args.path)
        if not git(repo, "status", "--porcelain", "--", *args.path):
            raise ValueError("Selected paths have no changes to commit")
        git(repo, "commit", "--only", "-m", args.message, "--", *args.path)
        old = records.get(args.repository, {}).get("paths", [])
        records[args.repository] = {"base": git(repo, "rev-parse", baselines[0]),
                                    "commit": git(repo, "rev-parse", "HEAD"),
                                    "paths": sorted(set(old + args.path))}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(records, indent=2) + "\n")
        print(f"Recorded {args.repository} commit {records[args.repository]['commit']}")
        return 0
    except (ValueError, KeyError, OSError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
