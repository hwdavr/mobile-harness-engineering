#!/usr/bin/env python3
"""Promote a reviewed OpenPencil candidate and refresh rigorous UX evidence."""

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from slice_plan import section  # noqa: E402


def checked_path(root, path):
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"path is outside {root}: {path}")
    return resolved


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def atomic_write(path, data):
    mode = stat.S_IMODE(path.stat().st_mode)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as temp:
        temp_path = Path(temp.name)
        try:
            temp.write(data)
            temp.close()
            temp_path.chmod(mode)
            temp_path.replace(path)
        finally:
            temp_path.unlink(missing_ok=True)


def review_states(workspace, contract, source, candidate, platforms):
    body = section(contract, "Screen States")
    if not body:
        raise ValueError("UI_contract.md needs a Screen States table")
    lines = body.splitlines(keepends=True)
    table_rows = [index for index, line in enumerate(lines) if line.startswith("|")]
    if len(table_rows) < 3:
        raise ValueError("Screen States table needs at least one state")

    def cells(line):
        return line.rstrip().split("|")[1:-1]

    names = [cell.strip() for cell in cells(lines[table_rows[0]])]
    source_column = names.index("Design source")
    states = {}
    required_platforms = set()
    for index in table_rows[2:]:
        fields = cells(lines[index])
        if len(fields) != len(names):
            raise ValueError("Screen States contains an incomplete row")
        row = {key: value.strip().strip("`") for key, value in zip(names, fields)}
        platform = row.get("Platform", "both")
        if platform not in {"both", "android", "ios"}:
            raise ValueError(f"unknown Screen States platform: {platform}")
        if platform != "both":
            required_platforms.add(platform)
        if row["Design source"] not in {source, candidate}:
            if row["Design source"].lower() == "pending":
                raise ValueError(f"pending design reference: {row['State ID']}")
            continue
        image = Path(row["Design image"])
        if image.is_absolute() or not image.parts or image.parts[0] != "design" or image.suffix != ".png":
            raise ValueError(f"expected a PNG under design/: {image}")
        image = checked_path(workspace / "design", Path(*image.parts[1:]))
        if image in states:
            raise ValueError(f"duplicate design export: {image}")
        node = row["Design node ID"]
        if row["Design node role"] != "screen-frame" or not re.fullmatch(r"[\w:-]+", node):
            raise ValueError(f"invalid frame reference: {row['State ID']}")
        states[image] = node
        if row["Design source"] == candidate:
            fields[source_column] = f" {source} "
            lines[index] = "|" + "|".join(fields) + "|\n"
    if required_platforms - set(platforms):
        raise ValueError("pass each platform named in the Screen States table")
    if not states:
        raise ValueError("no contract states use the candidate or canonical source")
    return states, contract.replace(body, "".join(lines), 1)


def run(log, label, command):
    with log.open("a", encoding="utf-8") as output:
        print(f"\n{label}: {command!r}", file=output, flush=True)
        result = subprocess.run(command, stdout=output, stderr=subprocess.STDOUT, check=False)
        print(f"Exit: {result.returncode}", file=output)
    if result.returncode:
        raise ValueError(f"{label} exited {result.returncode}; see {log}")


