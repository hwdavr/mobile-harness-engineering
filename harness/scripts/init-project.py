#!/usr/bin/env python3
"""Create a new project that uses this harness as its `harness-core` submodule.

Writes to a new folder and never changes this repository: a Git repository with the submodule at this version, the
links to it (link-project.py), your names, and empty product, design-system and API starters. Nothing is committed.

  python3 harness/scripts/init-project.py --output ../acme-tasks --name "Acme Tasks" \\
      --android-package com.acme.tasks --ios-target AcmeTasks

Exit codes: 0 created · 1 setup failed · 2 usage error
"""

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # the shared harness itself, also when reached through a project's link
PLATFORMS = ("android", "ios")
STARTERS = "harness/templates/project"
# Files a project owns; everything else it reaches through the links.
COMMON = ("AGENTS.md", "CLAUDE.md", ".gitignore", ".claude/settings.json", ".codex/hooks.json", ".codex/rules/",
          "docs/knowledge/", "docs/product/requirements/README.md", "UX/design-system/assets/reference_components/")
PLATFORM = ("AGENTS.md", "CLAUDE.md", ".editorconfig", "detekt.yml", ".swiftlint.yml", "docs/harness/")
EXAMPLE_ONLY = ("docs/knowledge/pitfalls/jscpd-accepted-clones.md",)
DESIGN_SOURCES = {"pen.dev": "UX/App.pen", "openpencil": "UX/App.fig", "claude-design": "UX/claude-design"}


class SetupError(Exception):
    pass


def under(path, entries):
    return any(path.startswith(entry) if entry.endswith("/") else path == entry for entry in entries)


def tracked(repo):
    try:
        output = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], check=True, capture_output=True).stdout
    except (OSError, subprocess.SubprocessError) as error:
        raise SetupError(f"cannot list the tracked files of {repo}: {error}")
    return [name.decode() for name in output.split(b"\0") if name]


def app_config(platform):
    return json.loads((ROOT / "platforms" / platform / "harness/app.json").read_text(encoding="utf-8"))


def git(*args, cwd=ROOT):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if result.returncode:
        raise SetupError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout.strip()


