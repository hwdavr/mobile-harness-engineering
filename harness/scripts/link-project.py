#!/usr/bin/env python3
"""Link a project to the shared harness in its `harness-core` submodule.

A project keeps its own docs, designs, workspaces and apps, and reaches the shared files through links at the
paths the harness has always used (`harness/`, `.agents/`, `<app>/harness/scripts`). Only missing links are created.
A real file or folder in a link's place is reported and never changed; then no link is created at all.

  python3 harness-core/harness/scripts/link-project.py [--project <folder>] [--check]

Exit codes: 0 linked · 1 links missing (--check) or blocked by real files · 2 usage error
"""

import argparse
import os
import sys
from pathlib import Path

CORE = "harness-core"
COMMON_LINKS = ("harness", ".agents", ".claude/agents", ".codex/agents")
PLATFORM_LINKS = {
    "android": (".agents", "harness/scripts", "harness/platform_adapter.py", "harness/detekt-rules"),
    "ios": (".agents", "harness/scripts", "harness/platform_adapter.py", "harness/ast-checker"),
}


def wanted():
    """{link path: the shared path it points to}, both relative to the project."""
    links = {name: f"{CORE}/{name}" for name in COMMON_LINKS}
    for platform, names in PLATFORM_LINKS.items():
        links.update({f"{platform}/{name}": f"{CORE}/platforms/{platform}/{name}" for name in names})
    return links


def state(project):
    """(missing links, blocked paths) of a project."""
    missing, blocked = {}, []
    for name, target in wanted().items():
        path = project / name
        relative = os.path.relpath(project / target, path.parent)
        if path.is_symlink():
            if os.readlink(path) != relative:
                blocked.append(f"{name} links to {os.readlink(path)}, expected {relative}")
        elif path.exists():
            blocked.append(f"{name} is a real {'folder' if path.is_dir() else 'file'}")
        else:
            missing[path] = relative
    return missing, blocked


def link(project):
    missing, blocked = state(project)
    if not blocked:
        for path, target in missing.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(target)
    return missing, blocked


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", type=Path, default=Path.cwd(), help="default: the current folder")
    parser.add_argument("--check", action="store_true", help="report only; change nothing")
    args = parser.parse_args(argv)
    project = args.project.expanduser().resolve()
    if not (project / CORE / "harness/scripts/link-project.py").is_file():
        parser.error(f"{project} has no {CORE} submodule; add it first")
    missing, blocked = state(project) if args.check else link(project)
    for problem in blocked:
        print(f"BLOCKED: {problem}", file=sys.stderr)
    if blocked:
        print("Nothing was changed. Move the real files into the shared harness or away, then run this again.", file=sys.stderr)
        return 1
    if args.check and missing:
        print("\n".join(f"MISSING: {path.relative_to(project)}" for path in missing), file=sys.stderr)
        return 1
    print(f"PASS: {project.name} is linked to {CORE} ({len(wanted())} links).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
