"""Verify explicit slice commits across the affected Git repositories."""
import json
import subprocess
from pathlib import Path


def git(repo, *args):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or "Git command failed")
    return result.stdout.strip()


def manifest_path(ws, scope):
    if not scope or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in scope):
        raise ValueError("A slice ID is required")
    return ws / "evidence" / "commits" / (scope + ".json")


def validate(ws, scope, receipts):
    path = manifest_path(ws, scope)
    if not path.is_file():
        raise ValueError(f"{scope} has no commit record. Run harness/scripts/commit-slice.py for each affected repository")
    records = json.loads(path.read_text())
    required = {r["platform"] for r in receipts if r.get("scope") == scope and r.get("platform") in ("android", "ios")}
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
                raise ValueError(f"{name}/{file} has changes after its recorded commit")
            current = git(repo, "ls-tree", "HEAD", "--", file)
            saved = git(repo, "ls-tree", commit, "--", file)
            if current != saved:
                raise ValueError(f"{name}/{file} differs from its recorded commit")
