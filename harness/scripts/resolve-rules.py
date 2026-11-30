#!/usr/bin/env python3
"""Resolve rule IDs to rule files through .agents/project-rules.yml.

Usage (from the common root, mobile-harness-engineering):
  python3 harness/scripts/resolve-rules.py --platform android IMPL L10N
  python3 harness/scripts/resolve-rules.py --list [--platform ios]
  python3 harness/scripts/resolve-rules.py --check

Resolution prints one path per line, relative to the common root, in reading order:
common file first, then the app file for split rules. It fails loudly on an unknown ID,
a platform or split rule without --platform, or a registered file that does not exist.

--check validates the registry itself: schema, file existence, and that every .md file
under each root is registered exactly once.

The registry is parsed with a dependency-free reader for its documented subset of YAML
(block mappings, two-space indentation, scalar values, # comments).
"""

import argparse
import sys
from pathlib import Path

PLATFORMS = ("android", "ios")
SCOPES = ("common", "platform", "split")
LOADS = ("always", "stage", "conditional")
MATRIX_IDS = ("ARCH", "IMPL", "TEST", "SUI", "L10N", "NAV", "API", "OBS", "ANL", "SEC")


class RegistryError(Exception):
    pass


def parse_registry(text, source):
    """Parse the block-mapping subset of YAML the registry uses into nested dicts."""
    root = {}
    stack = [(-1, root)]
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split(" #", 1)[0].rstrip() if not raw.lstrip().startswith("#") else ""
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent % 2:
            raise RegistryError(f"{source}:{number}: indentation must be a multiple of two spaces")
        key, sep, value = line.strip().partition(":")
        if not sep or not key:
            raise RegistryError(f"{source}:{number}: expected 'key: value' or 'key:'")
        while stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]
        if not isinstance(parent, dict):
            raise RegistryError(f"{source}:{number}: '{key}' is nested under a scalar")
        if key in parent:
            raise RegistryError(f"{source}:{number}: duplicate key '{key}'")
        value = value.strip()
        if value:
            parent[key] = value.strip("'\"")
        else:
            child = {}
            parent[key] = child
            stack.append((indent, child))
    return root


def load_registry(common_root):
    path = common_root / ".agents" / "project-rules.yml"
    if not path.is_file():
        raise RegistryError(f"missing rule registry {path}")
    data = parse_registry(path.read_text(encoding="utf-8"), path)
    if data.get("version") != "1":
        raise RegistryError(f"{path}: version must be 1")
    roots = data.get("roots")
    rules = data.get("rules")
    if not isinstance(roots, dict) or set(roots) != {"common", *PLATFORMS}:
        raise RegistryError(f"{path}: roots must define exactly common, android, and ios")
    if not isinstance(rules, dict) or not rules:
        raise RegistryError(f"{path}: rules must be a non-empty mapping")
    for rule_id, rule in rules.items():
        validate_rule(path, rule_id, rule)
    missing_matrix = [rule_id for rule_id in MATRIX_IDS if rules.get(rule_id, {}).get("matrix") != "true"]
    if missing_matrix:
        raise RegistryError(f"{path}: Rule Applicability IDs must be registered with matrix: true: {', '.join(missing_matrix)}")
    extra_matrix = [rule_id for rule_id, rule in rules.items() if rule.get("matrix") == "true" and rule_id not in MATRIX_IDS]
    if extra_matrix:
        raise RegistryError(f"{path}: only the ten Rule Applicability IDs may set matrix: true: {', '.join(extra_matrix)}")
    return roots, rules


