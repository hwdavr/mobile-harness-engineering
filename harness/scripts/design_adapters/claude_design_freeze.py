#!/usr/bin/env python3
"""Copy finished Claude Design screens into the repository, after checking them against the canvas hashes.

Usage: claude_design_freeze.py --download <dir> --listing <canvas-listing.json> --canvas <canvas-url>
         --into UX/claude-design --screen <Name.dc.html> [--screen ...]
         [--font <family> <weight> <normal|italic> <file>] ...

This script has no canvas access: the agent downloads the files first, keeping their canvas paths under
`--download` (`project/...`, `artifact-type/dc-runtime.js`, `_blob/<id>`), and saves the canvas's own file and asset
listings as JSON (`files: [{path, sha256}]`, `assets: [{url, sha256}]`; repeat `--listing` for several).

Each screen is copied with every component, stylesheet and image it uses, byte for byte. Nothing is written when a
file is missing, differs from its canvas hash, or uses a feature approved screens may not contain. `--font` stores a
font file; weight is one number or a range such as "100 900".
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent))
from claude_design_source import (MANIFEST, RUNTIME, RUNTIME_CANVAS_PATH, SCREEN_SUFFIX, DesignError,  # noqa: E402
                                  load_manifest, sha256, used_files)


def canvas_path(path):
    if path == RUNTIME:
        return RUNTIME_CANVAS_PATH
    return path if path.startswith("_blob/") else f"project/{path}"


def canvas_hashes(listings):
    hashes = {}
    for listing in listings:
        try:
            data = json.loads(listing.read_text(encoding="utf-8"))
            entries = [(item["path"], item.get("sha256")) for item in data.get("files", [])]
            entries += [(item["url"].removeprefix("/"), item.get("sha256")) for item in data.get("assets", [])]
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            raise DesignError(f"cannot read the canvas listing {listing}: {error}") from error
        for path, digest in entries:
            if digest and hashes.setdefault(path, digest) != digest:
                raise DesignError(f"the canvas listings disagree about {path}; the canvas changed, download again")
    return hashes


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f".{path.name}.partial")
    partial.write_bytes(data)
    os.replace(partial, path)


def freeze(args):
    hashes, contents = canvas_hashes(args.listing), {}
    root = args.download.resolve()

    def read(path):
        source = canvas_path(path)
        file = (root / source).resolve()
        if not file.is_relative_to(root) or not file.is_file():
            raise DesignError(f"{source} is used by a screen but was not downloaded")
        data = file.read_bytes()
        if source not in hashes:
            raise DesignError(f"{source} has no hash in the canvas listing")
        if sha256(data) != hashes[source]:
            raise DesignError(f"{source} differs from the canvas; download it again")
        contents[path] = data
        return data

    manifest = load_manifest(args.into) if (args.into / MANIFEST).exists() else {"version": 1, "files": {}, "fonts": []}
    if manifest.get("canvas", args.canvas) != args.canvas:
        raise DesignError(f"{args.into / MANIFEST} belongs to another canvas: {manifest['canvas']}")
    manifest["canvas"] = args.canvas

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    requested, uses = set(), {}
    for screen in args.screen:
        if not screen.endswith(SCREEN_SUFFIX):
            raise DesignError(f"a screen is a {SCREEN_SUFFIX} file: {screen}")
        scans = used_files(screen, read)
        uses[screen] = sorted(set(scans) - {screen})
        requested |= {font[0] for item in scans.values() if item for font in item.fonts}

    changed = set()
    for path, data in contents.items():
        entry = manifest["files"].get(path, {})
        if entry.get("sha256") != sha256(data):
            changed.add(path)
            entry = {**entry, "canvas_path": canvas_path(path), "sha256": sha256(data), "frozen_at": now}
        if path in uses:
            entry["uses"] = uses[path]
        manifest["files"][path] = entry

    for family, weight, style, file in args.font:
        file = Path(file)
        if style not in ("normal", "italic") or not re.fullmatch(r"\d{1,4}( \d{1,4})?", weight) or not file.is_file():
            raise DesignError(f"--font needs a family, a weight or range, normal or italic, and a file: {family} {file}")
        if file.suffix.lower() not in (".ttf", ".otf", ".woff", ".woff2") or not re.fullmatch(r"[\w .-]+", family):
            raise DesignError(f"unsupported font family or file type: {family} {file.name}")
        target = f"fonts/{family}-{weight}-{style}{file.suffix.lower()}".replace(" ", "-")
        contents[target] = file.read_bytes()
        manifest["fonts"] = [font for font in manifest["fonts"] if font["file"] != target]
        manifest["fonts"].append({"family": family, "weight": weight, "style": style, "file": target,
                                  "sha256": sha256(contents[target])})

    for path, data in contents.items():
        write(args.into / path, data)
    write(args.into / MANIFEST, (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode())

    stale = sorted(name for name, entry in manifest["files"].items()
                   if entry.get("uses") is not None and ({name, *entry["uses"]} & changed))
    print(f"PASS: {len(args.screen)} screen(s) stored in {args.into} ({len(contents)} files match the canvas or --font)")
    print("Changed, extract and approve again: " + (", ".join(stale) or "none"))
    missing = sorted(requested - {font["family"] for font in manifest["fonts"]})
    if missing:
        print("NOTE: no stored font for " + ", ".join(missing) + "; extraction fails if a screen uses it")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--download", required=True, type=Path)
    parser.add_argument("--listing", required=True, action="append", type=Path)
    parser.add_argument("--canvas", required=True)
    parser.add_argument("--into", required=True, type=Path)
    parser.add_argument("--screen", required=True, action="append")
    parser.add_argument("--font", nargs=4, action="append", default=[], metavar=("FAMILY", "WEIGHT", "STYLE", "FILE"))
    try:
        freeze(parser.parse_args())
    except DesignError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
