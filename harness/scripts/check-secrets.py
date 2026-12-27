#!/usr/bin/env python3
"""Look for committed secrets in this project and its android, ios and harness-core repositories (gitleaks).

  check-secrets.py             what a push could publish: commits on no remote, and uncommitted files
  check-secrets.py --history   every commit of every branch, for a release

A finding never shows the secret. Files that git ignores (local.properties, Secrets.xcconfig) are not read.
`gitleaks:allow` comments, .gitleaksignore and .gitleaks.toml files are ignored: only the user accepts a finding,
in `security-exceptions.json` at the top of the repository that holds it:

  {"accepted": [{"id": "<printed ID>", "reason": "…", "approved": "<user>, <YYYY-MM-DD>", "until": "<YYYY-MM-DD>"}]}

A real secret that was pushed is public: revoke it first. Deleting it from the files is not enough.

Exit codes: 0 none found, 1 found, or the scan could not run, 2 usage error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent / "lib"))
import harness_platform  # noqa: E402

NESTED = ("android", "ios", "harness-core")
EXCEPTIONS = "security-exceptions.json"


class ScanError(Exception):
    pass


def split_accepted(root: Path, ids: list[str]) -> tuple[list[str], list[str]]:
    """(open findings with a note when their exception expired, accepted ones) of the IDs found in a repository."""
    path = root / EXCEPTIONS
    until = {}
    if path.is_file():
        try:
            for entry in json.loads(path.read_text(encoding="utf-8"))["accepted"]:
                if not (entry["reason"].strip() and re.fullmatch(r"\S.*, \d{4}-\d{2}-\d{2}", entry["approved"])):
                    raise ValueError(f"{entry['id']} needs a reason, and `approved` as \"<user>, <YYYY-MM-DD>\"")
                until[entry["id"]] = date.fromisoformat(entry["until"])
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise ScanError(f"cannot read {path}: {error}") from error
    still_open = [i + (f" (its exception expired on {until[i]})" if i in until else "")
                  for i in ids if i not in until or until[i] < date.today()]
    return still_open, [i for i in ids if i in until and until[i] >= date.today()]


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if done.returncode:
        raise ScanError(f"git {args[0]} failed in {repo}: {done.stderr.strip()}")
    return done.stdout


def gitleaks(mode: str, target: Path, settings: Path, *options: str) -> list[dict]:
    """Findings of one scan. The report holds the secrets, so it goes through a pipe and never to a file."""
    done = subprocess.run(["gitleaks", mode, "--no-banner", "--no-color", "--exit-code", "0", "--ignore-gitleaks-allow",
                           "--config", str(settings / "gitleaks.toml"), "--gitleaks-ignore-path", str(settings),
                           "--report-format", "json", "--report-path", "-", *options, str(target)],
                          capture_output=True, text=True, cwd=settings)
    try:
        if done.returncode:
            raise ValueError
        return json.loads(done.stdout or "[]") or []
    except ValueError:
        raise ScanError(f"gitleaks could not scan {target} (exit {done.returncode})") from None


def scan(repo: Path, history: bool, settings: Path) -> list[str]:
    """IDs of the secrets in a repository: rule, path and a short hash, so an ID covers one secret in one file."""
    if history and git(repo, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise ScanError(f"{repo} has an incomplete history; run `git fetch --unshallow`")
    # gitleaks obeys a .gitleaksignore in the folder it is given; the git directory has none.
    git_dir = Path(git(repo, "rev-parse", "--absolute-git-dir").strip())
    found = gitleaks("git", git_dir, settings, "--log-opts", "--all" if history else "HEAD --not --remotes")
    changed = git(repo, "diff", "--name-only", "--no-renames", "-z", "HEAD") + git(repo, "ls-files", "-z", "-o", "--exclude-standard")
    with tempfile.TemporaryDirectory(prefix="check-secrets-") as temp:
        copies = Path(temp).resolve()
        for name in filter(None, changed.split("\0")):
            source = repo / name
            if source.is_file() and not source.is_symlink() and source.name != ".gitleaksignore":
                (copies / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, copies / name)
        for item in gitleaks("dir", copies, settings):
            found.append({**item, "File": os.path.relpath(os.path.realpath(item["File"]), copies)})
    return sorted({f"secret:{item['RuleID']}:{item['File'].replace(' ', '%20')}:"
                   f"{hashlib.sha256(item['Secret'].encode()).hexdigest()[:8]}" for item in found})


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--history", action="store_true")
    args = ap.parse_args(argv)
    if not shutil.which("gitleaks"):
        print("FAIL: gitleaks is not installed, so secrets were not checked (brew install gitleaks)", file=sys.stderr)
        return 1
    root = Path(os.environ.get("HARNESS_PROJECT_ROOT") or harness_platform.COMMON_ROOT)
    repos = [root, *(root / name for name in NESTED if (root / name / ".git").exists())]
    failed, accepted_count = False, 0
    with tempfile.TemporaryDirectory(prefix="check-secrets-") as temp:
        settings = Path(temp)
        (settings / "gitleaks.toml").write_text("[extend]\nuseDefault = true\n", encoding="utf-8")
        for repo in repos:
            name = "" if repo == root else f"{repo.name}/"
            try:
                found, accepted = split_accepted(repo, scan(repo, args.history, settings))
            except ScanError as error:
                print(f"FAIL: {error}", file=sys.stderr)
                failed = True
                continue
            accepted_count += len(accepted)
            for item in found:
                rule, path = item.split(":")[1:3]
                print(f"FAIL: {name}{path} holds a secret ({rule}); ID {item}", file=sys.stderr)
            failed = failed or bool(found)
    if failed:
        print("Remove the secret from the unpushed commits and files. If it was pushed, revoke it. Only the user accepts a "
              f"finding, in the repository's {EXCEPTIONS}.", file=sys.stderr)
        return 1
    print(f"PASS: no secrets in {'the history' if args.history else 'the unpushed work'} of "
          f"{', '.join('this project' if r == root else r.name for r in repos)} ({accepted_count} accepted)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