def validate_rule(path, rule_id, rule):
    if not isinstance(rule, dict):
        raise RegistryError(f"{path}: rule {rule_id} must be a mapping")
    allowed = {"title", "matrix", "scope", "load", "common", *PLATFORMS}
    unknown = set(rule) - allowed
    if unknown:
        raise RegistryError(f"{path}: rule {rule_id} has unknown keys: {', '.join(sorted(unknown))}")
    for key in ("title", "matrix", "scope", "load"):
        if key not in rule:
            raise RegistryError(f"{path}: rule {rule_id} is missing '{key}'")
    if rule["matrix"] not in ("true", "false"):
        raise RegistryError(f"{path}: rule {rule_id} matrix must be true or false")
    if rule["scope"] not in SCOPES:
        raise RegistryError(f"{path}: rule {rule_id} scope must be one of {', '.join(SCOPES)}")
    if rule["load"] not in LOADS:
        raise RegistryError(f"{path}: rule {rule_id} load must be one of {', '.join(LOADS)}")
    wants_common = rule["scope"] in ("common", "split")
    wants_platform = rule["scope"] in ("platform", "split")
    if wants_common != ("common" in rule):
        raise RegistryError(f"{path}: rule {rule_id} scope {rule['scope']} {'requires' if wants_common else 'forbids'} a common file")
    for platform in PLATFORMS:
        if wants_platform != (platform in rule):
            raise RegistryError(
                f"{path}: rule {rule_id} scope {rule['scope']} {'requires' if wants_platform else 'forbids'} an {platform} file"
            )


def rule_files(roots, rule, platform):
    """Registered files for one rule, in reading order, as (root key, relative path)."""
    files = []
    if "common" in rule:
        files.append(("common", f"{roots['common']}/{rule['common']}"))
    if rule["scope"] in ("platform", "split"):
        targets = [platform] if platform else list(PLATFORMS)
        files.extend((target, f"{roots[target]}/{rule[target]}") for target in targets)
    return files


def resolve(common_root, roots, rules, rule_ids, platform):
    paths = []
    for rule_id in rule_ids:
        rule = rules.get(rule_id)
        if rule is None:
            raise RegistryError(f"unknown rule ID {rule_id}; registered IDs: {', '.join(rules)}")
        if rule["scope"] != "common" and not platform:
            raise RegistryError(f"rule {rule_id} has {rule['scope']} scope; pass --platform android or --platform ios")
        for _, relative in rule_files(roots, rule, platform):
            if not (common_root / relative).is_file():
                raise RegistryError(f"rule {rule_id} resolves to missing file {relative}")
            if relative not in paths:
                paths.append(relative)
    return paths


def check(common_root, roots, rules):
    problems = []
    registered = {}
    for rule_id, rule in rules.items():
        for root_key, relative in rule_files(roots, rule, None):
            registered.setdefault(relative, []).append(rule_id)
            if not (common_root / relative).is_file():
                problems.append(f"rule {rule_id} registers missing file {relative}")
    for relative, owners in registered.items():
        if len(owners) > 1:
            problems.append(f"{relative} is registered by more than one rule: {', '.join(owners)}")
    for root_key, root in roots.items():
        directory = common_root / root
        if not directory.is_dir():
            if root_key == "common":
                problems.append(f"common rule root {root} does not exist")
                continue
            # A platform submodule that is not checked out cannot be validated; fail loudly.
            problems.append(f"{root_key} rule root {root} does not exist (is the {root_key} submodule checked out?)")
            continue
        for path in sorted(directory.glob("*.md")):
            relative = f"{root}/{path.name}"
            if relative not in registered:
                problems.append(f"{relative} is not registered in .agents/project-rules.yml")
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("rule_ids", nargs="*", metavar="ID")
    parser.add_argument("--platform", choices=PLATFORMS)
    parser.add_argument("--list", action="store_true", help="print every rule with its scope, load, and files")
    parser.add_argument("--check", action="store_true", help="validate the registry against the rule roots")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2],
                        help="common root (default: this script's repository)")
    args = parser.parse_args()
    common_root = args.root.resolve()

    try:
        roots, rules = load_registry(common_root)
        if args.check:
            problems = check(common_root, roots, rules)
            for problem in problems:
                print(f"FAIL: {problem}", file=sys.stderr)
            if problems:
                return 1
            print(f"PASS: {len(rules)} rules registered; every rule file is registered exactly once.")
            return 0
        if args.list:
            for rule_id, rule in rules.items():
                files = ", ".join(relative for _, relative in rule_files(roots, rule, args.platform))
                print(f"{rule_id}\t{rule['scope']}\t{rule['load']}\t{rule['title']}\t{files}")
            return 0
        if not args.rule_ids:
            parser.error("pass one or more rule IDs, --list, or --check")
        for path in resolve(common_root, roots, rules, args.rule_ids, args.platform):
            print(path)
        return 0
    except RegistryError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
