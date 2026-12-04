#!/usr/bin/env python3
"""Verify a design candidate in one call: reopen, export state frames, lint, and structural diff.

Usage:
  design_check.py --candidate <candidate.fig|.pen> --source <source.fig|.pen> --node <id> [--node <id>...]
                  --out <artifact-dir> [--allowlist <reviewed-hunks.json>] [--tool openpencil|pen.dev]
                  [--variant <variant-node>=<base-node>...]

The tool comes from UX/design-tool.json unless --tool is given, and the files' extension must match
it (.fig = openpencil, .pen = pen.dev). Each adapter uses only its own tool on its own files:

  step     openpencil                                   pen.dev
  reopen   openpencil info                              pen interactive --in (the export session)
  export   openpencil export --node -s 1                execute Export(ids, "png", dir, {scale: 1})
  lint     openpencil lint --json, new findings only    unavailable (pen.dev has no lint)
  diff     openpencil diff files --json; with           JSON compare of the two .pen node trees;
           --allowlist, check-openpencil-preservation   with --allowlist, every change must be listed

Prints one line per step and writes details to <out>: <node>.png per frame, lint.json, diff.json,
design-check.json. Step results: PASS, FAIL, UNAVAILABLE (could not run; never a pass), REVIEW
(diff has hunks and no --allowlist was given yet).
Exit codes: 0 all PASS; 3 only REVIEW besides PASS; 1 any FAIL or UNAVAILABLE; 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / "UX/design-tool.json"
PRESERVATION = ROOT / "harness/scripts/check-openpencil-preservation.py"
TOOLS = {"openpencil": ".fig", "pen.dev": ".pen"}
EXIT = {"PASS": 0, "REVIEW": 3}


def safe(node: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", node)


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, text=True, capture_output=True, **kw)


class Step:
    def __init__(self, name: str, status: str, detail: str):
        self.name, self.status, self.detail = name, status, detail


# --- openpencil ------------------------------------------------------------------------------

FRAMES_JS = """
const out = {};
for (const id of %s) {
  const n = figma.getNodeById(id);
  out[id] = n ? {name: n.name, top: !!n.parent && ['PAGE', 'CANVAS'].includes(n.parent.type)} : null;
}
return JSON.stringify(out);
"""


def op_frames(fig: Path, nodes: list[str]) -> dict:
    r = run(["openpencil", "eval", str(fig), "--stdin"], input=FRAMES_JS % json.dumps(nodes))
    if r.returncode:
        raise RuntimeError(f"openpencil eval failed on {fig}: {(r.stdout + r.stderr).strip()[:300]}")
    return json.loads(json.loads(r.stdout.strip()))


def op_lint(fig: Path, out: Path) -> dict:
    # Write to a file: piped `lint --json` output is cut at 65,535 bytes.
    with out.open("w") as fh:
        r = subprocess.run(["openpencil", "lint", str(fig), "--json"], stdout=fh, stderr=subprocess.PIPE, text=True)
    try:
        return json.loads(out.read_text())
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"openpencil lint gave unreadable JSON for {fig} (exit {r.returncode}): {exc}")


def lint_keys(report: dict, frame_names: set[str], alias: dict[str, str] | None = None) -> set[tuple]:
    """Findings inside the checked frames, keyed without node ids (ids may be regenerated).

    `alias` maps a variant frame's name to its base frame's name, so a finding the variant inherits
    from its base keys the same as the base's finding in the source.
    """
    alias = alias or {}
    keys = set()
    for m in report.get("messages", []):
        path = list(m.get("nodePath") or ())
        if len(path) > 1 and path[1] in frame_names:
            path[1] = alias.get(path[1], path[1])
            keys.add((m.get("ruleId"), tuple(path), m.get("message")))
    return keys


def check_openpencil(a: argparse.Namespace) -> list[Step]:
    steps = []
    info = run(["openpencil", "info", str(a.candidate)])
    if info.returncode:
        return [Step("reopen", "FAIL", f"openpencil info cannot open {a.candidate}: {info.stderr.strip()[:200]}")]
    steps.append(Step("reopen", "PASS", f"{a.candidate} opens"))

    try:
        frames = op_frames(a.candidate, a.node)
    except RuntimeError as exc:
        return steps + [Step("export", "FAIL", str(exc))]
    bad = [n for n, f in frames.items() if not f or not f["top"]]
    if bad:
        return steps + [Step("export", "FAIL", f"not a top-level frame in the candidate: {', '.join(bad)}")]
    pngs, errors = [], []
    for node in a.node:
        png = a.out / f"{safe(node)}.png"
        png.unlink(missing_ok=True)
        r = run(["openpencil", "export", str(a.candidate), "--node", node, "-s", "1", "-o", str(png)])
        if r.returncode or not png.is_file():
            errors.append(f"{node}: {(r.stdout + r.stderr).strip()[:150] or 'no PNG written'}")
        else:
            pngs.append(png)
    steps.append(Step("export", "FAIL", "; ".join(errors)) if errors else
                 Step("export", "PASS", f"{len(pngs)} PNG(s) at scale 1; view them: {' '.join(map(str, pngs))}"))

    names = {f["name"] for f in frames.values()}
    alias = {}
    if a.variant:
        try:
            pairs = dict(v.split("=", 1) for v in a.variant)
            bases = op_frames(a.source, list(pairs.values()))
        except (ValueError, RuntimeError) as exc:
            return steps + [Step("lint", "FAIL", f"--variant must be <variant-node>=<base-node> with the base in "
                                                 f"the source: {exc}")]
        missing = [b for b, f in bases.items() if not f]
        if missing or any(v not in frames for v in pairs):
            return steps + [Step("lint", "FAIL", f"--variant nodes not found: variant must be a checked --node, "
                                                 f"base must exist in the source ({', '.join(missing) or 'variant'})")]
        alias = {frames[v]["name"]: bases[b]["name"] for v, b in pairs.items()}
    try:
        before = lint_keys(op_lint(a.source, a.out / "lint-source.json"), names | set(alias.values()))
        after = lint_keys(op_lint(a.candidate, a.out / "lint.json"), names, alias)
    except RuntimeError as exc:
        steps.append(Step("lint", "UNAVAILABLE", str(exc)))
    else:
        new = sorted(after - before)
        # A variant's `hide` changes are meant to leave hidden layers; make_variants.py already proved
        # that visibility differs from the base only on the contract's hide targets.
        hidden = [k for k in new if k[0] == "no-hidden-layers" and k[1][1] in set(alias.values())]
        new = [k for k in new if k not in hidden]
        (a.out / "lint-new.json").write_text(json.dumps(
            [{"ruleId": r, "nodePath": list(p), "message": m} for r, p, m in new], indent=2))
        steps.append(Step("lint", "FAIL", f"{len(new)} new finding(s) in checked frames; see "
                                          f"{a.out / 'lint-new.json'} (first: {new[0][0]} at "
                                          f"{'/'.join(new[0][1])}: {new[0][2]})") if new else
                     Step("lint", "PASS", f"no new findings in checked frames ({len(after) - len(hidden)} pre-existing"
                                          + (f", {len(hidden)} hidden layer(s) from variant hide changes" if hidden else "")
                                          + ")"))

    diff_path = a.out / "diff.json"
    with diff_path.open("w") as fh:
        r = subprocess.run(["openpencil", "diff", "files", str(a.source), str(a.candidate), "--json"],
                           stdout=fh, stderr=subprocess.PIPE, text=True)
    try:
        diff = json.loads(diff_path.read_text())
    except json.JSONDecodeError:
        return steps + [Step("diff", "UNAVAILABLE", f"openpencil diff files gave no JSON (exit {r.returncode}): "
                                                    f"{r.stderr.strip()[:200]}")]
    hunks = re.findall(r"^@@ .*$", diff.get("diff") or "", flags=re.M)
    steps.append(diff_step(hunks, diff_path, a, lambda: run(
        [sys.executable, str(PRESERVATION), "--before-archive", str(a.source), "--after-archive",
         str(a.candidate), "--diff", str(diff_path), "--allowlist", str(a.allowlist)])))
    return steps


# --- pen.dev ---------------------------------------------------------------------------------

def pen_index(doc: dict) -> dict[str, dict]:
    """id -> {path, parent, props} for every node of a .pen document."""
    index = {}

    def walk(node: dict, path: str, parent: str | None):
        here = f"{path}/{node.get('name') or node.get('type')}"
        props = {k: v for k, v in node.items() if k != "children"}
        index[node["id"]] = {"path": here, "parent": parent, "props": props}
        for child in node.get("children", []):
            walk(child, here, node["id"])

    for top in doc.get("children", []):
        walk(top, "", None)
    return index


def pen_diff(source: dict, candidate: dict) -> list[dict]:
    before, after = pen_index(source), pen_index(candidate)
    hunks = []
    for nid in sorted(set(before) | set(after)):
        b, c = before.get(nid), after.get(nid)
        if b and not c:
            hunks.append({"hunk": f"@@ {b['path']} #{nid}", "change": "removed"})
        elif c and not b:
            hunks.append({"hunk": f"@@ {c['path']} #{nid}", "change": "added", "parent": c["parent"]})
        else:
            keys = sorted(k for k in set(b["props"]) | set(c["props"]) if b["props"].get(k) != c["props"].get(k))
            if b["parent"] != c["parent"]:
                keys.append("<parent>")
            if keys:
                hunks.append({"hunk": f"@@ {c['path']} #{nid}", "change": "changed",
                              "properties": {k: [b["props"].get(k), c["props"].get(k)] for k in keys
                                             if k != "<parent>"}, "moved": b["parent"] != c["parent"]})
    return hunks


def check_pen(a: argparse.Namespace) -> list[Step]:
    steps = []
    try:
        candidate = json.loads(a.candidate.read_text())
        source = json.loads(a.source.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        return [Step("reopen", "FAIL", f"cannot read .pen JSON: {exc}")]
    tops = {n["id"]: n.get("name") for n in candidate.get("children", [])}
    bad = [n for n in a.node if n not in tops]
    if bad:
        return [Step("reopen", "PASS", f"{a.candidate} parses"),
                Step("export", "FAIL", f"not a top-level frame in the candidate: {', '.join(bad)}")]

    # One pen session reopens the candidate and exports every frame (each call uses pen.dev quota).
    with tempfile.TemporaryDirectory(prefix="design-check-") as tmp:
        for node in a.node:
            (a.out / f"{node}.png").unlink(missing_ok=True)
        export = json.dumps(f"Export({json.dumps(a.node)}, \"png\", {json.dumps(str(a.out))}, {{scale: 1}})")
        script = f"execute({{ input: {export} }})\nexit()\n"
        r = run(["pen", "interactive", "--in", str(a.candidate), "--out", str(Path(tmp) / "reopen.pen")],
                input=script, timeout=600)
    log = r.stdout + r.stderr
    (a.out / "pen-export.log").write_text(log)
    # pen exits 0 even when a call fails: read the log.
    # Match pen's own failure lines only: font fetches and its usage-gate warning also print errors.
    opened = not re.search(r"Failed to open document|Error loading scene graph", log)
    failed = re.search(r"Failed to open document[^\n]*|Failed to execute[^\n]*", log)
    steps.append(Step("reopen", "PASS", f"{a.candidate} opens in a fresh pen session") if opened else
                 Step("reopen", "FAIL", f"pen cannot open {a.candidate}: {failed.group(0) if failed else 'see log'}"))
    missing = [n for n in a.node if not (a.out / f"{n}.png").is_file()]
    fonts = sorted(set(re.findall(r"Failed to load font family '([^']+?)(?:-\d+)?'", log)))
    if not opened:
        steps.append(Step("export", "UNAVAILABLE", "the candidate did not open"))
    elif r.returncode or (failed and "Failed to execute" in failed.group(0)):
        steps.append(Step("export", "FAIL", f"pen Export failed (exit {r.returncode}): "
                                            f"{failed.group(0) if failed else log.strip()[-200:]}"))
    elif missing:
        steps.append(Step("export", "FAIL", f"no PNG written for {', '.join(missing)}; see {a.out / 'pen-export.log'}"))
    elif fonts:
        steps.append(Step("export", "FAIL", f"fonts did not load ({', '.join(fonts)}), so text is not rendered; "
                                            "pen.dev downloads fonts from fonts.gstatic.com with Node's fetch, which "
                                            "bypasses sandbox proxies: run this check outside the sandbox"))
    else:
        pngs = " ".join(str(a.out / f"{n}.png") for n in a.node)
        steps.append(Step("export", "PASS", f"{len(a.node)} PNG(s) at scale 1; view them: {pngs}"))

    steps.append(Step("lint", "UNAVAILABLE", "pen.dev has no lint command; review the exported PNGs"))

    hunks = pen_diff(source, candidate)
    diff_path = a.out / "diff.json"
    diff_path.write_text(json.dumps({"changed": bool(hunks), "hunks": hunks}, indent=2))

    def allowlisted():
        allowed = set(json.loads(a.allowlist.read_text()))
        extra = [h["hunk"] for h in hunks if h["hunk"] not in allowed]
        return subprocess.CompletedProcess([], 1 if extra else 0, "",
                                           f"unreviewed change(s): {'; '.join(extra[:5])}" if extra else "")

    steps.append(diff_step([h["hunk"] for h in hunks], diff_path, a, allowlisted))
    return steps


# --- shared ----------------------------------------------------------------------------------

def diff_step(hunks: list[str], diff_path: Path, a: argparse.Namespace, check) -> Step:
    if not hunks:
        return Step("diff", "PASS", "no structural changes against the source")
    if not a.allowlist:
        return Step("diff", "REVIEW", f"{len(hunks)} hunk(s) in {diff_path}; review them, save the reviewed hunk "
                                      "headers as a JSON array, and rerun with --allowlist <file>")
    r = check()
    if r.returncode:
        return Step("diff", "FAIL", (r.stdout + r.stderr).strip()[:400] or "preservation check failed")
    return Step("diff", "PASS", f"{len(hunks)} hunk(s), all reviewed in {a.allowlist}")


def configured_tool() -> str | None:
    try:
        return json.loads(CONFIG.read_text()).get("tool")
    except (OSError, json.JSONDecodeError):
        return None


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--candidate", required=True, type=Path)
    ap.add_argument("--source", required=True, type=Path)
    ap.add_argument("--node", required=True, action="append", help="top-level screen frame id (repeatable)")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--allowlist", type=Path)
    ap.add_argument("--variant", action="append", metavar="VARIANT=BASE",
                    help="openpencil: a generated variant frame and its base frame's node id (repeatable); the "
                         "variant's lint findings are compared with the base frame's findings in the source")
    ap.add_argument("--tool", choices=sorted(TOOLS), help=f"default: the tool in {CONFIG.relative_to(ROOT)}")
    a = ap.parse_args(argv)

    tool = a.tool or configured_tool()
    if tool not in TOOLS:
        print(f"FAIL: no valid tool in {CONFIG} ({tool!r}); pass --tool openpencil or --tool pen.dev", file=sys.stderr)
        return 2
    for label, path in (("candidate", a.candidate), ("source", a.source)):
        if path.suffix != TOOLS[tool]:
            print(f"FAIL: {label} {path} is not a {TOOLS[tool]} file, but the tool is {tool}; "
                  "never run one tool on the other tool's file", file=sys.stderr)
            return 2
        if not path.is_file():
            print(f"FAIL: {label} {path} does not exist", file=sys.stderr)
            return 2
    if a.allowlist and not a.allowlist.is_file():
        print(f"FAIL: allowlist {a.allowlist} does not exist", file=sys.stderr)
        return 2
    cli = "openpencil" if tool == "openpencil" else "pen"
    if shutil.which(cli) is None:
        print(f"FAIL: the {cli} CLI is not installed; the {tool} check cannot run (never substitute another tool)",
              file=sys.stderr)
        return 1
    a.out.mkdir(parents=True, exist_ok=True)

    steps = check_openpencil(a) if tool == "openpencil" else check_pen(a)
    done = {s.name for s in steps}
    steps += [Step(n, "UNAVAILABLE", "not run: an earlier step failed")
              for n in ("reopen", "export", "lint", "diff") if n not in done]
    statuses = {s.status for s in steps}
    result = "FAIL" if statuses & {"FAIL", "UNAVAILABLE"} else "REVIEW" if "REVIEW" in statuses else "PASS"
    (a.out / "design-check.json").write_text(json.dumps(
        {"tool": tool, "candidate": str(a.candidate), "source": str(a.source), "nodes": a.node, "result": result,
         "steps": [vars(s) for s in steps]}, indent=2))
    print(f"design-check {tool} {a.candidate} ({len(a.node)} frame(s)) -> {a.out}")
    for s in steps:
        print(f"{s.name:7} {s.status:11} {s.detail}")
    print(f"RESULT  {result}")
    return EXIT.get(result, 1)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
