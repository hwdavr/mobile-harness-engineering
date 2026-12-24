#!/usr/bin/env python3
"""check-ui-contract.py accepts a stored Claude Design screen on both platforms and rejects a stale or off-system one.

Needs no browser: the layout is written by hand, as claude_design_layout.py would write it.
"""

import os
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(os.path.abspath(__file__)).parents[1]
SCREEN = """<!doctype html>
<html lang="en"><head><script src="./support.js"></script><link rel="stylesheet" href="tokens.css"></head><body>
<x-dc><helmet><style>body{{margin:0}}</style></helmet>
<div style="width: 390px; height: 844px; background: var(--background); {style}">{inner}<dc-import name="Card"></dc-import></div>
</x-dc><script type="text/x-dc" data-dc-script data-props='{{"$preview":{{"width":390,"height":844}}}}'>
class Component extends DCLogic {{ renderVals() {{ return {{ {logic} }}; }} }}
</script></body></html>
"""
CARD = SCREEN.replace('<dc-import name="Card"></dc-import>', "").format(style="", inner="", logic="")
TOKENS = ":root{--background:#F4F7FF;--primary:#6E7BFF;--shadow:rgba(110, 123, 255, 0.2)}"
CONTRACT = """# UI Contract

## Research Decisions

- Design-system exceptions: None
{exception}

## Screen States

| Screen | State ID | Design source | Design node ID | Design node role | Design image | Viewport | Required regions | State controls | Reused components | Runtime fixture | Plan stage |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Notes | list | `{source}` | {node} | screen-frame | `design/list.png` | {viewport} | primary-content; state-controls; persistent-controls | New note button | None — no registered component | list-fixture | UI-01 |
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


class ClaudeDesignGateTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="claude-design-gate-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder, self.workspace = self.root / "UX/claude-design", self.root / ".scratch/2026-12-24-notes"
        (self.workspace / "design").mkdir(parents=True)
        self.folder.mkdir(parents=True)
        (self.root / "UX/design-system").mkdir()
        (self.root / "UX/design-system/visual-rules.md").write_text("| `background` | `#F4F7FF` |\n| `primary` | `#6E7BFF` |\n")
        (self.workspace / "design/list.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + struct.pack(">II", 390, 844) + b"\0" * 9)
        self.store()
        self.write_layout()
        self.contract()

    def store(self, tokens=TOKENS, card=CARD, style="", inner="", logic=""):
        files = {"Notes.dc.html": SCREEN.format(style=style, inner=inner, logic=logic), "Card.dc.html": card,
                 "tokens.css": tokens, "support.js": "// runtime"}
        for name, text in files.items():
            (self.folder / name).write_text(text)
        (self.folder / "manifest.json").write_text(json.dumps({"version": 1, "canvas": "https://claude.ai/artifact/x", "fonts": [],
            "files": {name: {"canvas_path": name, "sha256": digest(text.encode())} for name, text in files.items()}}))

    def write_layout(self, **changes):
        source = self.folder / "Notes.dc.html"
        size = changes.pop("size", (390, 844))
        layout = {"version": 1, "tool": "claude-design", "source": "UX/claude-design/Notes.dc.html",
                  "source_sha256": digest(source.read_bytes()),
                  "dependencies": [{"path": name, "sha256": digest((self.folder / name).read_bytes())}
                                   for name in ("Card.dc.html", "support.js", "tokens.css")],
                  "frame": {"id": "Notes", "name": "Notes", "width": size[0], "height": size[1]},
                  "nodes": [{"id": "Notes", "path": "Notes", "name": "Notes", "type": "FRAME", "x": 0, "y": 0,
                             "width": size[0], "height": size[1]}]} | changes
        (self.workspace / "design/list.layout.json").write_text(json.dumps(layout))

    def contract(self, exception="", source="UX/claude-design/Notes.dc.html", node="Notes", viewport="390x844"):
        (self.workspace / "UI_contract.md").write_text(
            CONTRACT.format(exception=exception, source=source, node=node, viewport=viewport))

    def gate(self, platform):
        return subprocess.run([sys.executable, str(SCRIPTS / "check-ui-contract.py"), "--platform", platform,
                               str(self.workspace / "UI_contract.md"), "--project-root", str(self.root)],
                              cwd=self.root, text=True, capture_output=True)

    def passes(self):
        for platform in ("android", "ios"):
            result = self.gate(platform)
            self.assertEqual(result.returncode, 0, f"{platform}: {result.stdout}{result.stderr}")

    def rejects(self, message):
        for platform in ("android", "ios"):
            result = self.gate(platform)
            output = result.stdout + result.stderr
            self.assertNotEqual(result.returncode, 0, f"{platform} accepted: {message}")
            self.assertIn(message, output)
            self.assertNotIn("Traceback", output)

    def test_accepts_a_current_screen(self):
        self.passes()

    def test_rejects_a_changed_screen(self):
        self.store(inner="<p>New</p>")
        self.rejects("was extracted from an older UX/claude-design/Notes.dc.html")

    def test_rejects_a_changed_component_or_stylesheet(self):
        self.store(card=CARD.replace("844px", "800px"))
        self.rejects("was extracted with an older Card.dc.html")
        self.store(tokens=TOKENS.replace("0.2", "0.4"))
        self.rejects("was extracted with an older tokens.css")

    def test_rejects_a_copy_edited_by_hand(self):
        (self.folder / "Card.dc.html").write_text(CARD + "\n")
        self.rejects("Card.dc.html was changed after it was copied")
        (self.folder / "Card.dc.html").unlink()
        self.rejects("Card.dc.html is used by the screen but is not stored")

    def test_rejects_a_screen_without_a_manifest_or_dependencies(self):
        self.write_layout(dependencies=[])
        self.rejects("does not list the files the screen uses")
        self.write_layout(dependencies=["Card.dc.html"])
        self.rejects("has an invalid dependencies list")
        self.write_layout()
        (self.folder / "manifest.json").unlink()
        self.rejects("manifest.json is missing")

    def test_rejects_wrong_tool_size_and_node(self):
        self.write_layout(tool="openpencil")
        self.rejects("must be version 1 for tool claude-design")
        self.write_layout(size=(390, 800))
        self.rejects("frame is 390x800, but the viewport is 390x844")
        self.write_layout()
        self.contract(node="Other")
        self.rejects("differs from design node ID Other")
        self.contract(node="external")
        self.rejects("needs a top-level screen-frame node")

    def test_rejects_colors_outside_the_design_system(self):
        cases = {
            "Notes.dc.html: #A6AEFF: use a design-system variable": {"style": "background-color: #A6AEFF"},
            "Notes.dc.html: #6e7bff: use var(--primary)": {"style": "color: #6e7bff"},
            "Notes.dc.html: rgba(0,0,0,.5): use a design-system variable": {"style": "box-shadow: 0 1px 2px rgba(0,0,0,.5)"},
            "Notes.dc.html: rgba(110,123,255,.5): a see-through --primary": {"style": "box-shadow: 0 1px 2px rgba(110,123,255,.5)"},
            "Notes.dc.html: rgb(110, 123, 255): use var(--primary)": {"style": "color: rgb(110, 123, 255)"},
            "Notes.dc.html: tomato: use a design-system variable": {"style": "border: 1px solid tomato"},
            "Notes.dc.html: #FFF: use a design-system variable": {"inner": '<svg><path fill="#FFF"></path></svg>'},
            "Notes.dc.html: #123456: use a design-system variable": {"logic": "tint: this.props.tint ?? '#123456'"},
            "Notes.dc.html: #654321: use a design-system variable": {"inner": '<dc-import name="Card" tint="#654321"></dc-import>'},
            "Card.dc.html: #ABCDEF: use a design-system variable": {"card": CARD.replace("var(--background)", "#ABCDEF")},
            "tokens.css: #A6AEFF: --primary is not a color in visual-rules.md": {"tokens": TOKENS.replace("#6E7BFF", "#A6AEFF")},
            "Notes.dc.html: var(--primry): no stored stylesheet defines it": {"style": "color: var(--primry)"},
        }
        for message, change in cases.items():
            with self.subTest(message):
                self.store(**change)
                self.write_layout()
                self.rejects(message)

    def test_accepts_design_system_colors(self):
        self.store(style="color: var(--primary); border: 1px solid transparent; box-shadow: 0 1px 2px var(--shadow); "
                         "outline-color: color-mix(in srgb, var(--primary) 20%, transparent)",
                   inner='<svg fill="none" stroke="currentColor"></svg><p>Tan red #1 beige</p>')
        self.write_layout()
        self.passes()

    def test_a_raw_color_needs_a_dated_approval_for_that_file(self):
        self.store(style="background-color: #A6AEFF")
        self.write_layout()
        line = "- Raw color allowed in `Notes.dc.html`: `#A6AEFF` — approved by user, 2026-12-24: system keyboard color"
        self.contract(exception=line)
        self.passes()
        for wrong in (line.replace("Notes", "Card"), line.replace("#A6AEFF", "#A6AEFE"), line.replace(", 2026-12-24", ""),
                      line.replace("user", "<user>")):
            self.contract(exception=wrong)
            self.rejects("uses colors outside the design system")


if __name__ == "__main__":
    unittest.main(verbosity=2)