def add_harness(output, url):
    """Add this repository, at its current commit, as the project's submodule. Works before that commit is pushed."""
    git("init", "-q", "-b", "main", str(output))
    git("clone", "-q", "--no-hardlinks", str(ROOT), str(output / "harness-core"))
    git("remote", "set-url", "origin", url, cwd=output / "harness-core")
    (output / ".gitmodules").write_text(f'[submodule "harness-core"]\n\tpath = harness-core\n\turl = {url}\n')
    git("add", ".gitmodules", "harness-core", cwd=output)
    git("submodule", "-q", "init", cwd=output)
    git("submodule", "absorbgitdirs", cwd=output)
    spec = importlib.util.spec_from_file_location("link_project", ROOT / "harness/scripts/link-project.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _, blocked = module.link(output)
    if blocked:
        raise SetupError("; ".join(blocked))


def name_forms(package, target):
    """An app's names as they appear in code, regular expressions, paths and commands."""
    return package, package.replace(".", "\\."), package.replace(".", "/"), target


def rename_table(args, android, ios):
    old, new = name_forms(android["app_package"], ios["app_target"]), name_forms(args.android_package, args.ios_target)
    return [*zip(old, new), (f"name={ios['simulator']}", f"name={args.ios_simulator}")]


def rename(text, table):
    # One pass, so a new name that contains an old one is not replaced twice.
    names = dict(table)
    pattern = re.compile("|".join(re.escape(old) for old in sorted(names, key=len, reverse=True)))
    return pattern.sub(lambda match: names[match.group()], text)


def copy(source, target, convert):
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.is_symlink():
        target.symlink_to(source.readlink())
        return
    shutil.copy2(source, target)
    try:
        text = source.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return
    if (converted := convert(text)) != text:
        target.write_bytes(converted.encode("utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def create(args):
    android, ios = app_config("android"), app_config("ios")
    table = rename_table(args, android, ios)
    output = args.output

    def convert(text):
        text = rename(text, table)
        text = text.replace("Production notes app for Android and iOS.", f"{args.name} for Android and iOS.")
        return re.sub(r"/Users/[^/\s'\"]+/[^\s'\"]*/HarnessLens", "HarnessLens", text)

    output.mkdir(parents=True, exist_ok=True)
    add_harness(output, args.harness_url or git("remote", "get-url", "origin"))
    for prefix, source, wanted in (("", "", COMMON), *((f"{p}/", f"platforms/{p}/", PLATFORM) for p in PLATFORMS)):
        for name in tracked(ROOT):
            inner = name[len(source):]
            if name.startswith(source) and under(inner, wanted) and inner not in EXAMPLE_ONLY and (ROOT / name).is_file():
                copy(ROOT / name, output / prefix / inner, convert)
    for platform in PLATFORMS:
        copy(ROOT / f"platforms/{platform}/gitignore.template", output / platform / ".gitignore", convert)

    starters = ROOT / STARTERS
    for source in sorted(p for p in starters.rglob("*") if p.is_file()):
        copy(source, output / source.relative_to(starters), lambda text: text.replace("{{PRODUCT}}", args.name))
    copy(ROOT / "harness/templates/product-spec-template.md", output / "docs/product/product.md",
         lambda text: text.replace("# Product — <name>", f"# Product — {args.name}"))
    write_json(output / "UX/design-tool.json", {
        "version": 1, "tool": args.design_tool, "source": DESIGN_SOURCES[args.design_tool],
        **({"canvas": ""} if args.design_tool == "claude-design" else {}),
        "notes": "The ui-design-tool skill reads this file and loads only the matching adapter."})
    write_json(output / "android/harness/app.json", {
        "app_package": args.android_package, "journey_areas": {},
        "navigation": {"route_names": [], "encoded_arguments": [], "required_arguments": {}, "optional_arguments": {}}})
    write_json(output / "ios/harness/app.json", {
        "app_target": args.ios_target, "simulator": args.ios_simulator,
        "coverage_optional_excluded_targets": [], "journey_areas": {}})


def verify(output, args):
    """Problems that would leave the new project tied to the example app or unable to load its harness."""
    android, ios = app_config("android"), app_config("ios")
    synced = subprocess.run([sys.executable, "-B", "harness/scripts/sync-agent-skills.py"], cwd=output,
                            capture_output=True, text=True)
    if synced.returncode:
        return [f"sync-agent-skills.py: {(synced.stderr or synced.stdout).strip()}"]
    new = name_forms(args.android_package, args.ios_target)
    # A new name may itself contain the old one (the old one plus a suffix), so remove the new names first.
    names = [old for old, chosen in zip(name_forms(android["app_package"], ios["app_target"]), new) if old != chosen]
    problems = []
    for path in sorted(output.rglob("*")):
        if path.relative_to(output).parts[0] in (".git", "harness-core"):
            continue
        if path.is_symlink():
            if not path.exists():
                problems.append(f"{path.relative_to(output)}: broken link")
            continue
        if not path.is_file():
            continue
        text = path.read_bytes().decode("utf-8", "ignore")
        for name in new:
            text = text.replace(name, "")
        problems += [f"{path.relative_to(output)}: still contains '{name}'" for name in names if name in text]
    checks = [["harness/scripts/sync-agent-skills.py", "--check"]]
    checks += [["harness/scripts/resolve-rules.py", "--platform", p, "ARCH", "TEST"] for p in PLATFORMS]
    checks += [["harness/scripts/lib/harness_platform.py", p, "get", "NAME"] for p in PLATFORMS]
    for command in checks:
        result = subprocess.run([sys.executable, "-B", *command], cwd=output, capture_output=True, text=True)
        if result.returncode:
            problems.append(f"{' '.join(command)}: {(result.stderr or result.stdout).strip()}")
    return problems


def parse(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, required=True, help="new or empty folder, outside this repository")
    parser.add_argument("--name", required=True, help="product name, for example \"Acme Tasks\"")
    parser.add_argument("--android-package", required=True, help="for example com.acme.tasks")
    parser.add_argument("--ios-target", required=True, help="Xcode app target, project and scheme name")
    parser.add_argument("--ios-simulator", default="iPhone 16e", help="default: %(default)s (390 pt wide)")
    parser.add_argument("--design-tool", choices=DESIGN_SOURCES, default="pen.dev", help="default: %(default)s")
    parser.add_argument("--harness-url", help="submodule URL; default: this repository's origin")
    args = parser.parse_args(argv)
    args.output = args.output.expanduser().resolve()
    if not re.fullmatch(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+", args.android_package):
        parser.error("--android-package must look like com.acme.tasks")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", args.ios_target):
        parser.error("--ios-target must be letters, digits and underscores")
    if not args.name.strip() or re.search(r'[\n"\\]', args.name):
        parser.error("--name must be one nonempty line without quotes or backslashes")
    if args.output.is_relative_to(ROOT) or ROOT.is_relative_to(args.output):
        parser.error("--output must be outside this repository")
    if args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir())):
        parser.error(f"--output must be a new or empty folder: {args.output}")
    return args


def main(argv):
    args = parse(argv)
    try:
        create(args)
        problems = verify(args.output, args)
    except (SetupError, OSError, KeyError, ValueError) as error:
        problems = [str(error)]
    if problems:
        print("\n".join(f"FAIL: {problem}" for problem in problems), file=sys.stderr)
        print(f"The files written so far are in {args.output}.", file=sys.stderr)
        return 1
    print(f"Created {args.name} in {args.output}. Next: follow 'Finish the setup' in its README.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
