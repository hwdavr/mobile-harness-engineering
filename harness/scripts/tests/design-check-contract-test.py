#!/usr/bin/env python3
"""Contract test for harness/scripts/design_adapters/design_check.py.

Invariant: one call reopens a design candidate, exports each state frame, and diffs it
against the source, using only the configured tool on its own files. A step that cannot run is
UNAVAILABLE and fails the check; structural changes stay REVIEW until an allowlist names every
hunk; pen.dev text that rendered without its fonts fails instead of passing. Design lint is not
part of the check: no lint step is reported and a lint finding never fails it.

OpenPencil cases run the real CLI (required). pen.dev cases use a stub `pen` on PATH, so the
test spends no pen.dev quota and needs no network; the live pen.dev run is recorded in
docs/changes/harness-retro-2026-12-03-design-check/retrospective.md.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(os.path.abspath(__file__)).parents[1] / "design_adapters/design_check.py"
PEN = {"version": "2.21", "children": [
    {"type": "frame", "id": "screen", "name": "Screen", "width": 200, "height": 300, "fill": "#FFFFFF",
     "layout": "vertical", "gap": 12, "padding": 8, "children": [
         {"type": "text", "id": "title", "name": "Title", "content": "Hello", "fontSize": 24, "fontFamily": "Inter"},
         {"type": "frame", "id": "box", "name": "Box", "width": 50, "height": 40, "fill": "#EEEEEE"}]},
    {"type": "frame", "id": "other", "name": "Other", "x": 300, "width": 100, "height": 100}]}

# Stub pen CLI: opens --in (fails on invalid JSON like pen does), runs Export by writing <id>.png,
# and prints the font-fetch errors when STUB_PEN_FONTS=fail. Always exits 0, like the real CLI.
STUB_PEN = r'''#!/usr/bin/env python3
import json, os, re, sys
args = sys.argv[1:]
src = args[args.index("--in") + 1]
try:
    json.load(open(src))
except Exception:
    print("[ERROR] Error loading scene graph: DocumentParseError")
    print(f"[ERROR] Fatal error: Error: Failed to open document: {src}")
    sys.exit(0)
if os.environ.get("STUB_PEN_FONTS") == "fail":
    print("[ERROR] Failed to load font family 'Inter-0' xF [AssetFetchError]: TypeError: fetch failed")
for line in sys.stdin:
    m = re.search(r'Export\((\[.*?\]), \\?"png\\?", \\?"(.*?)\\?", \{scale: 1\}\)', line)
    if m:
        for node in json.loads(m.group(1).replace('\\"', '"')):
            open(os.path.join(m.group(2), node + ".png"), "wb").write(b"\x89PNG")
            print(f"Exported {node}.png")
'''


class DesignCheckTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="design-check-")
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def check(self, *args, env=None):
        r = subprocess.run([sys.executable, str(CHECK), *map(str, args)], text=True, capture_output=True,
                           env={**os.environ, **(env or {})})
        return r.returncode, r.stdout + r.stderr

    def write(self, name, data):
        path = self.root / name
        path.write_text(json.dumps(data) if not isinstance(data, str) else data)
        return path


class OpenPencilTest(DesignCheckTest):
    def setUp(self):
        super().setUp()
        self.assertIsNotNone(shutil.which("openpencil"), "OpenPencil CLI is required for live adapter evidence")
        pen = self.write("source.pen", PEN)
        self.source = self.root / "source.fig"
        subprocess.run(["openpencil", "convert", str(pen), "-o", str(self.source)], check=True, capture_output=True)
        found = subprocess.run(["openpencil", "find", str(self.source), "--name", "Screen", "--json"],
                               text=True, capture_output=True, check=True).stdout
        self.screen = json.loads(found)[0]["id"]
        self.candidate = self.root / "candidate.fig"
        shutil.copy(self.source, self.candidate)

    def run_check(self, *extra):
        return self.check("--tool", "openpencil", "--source", self.source, "--candidate", self.candidate,
                          "--node", self.screen, "--out", self.root / "out", *extra)

    def edit(self, js):
        subprocess.run(["openpencil", "eval", str(self.candidate), "-w", "-c", js], check=True, capture_output=True)

    def test_unchanged_candidate_passes_every_step(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        for step in ("reopen", "export", "diff"):
            self.assertRegex(out, rf"(?m)^{step}\s+PASS", out)
        self.assertNotRegex(out, r"(?m)^lint\s")
        self.assertTrue((self.root / "out" / f"{self.screen.replace(':', '_')}.png").is_file())
        self.assertEqual(json.loads((self.root / "out/design-check.json").read_text())["result"], "PASS")

    def test_change_needs_review_until_every_hunk_is_allowlisted(self):
        self.edit(f'const n=figma.getNodeById("{self.screen}").findOne(x=>x.type==="TEXT");'
                  'await figma.loadFontAsync(n.fontName); n.characters="Hello there"; return n.id')
        code, out = self.run_check()
        self.assertEqual(code, 3, out)
        self.assertRegex(out, r"(?m)^diff\s+REVIEW\s+1 hunk")
        hunk = [line for line in json.loads((self.root / "out/diff.json").read_text())["diff"].splitlines()
                if line.startswith("@@")]
        code, out = self.run_check("--allowlist", self.write("ok.json", hunk))
        self.assertEqual(code, 0, out)
        code, out = self.run_check("--allowlist", self.write("bad.json", ["@@ /elsewhere #9:9"]))
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^diff\s+FAIL")

    def test_lint_finding_does_not_fail_the_check(self):
        # An unnamed frame is a lint finding; only the structural diff reports it, as a change to review.
        self.edit(f'const f=figma.createFrame(); figma.getNodeById("{self.screen}").appendChild(f); return f.id')
        code, out = self.run_check()
        self.assertEqual(code, 3, out)
        self.assertRegex(out, r"(?m)^diff\s+REVIEW")
        self.assertNotRegex(out, r"(?m)^lint\s")
        self.assertFalse((self.root / "out/lint.json").exists())

    def test_node_that_is_not_a_top_level_frame_fails(self):
        code, out = self.check("--tool", "openpencil", "--source", self.source, "--candidate", self.candidate,
                               "--node", "no-such-node", "--out", self.root / "out")
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^export\s+FAIL\s+not a top-level frame")
        self.assertRegex(out, r"(?m)^diff\s+UNAVAILABLE")

    def test_other_tools_file_is_refused(self):
        code, out = self.check("--tool", "openpencil", "--source", self.root / "source.pen",
                               "--candidate", self.candidate, "--node", self.screen, "--out", self.root / "out")
        self.assertEqual(code, 2, out)
        self.assertIn("never run one tool on the other tool's file", out)


class PenDevTest(DesignCheckTest):
    def setUp(self):
        super().setUp()
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        stub = bin_dir / "pen"
        stub.write_text(STUB_PEN)
        stub.chmod(0o755)
        self.env = {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
        self.source = self.write("source.pen", PEN)
        self.candidate = self.write("candidate.pen", PEN)

    def run_check(self, *extra, env=None):
        return self.check("--tool", "pen.dev", "--source", self.source, "--candidate", self.candidate,
                          "--node", "screen", "--node", "other", "--out", self.root / "out", *extra,
                          env={**self.env, **(env or {})})

    def test_unchanged_candidate_passes_every_step(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"(?m)^export\s+PASS\s+2 PNG")
        self.assertNotRegex(out, r"(?m)^lint\s")
        self.assertRegex(out, r"(?m)^diff\s+PASS")
        self.assertTrue((self.root / "out/screen.png").is_file() and (self.root / "out/other.png").is_file())

    def test_unloaded_fonts_fail_the_export(self):
        code, out = self.run_check(env={"STUB_PEN_FONTS": "fail"})
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^export\s+FAIL\s+fonts did not load \(Inter\)")

    def test_json_diff_lists_changed_added_and_removed_nodes(self):
        doc = json.loads(json.dumps(PEN))
        screen = doc["children"][0]
        screen["children"][0]["content"] = "Hi"
        screen["children"].pop()
        screen["children"].append({"type": "rectangle", "id": "new", "name": "New", "width": 5, "height": 5})
        self.write("candidate.pen", doc)
        code, out = self.run_check()
        self.assertRegex(out, r"(?m)^diff\s+REVIEW\s+3 hunk")
        hunks = {h["hunk"]: h for h in json.loads((self.root / "out/diff.json").read_text())["hunks"]}
        self.assertEqual(hunks["@@ /Screen/Title #title"]["properties"], {"content": ["Hello", "Hi"]})
        self.assertEqual(hunks["@@ /Screen/Box #box"]["change"], "removed")
        self.assertEqual(hunks["@@ /Screen/New #new"]["change"], "added")
        code, out = self.run_check("--allowlist", self.write("ok.json", list(hunks)))
        self.assertRegex(out, r"(?m)^diff\s+PASS\s+3 hunk")
        code, out = self.run_check("--allowlist", self.write("part.json", ["@@ /Screen/Title #title"]))
        self.assertRegex(out, r"(?m)^diff\s+FAIL\s+unreviewed change")

    def test_unreadable_candidate_fails_reopen(self):
        self.write("candidate.pen", "not json")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^reopen\s+FAIL")

    def test_missing_cli_fails_loudly(self):
        code, out = self.run_check(env={"PATH": "/usr/bin:/bin"})
        self.assertEqual(code, 1, out)
        self.assertIn("the pen CLI is not installed", out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
