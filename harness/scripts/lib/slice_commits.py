"""Verify explicit slice commits across the affected Git repositories."""
import json
import subprocess
from pathlib import Path


TRACKER_START = "<!-- HARNESS_TRACKER_START -->"
TRACKER_END = "<!-- HARNESS_TRACKER_END -->"


def git(repo, *args):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or "Git command failed")
    return result.stdout.strip()


def manifest_path(ws, scope):
    if not scope or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in scope):
        raise ValueError("A slice ID is required")
    return ws / "evidence" / "commits" / (scope + ".json")


def _only_tracker_block_changed(repo, file):
    """Allow an uncommitted lifecycle tracker edit in the shared product index."""
    if file != "docs/product/product.md":
        return False
    try:
        result = subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{file}"],
                                capture_output=True, text=True)
        if result.returncode:
            return False
        baseline = result.stdout
        current = (repo / file).read_text(encoding="utf-8")
    except (ValueError, OSError, UnicodeError):
        return False

    def segments(text):
        lines = text.splitlines(keepends=True)
        starts = [i for i, line in enumerate(lines) if line.strip() == TRACKER_START]
        ends = [i for i, line in enumerate(lines) if line.strip() == TRACKER_END]
        if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
            return None
        return lines[:starts[0] + 1], lines[ends[0]:]

    old_parts, new_parts = segments(baseline), segments(current)
    return old_parts is not None and old_parts == new_parts


def validate(ws, scope, receipts):
    path = manifest_path(ws, scope)
    if not path.is_file():
        raise ValueError(f"{scope} has no commit record. Run harness/scripts/commit-slice.py for each affected repository")
    records = json.loads(path.read_text())
    required = {r["platform"] for r in receipts if r.get("scope") == scope and r.get("platform") in ("android", "ios")}
    common = records.get("common")
    if isinstance(common, dict) and "exception" in common and "commit" not in common:
        # An explicit, user-approved exception from a common commit; it records who approved it and why.
        exception = common["exception"]
        if not isinstance(exception, dict) or not all(exception.get(key) for key in ("approved_by", "date", "reason")):
            raise ValueError(f"{scope} common exception needs approved_by, date and reason")
    else:
        required.add("common")
    for name in sorted(required):
        record = records.get(name)
        if not record:
            raise ValueError(f"{scope} is missing its {name} commit")
        repo = ws.parent.parent if name == "common" else ws.parent.parent / name
        commit = record["commit"]
        base = record["base"]
        baseline_key = "commit" if name == "common" else "app_commit"
        baselines = [r[baseline_key] for r in receipts if r.get("scope") == scope
                     and r.get(baseline_key) and (name == "common" or r.get("platform") == name)]
        if not baselines or git(repo, "rev-parse", baselines[0]) != base:
            raise ValueError(f"{name} commit record does not match the slice baseline")
        if commit == base or git(repo, "merge-base", "--is-ancestor", base, commit):
            raise ValueError(f"{name} commit must follow the slice baseline")
        git(repo, "merge-base", "--is-ancestor", commit, "HEAD")
        if not record.get("paths"):
            raise ValueError(f"{name} commit has no reviewed paths")
        for file in record["paths"]:
            status = git(repo, "status", "--porcelain", "--", file)
            if status:
                if name == "common" and _only_tracker_block_changed(repo, file):
                    continue
                raise ValueError(f"{name}/{file} has changes after its recorded commit")