def promote(args):
    root = Path.cwd()
    workspace = checked_path(root, args.workspace)
    if workspace.parent != root / ".scratch" or not workspace.is_dir():
        raise ValueError("workspace must be an existing feature directory under .scratch/")
    source = checked_path(root, args.source)
    candidate = checked_path(root, args.candidate)
    config = json.loads((root / "UX/design-tool.json").read_text())
    source_ref = source.relative_to(root).as_posix()
    candidate_ref = candidate.relative_to(root).as_posix()
    if config.get("tool") != "openpencil" or config.get("source") != source_ref:
        raise ValueError("--source must be the canonical OpenPencil source in UX/design-tool.json")
    if source == candidate or source.suffix != ".fig" or candidate.suffix != ".fig":
        raise ValueError("source and candidate must be distinct .fig files")

    candidate_bytes = candidate.read_bytes()
    if sha256(candidate_bytes) != args.candidate_sha256:
        raise ValueError("candidate SHA-256 differs from the reviewed SHA-256")
    source_hash = sha256(source.read_bytes())
    if source_hash not in {args.source_sha256, args.candidate_sha256}:
        raise ValueError("canonical SHA-256 differs from both baseline and reviewed candidate")

    contract_path = workspace / "UI_contract.md"
    contract = contract_path.read_text(encoding="utf-8")
    if not re.search(r"^\*\*Reference status\*\*: Approved — [^\n]+, \d{4}-\d{2}-\d{2}$", contract, re.M):
        raise ValueError("record explicit design approval in UI_contract.md before promotion")
    states, canonical_contract = review_states(workspace, contract, source_ref, candidate_ref, args.platform)
    if shutil.which("openpencil") is None:
        raise ValueError("OpenPencil CLI is unavailable")

    logs = workspace / "evidence/openpencil-promotion"
    logs.mkdir(parents=True, exist_ok=True)
    reviewed_pngs = logs / f"reviewed-pngs-{args.candidate_sha256}.json"
    if not reviewed_pngs.exists():
        reviewed_pngs.write_text(json.dumps({image.relative_to(workspace).as_posix(): sha256(image.read_bytes())
                                            for image in states if image.is_file()}, indent=2) + "\n")
    reviewed_hashes = json.loads(reviewed_pngs.read_text())
    export_log = logs / "exports.log"
    export_log.write_text(f"Baseline SHA-256: {args.source_sha256}\nCandidate SHA-256: {args.candidate_sha256}\n")
    if sha256(source.read_bytes()) != source_hash:
        raise ValueError("canonical source changed during promotion preflight")
    if source_hash != args.candidate_sha256:
        atomic_write(source, candidate_bytes)
    run(export_log, "Reopen canonical source", ["openpencil", "info", source_ref])

    scripts = root / "harness/scripts"
    matching_exports = 0
    with tempfile.TemporaryDirectory(dir=workspace, prefix=".promotion-") as staged:
        outputs = []
        for index, (image, node) in enumerate(states.items()):
            png = Path(staged) / f"{index}.png"
            layout = png.with_suffix(".layout.json")
            run(export_log, f"Export {image.name}",
                ["openpencil", "export", source_ref, "--node", node, "-s", "1", "-o", str(png)])
            if not png.is_file() or not png.stat().st_size:
                raise ValueError(f"no PNG produced for {image.name}; see {export_log}")
            matches_review = reviewed_hashes.get(image.relative_to(workspace).as_posix()) == sha256(png.read_bytes())
            matching_exports += matches_review
            with export_log.open("a", encoding="utf-8") as output:
                print(f"Reviewed PNG byte match for {image}: {matches_review}", file=output)
            run(export_log, f"Extract layout for {image.name}",
                [sys.executable, str(scripts / "design_adapters/openpencil_layout.py"),
                 "--source", source_ref, "--node", node, "--out", str(layout)])
            if json.loads(layout.read_text()).get("source_sha256") != args.candidate_sha256:
                raise ValueError(f"layout SHA-256 differs for {image.name}; see {export_log}")
            outputs.extend([(png, image), (layout, image.with_suffix(".layout.json"))])
        if sha256(source.read_bytes()) != args.candidate_sha256:
            raise ValueError("canonical source changed while regenerating exports")
        if contract_path.read_text(encoding="utf-8") != contract:
            raise ValueError("UI_contract.md changed while regenerating exports")
        for temporary, destination in outputs:
            destination.parent.mkdir(parents=True, exist_ok=True)
            temporary.replace(destination)
        atomic_write(contract_path, canonical_contract.encode("utf-8"))

    platforms = list(dict.fromkeys(args.platform))
    for platform in platforms:
        gate_log = logs / f"ux-{platform}.log"
        gate_log.write_text("")
        run(gate_log, f"{platform} UX gate",
            ["bash", str(scripts / "check-stage-artifacts.sh"), "--platform", platform,
             "harness-planning", "ux-design", str(workspace)])
    print(f"PASS: {len(states)} canonical exports and layouts ({matching_exports} PNG byte matches); "
          f"UX gates: {', '.join(platforms)}. Logs: {logs}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    for label in ("source", "candidate"):
        parser.add_argument(f"--{label}", required=True, type=Path)
        parser.add_argument(f"--{label}-sha256", required=True)
    parser.add_argument("--platform", required=True, action="append", choices=("android", "ios"))
    args = parser.parse_args()
    if not all(re.fullmatch(r"[a-f0-9]{64}", digest) for digest in (args.source_sha256, args.candidate_sha256)):
        parser.error("SHA-256 values must each be 64 lowercase hexadecimal characters")
    try:
        promote(args)
    except (OSError, ValueError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
