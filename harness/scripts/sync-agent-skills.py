#!/usr/bin/env python3
"""Register the harness skills with Claude Code by linking them into `.claude/skills/`.

The skills live in `.agents/skills/` (common) and `<app>/.agents/skills/` (android, ios), which
Codex reads directly. Claude Code reads `.claude/skills/<name>/SKILL.md`, so each skill is linked
there; its Skill tool then lists and invokes it by name.

  root `.claude/skills/<name>`       → `.agents/skills/<name>` (common), and each app skill whose name
                                       is not already a common skill → `<app>/.agents/skills/<name>`
  `<app>/.claude/skills`             → `../.agents/skills` (the app's own set; Claude Code loads it,
                                       as `<app>:<name>`, once it works on files in that app)

A name shared by the common set and an app (e.g. ui-verification) resolves to the common skill at the
root; the app version stays reachable inside the app. The links are relative, so they work in any
checkout or worktree.

  sync-agent-skills.py           create or repair the links, remove stale ones
  sync-agent-skills.py --check   exit 1 if any link is missing, wrong, or stale (no changes)
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(os.path.abspath(__file__)).parents[2].resolve()
APPS = ("android", "ios")


def skills_in(directory: Path) -> list[str]:
    return sorted(p.name for p in directory.iterdir() if (p / "SKILL.md").is_file()) if directory.is_dir() else []


def wanted() -> tuple[dict[Path, str], list[Path]]:
    """{link path: relative target}, and the managed link directories."""
    links: dict[Path, str] = {}
    root_dir = ROOT / ".claude/skills"
    common = skills_in(ROOT / ".agents/skills")
    for name in common:
        links[root_dir / name] = f"../../.agents/skills/{name}"
    managed = [root_dir]
    for app in APPS:
        app_skills = skills_in(ROOT / app / ".agents/skills")
        for name in app_skills:
            if name not in common:
                links[root_dir / name] = f"../../{app}/.agents/skills/{name}"
        if app_skills:
            links[ROOT / app / ".claude/skills"] = "../.agents/skills"
    return links, managed


def problems(links: dict[Path, str], managed: list[Path]) -> list[str]:
    out = []
    for link, target in links.items():
        rel = link.relative_to(ROOT)
        if not link.is_symlink():
            out.append(f"missing link {rel} -> {target}" if not link.exists() else f"{rel} exists but is not a link")
        elif os.readlink(link) != target:
            out.append(f"{rel} points to {os.readlink(link)}, expected {target}")
        elif not (link / "SKILL.md").is_file() and not link.resolve().is_dir():
            out.append(f"{rel} is broken")
    for d in managed:
        if d.is_dir() and not d.is_symlink():
            for entry in d.iterdir():
                if entry not in links:
                    out.append(f"stale entry {entry.relative_to(ROOT)} (no matching skill)")
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    links, managed = wanted()
    if args.check:
        found = problems(links, managed)
        for p in found:
            print(f"FAIL: {p}", file=sys.stderr)
        if not found:
            print(f"PASS: {len(links)} skill link(s) registered for Claude Code.")
        return 1 if found else 0
    for d in managed:
        d.mkdir(parents=True, exist_ok=True)
        for entry in list(d.iterdir()):
            if entry not in links:
                if not entry.is_symlink():
                    print(f"FAIL: {entry.relative_to(ROOT)} is not a link; move it to .agents/skills first", file=sys.stderr)
                    return 1
                entry.unlink()
    for link, target in links.items():
        if link.is_symlink() and os.readlink(link) == target:
            continue
        if link.exists() and not link.is_symlink():
            print(f"FAIL: {link.relative_to(ROOT)} exists and is not a link", file=sys.stderr)
            return 1
        if link.is_symlink():
            link.unlink()
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target)
    found = problems(links, managed)
    for p in found:
        print(f"FAIL: {p}", file=sys.stderr)
    print(f"Linked {len(links)} skill entries.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
