#!/usr/bin/env python3
"""Search a local Graphify cache, with ripgrep as the source fallback."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(os.path.abspath(__file__)).parents[2].resolve()
REGISTRY = ROOT / "harness" / "tools" / "registry.yaml"
EXCLUDED = ("Build", "build", "DerivedData", "Pods", "node_modules", "graphify-out", ".scratch", ".qa-artifacts")
RG_SCOPE = [option for name in EXCLUDED for option in ("--glob", f"!**/{name}/**")]


def run(command, scope, **kwargs):
    env = {**os.environ, "GRAPHIFY_NO_AUTO_REFRESH": "1", "GRAPHIFY_BACKEND": "none"}
    return subprocess.run(command, cwd=scope, env=env, timeout=kwargs.pop("timeout", 30), **kwargs)


def graphify_config():
    result = run(
        ["ruby", "-ryaml", "-rjson", "-e",
         'puts JSON.generate(YAML.safe_load(File.read(ARGV.fetch(0))).dig("tools", "graphify"))',
         str(REGISTRY)],
        ROOT, capture_output=True, text=True,
    )
    if result.returncode:
        raise RuntimeError("cannot read tools.graphify in harness/tools/registry.yaml")
    config = json.loads(result.stdout)
    if not isinstance(config, dict) or not isinstance(config.get("enabled"), bool):
        raise RuntimeError("tools.graphify.enabled must be a boolean in harness/tools/registry.yaml")
    return config


def fingerprint(scope):
    """Fingerprint the visible file inventory without reopening every source file."""
    files = run(["rg", "--files", "-0", *RG_SCOPE], scope, capture_output=True)
    if files.returncode not in (0, 1):
        raise RuntimeError("could not enumerate index inputs")
    paths = set(filter(None, files.stdout.split(b"\0")))
    paths.update(os.fsencode(name) for name in (".graphifyignore", ".graphifyrc", ".gitignore")
                 if (scope / name).is_file())
    digest = hashlib.sha256()
    for raw in sorted(paths):
        stat = (scope / os.fsdecode(raw)).stat()
        digest.update(raw + b"\0")
        digest.update(f"{stat.st_size}:{stat.st_mtime_ns}:{stat.st_ctime_ns}\n".encode())
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", default=".", help="Directory relative to the harness root")
    parser.add_argument("--refresh", action="store_true", help="Build or incrementally refresh the AST index")
    parser.add_argument("--export-html", action="store_true", help="Export the current index as interactive HTML")
    parser.add_argument("--mode", choices=("query", "def", "callers", "callees", "affected"), default="query")
    parser.add_argument("--literal", help="Source search term for natural language queries")
    parser.add_argument("term", nargs="?")
    args = parser.parse_args()
    scope = (ROOT / args.scope).resolve()
    if not scope.is_dir() or not scope.is_relative_to(ROOT):
        parser.error("--scope must be a directory within the harness checkout")
    if not (args.term or args.refresh or args.export_html):
        parser.error("provide a search term, --refresh, or --export-html")
    if args.term and args.export_html:
        parser.error("--export-html cannot be combined with a search term")

    cache_key = hashlib.sha256(os.fsencode(scope.relative_to(ROOT))).hexdigest()[:20]
    output = ROOT / ".scratch" / "graphify-cache" / cache_key
    graph = output / "graphify-out" / "graph.json"
    stamp = output / "source-fingerprint"
    try:
        config = graphify_config()
        if not config["enabled"]:
            raise RuntimeError("disabled (set tools.graphify.enabled to true in harness/tools/registry.yaml)")
        node_limit = config.get("html_node_limit", 10_000)
        if args.export_html and (type(node_limit) is not int or node_limit < 1):
            raise RuntimeError("tools.graphify.html_node_limit must be a positive integer")
        version = run(["graphify", "--version"], scope, capture_output=True, check=True)
        before = fingerprint(scope)
        version_id = version.stdout.hex()
        if args.refresh:
            output.mkdir(parents=True, exist_ok=True)
            stamp.unlink(missing_ok=True)
            excludes = [option for name in EXCLUDED for option in ("--exclude", f"{name}/")]
            run(["graphify", "extract", ".", "--code-only", "--out", str(output), *excludes],
                scope, check=True, timeout=600, stdout=sys.stderr)
            if not graph.is_file() or before != fingerprint(scope):
                raise RuntimeError("index missing or source changed while indexing")
            stamp.write_text(f"{version_id}:{before}", encoding="utf-8")
        if (not graph.is_file() or not stamp.is_file()
                or stamp.read_text(encoding="utf-8") != f"{version_id}:{before}"):
            raise RuntimeError("index missing or stale (run --refresh)")
        if args.export_html:
            html = graph.with_name("graph.html")
            run(["graphify", "export", "html", "--graph", str(graph),
                 "--output", str(html), "--node-limit", str(node_limit)], scope, check=True)
            print(f"Graphify HTML: {html.relative_to(ROOT)}")
            return 0
        if not args.term:
            print(f"Graphify index ready for {args.scope}")
            return 0
        options = ["--budget", "800"] if args.mode == "query" else []
        result = run(["graphify", args.mode, args.term, "--graph", str(graph), *options],
                     scope, capture_output=True, text=True, check=True)
        if not result.stdout.strip():
            raise RuntimeError("empty graph response")
        print("Graphify AST leads; verify every claim in source before using it as evidence.")
        print(result.stdout[:6000], end="\n")
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"Graphify unavailable: {exc}", file=sys.stderr)
        if not args.term:
            return 2
    try:
        print("Source fallback (literal matches):", file=sys.stderr)
        return run(["rg", "--line-number", "--fixed-strings", *RG_SCOPE, "--",
                    args.literal or args.term, "."], scope).returncode
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"Source search unavailable: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
