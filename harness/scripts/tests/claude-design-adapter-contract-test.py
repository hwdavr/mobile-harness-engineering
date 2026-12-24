#!/usr/bin/env python3
"""Real-Chromium test: Claude Design screens are copied, checked and measured, and every failure is refused."""

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ADAPTERS = Path(os.path.abspath(__file__)).parents[1] / "design_adapters"
RUNTIME = Path(os.environ.get("HLS_CLAUDE_DESIGN_RUNTIME")
               or Path(__file__).parent / "fixtures/claude-design-runtime-stand-in.js")
CANVAS = "https://claude.ai/artifact/test"
GOOGLE = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;700&amp;display=swap">'
PASS_PROPS = "renderVals() { return { heading: this.props.heading ?? 'Note', count: 3 }; }"
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de0000000c49444154789c63686060000003040181"
                    "4b9d5a0d0000000049454e44ae426082")


def page(body, logic="renderVals() { return {}; }", width=200, height=300, head="", helmet=GOOGLE):
    preview = json.dumps({"$preview": {"width": width, "height": height}})
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Test</title>
<script src="./support.js"></script>
{head}</head><body>
<x-dc>
<helmet>{helmet}<style>body{{margin:0}}</style></helmet>
{body}
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{preview}'>
class Component extends DCLogic {{
{logic}
}}
</script>
</body></html>
"""


def screen(inner, style="", **options):
    size = f"width: {options.get('width', 200)}px; height: 300px"
    return page(f'<div data-node="root" style="{size}; font: 400 14px/20px Inter; color: #191627; {style}">{inner}</div>', **options)


CARD = page('<div data-node="card" style="width: 180px; height: 40px; border-radius: 18px; background: #FFFFFF; '
            'font: 400 14px/20px Inter"><span data-node="card-title" style="display: block">{{ heading }}</span></div>',
            logic=PASS_PROPS, width=180, height=40)


def inter(weight):
    cli = shutil.which("openpencil")
    if cli:
        for folder in Path(cli).resolve().parents:
            font = next(iter(folder.glob(f"**/@open-pencil/core/assets/Inter-{weight}.ttf")), None)
            if font:
                return font
            if folder.name == "node_modules":
                break
    raise AssertionError("OpenPencil CLI is required: the test uses the Inter font it ships")


class ClaudeDesignTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.regular, cls.bold = inter("Regular"), inter("Bold")

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="claude-design-adapter-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.stored, self.out = self.root / "stored", self.root / "out/state.layout.json"
        self.fonts = [("Inter", "400", "normal", self.regular), ("Inter", "700", "normal", self.bold)]
        self.canvas = {}

    def run_script(self, script, *args, **env):
        return subprocess.run([sys.executable, str(ADAPTERS / script), *map(str, args)], text=True, capture_output=True,
                              env={**os.environ, **env})

    def freeze(self, files, *screens, listed=None):
        """Put files on the pretend canvas, then copy the screens. `listed` overrides canvas hashes."""
        self.canvas |= {f"project/{name}" if not name.startswith("_blob/") else name:
                        data.encode() if isinstance(data, str) else data for name, data in files.items()}
        self.canvas["artifact-type/dc-runtime.js"] = RUNTIME.read_bytes()
        for path, data in self.canvas.items():
            target = self.root / "download" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        hashes = {path: hashlib.sha256(data).hexdigest() for path, data in self.canvas.items()} | (listed or {})
        listing = self.root / "listing.json"
        listing.write_text(json.dumps({
            "files": [{"path": path, "sha256": digest} for path, digest in hashes.items() if not path.startswith("_blob/")],
            "assets": [{"url": "/" + path, "sha256": digest} for path, digest in hashes.items() if path.startswith("_blob/")]}))
        fonts = [part for font in self.fonts for part in ("--font", *font)]
        return self.run_script("claude_design_freeze.py", "--download", self.root / "download", "--listing", listing,
                               "--canvas", CANVAS, "--into", self.stored,
                               *[part for name in screens or ["Main.dc.html"] for part in ("--screen", name)], *fonts)

    def extract(self, node="Main", source=None, **env):
        return self.run_script("claude_design_layout.py", "--source", source or self.stored / f"{node}.dc.html",
                               "--node", node, "--out", self.out, **env)

    def layout(self, main, **files):
        frozen = self.freeze({"Main.dc.html": main, **files})
        self.assertEqual(frozen.returncode, 0, frozen.stderr)
        result = self.extract()
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(self.out.read_text())

    def nodes(self, main, **files):
        return {node["id"]: node for node in self.layout(main, **files)["nodes"]}

    def refused(self, result, message, untouched=None):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(message, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        folder = untouched or self.out.parent
        self.assertFalse(folder.exists() and any(folder.iterdir()), "a refused run must not leave files behind")

    # --- Copying

    def test_copies_everything_a_screen_uses_byte_for_byte(self):
        files = {"Main.dc.html": screen('<dc-import name="Card" heading="One"></dc-import><img src="/_blob/abc" alt="">',
                                        head='<link rel="stylesheet" href="tokens.css">'),
                 "Card.dc.html": CARD, "tokens.css": ":root{--a:#fff}", "_blob/abc": PNG, "Other.dc.html": screen("x")}
        result = self.freeze(files)
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in ("Main.dc.html", "Card.dc.html", "tokens.css", "_blob/abc"):
            data = files[name].encode() if isinstance(files[name], str) else files[name]
            self.assertEqual((self.stored / name).read_bytes(), data)
        self.assertFalse((self.stored / "Other.dc.html").exists())
        manifest = json.loads((self.stored / "manifest.json").read_text())
        self.assertEqual(manifest["files"]["Main.dc.html"]["uses"], ["Card.dc.html", "_blob/abc", "support.js", "tokens.css"])

    def test_refuses_a_copy_that_is_missing_changed_or_unlisted(self):
        self.refused(self.freeze({"Main.dc.html": screen('<dc-import name="Card"></dc-import>')}),
                     "project/Card.dc.html is used by a screen but was not downloaded", self.stored)
        self.refused(self.freeze({"Card.dc.html": CARD}, listed={"project/Card.dc.html": "0" * 64}),
                     "project/Card.dc.html differs from the canvas", self.stored)
        self.refused(self.freeze({}, listed={"project/Card.dc.html": None}), "has no hash in the canvas listing", self.stored)

    def test_refuses_anything_that_is_not_markup_or_a_component(self):
        cases = {
            "an extra script": screen("x", head="<script>alert(1)</script>"),
            "event handler onclick": screen('<button onClick="{{ go }}">x</button>'),
            "<x-import>": screen('<x-import from="./a.js"></x-import>'),
            "<iframe>": screen('<iframe src="a.html"></iframe>'),
            "loading https://example.com/a.css": screen("x", head='<link rel="stylesheet" href="https://example.com/a.css">'),
            "loading https://example.com/a.png": screen('<img src="https://example.com/a.png" alt="">'),
            "file path '../secret.css'": screen("x", head='<link rel="stylesheet" href="../secret.css">'),
            "a logic class that does more": screen("x", logic="renderVals() { fetch('/x'); return {}; }"),
            "a logic class that does more ": screen("x", logic="renderVals() { return { a: steal() }; }"),
        }
        for message, main in cases.items():
            with self.subTest(message):
                self.refused(self.freeze({"Main.dc.html": main}), message.strip(), self.stored)

    def test_a_changed_component_makes_the_screens_that_use_it_stale(self):
        uses = screen('<dc-import name="Card"></dc-import>')
        self.freeze({"Main.dc.html": uses, "Second.dc.html": uses, "Plain.dc.html": screen("x"), "Card.dc.html": CARD},
                    "Main.dc.html", "Second.dc.html", "Plain.dc.html")
        result = self.freeze({"Card.dc.html": CARD.replace("18px", "8px")})
        self.assertIn("extract and approve again: Main.dc.html, Second.dc.html\n", result.stdout)

    # --- Measuring

    def test_ids_stay_unique_for_components_and_duplicates(self):
        nodes = self.nodes(screen(
            '<h1 data-node="title" style="margin: 0">Notes</h1><h1 data-node="title" style="margin: 0">Notes</h1>'
            '<dc-import data-node="first" name="Card" heading="One"></dc-import><dc-import name="Card" heading="Two"></dc-import>'
            '<div style="height: 10px"></div>'), **{"Card.dc.html": CARD})
        self.assertEqual(list(nodes), ["Main", "title", "title#2", "first", "first/card", "first/card-title",
                                       "Card[2]", "Card[2]/card", "Card[2]/card-title", "Main/div[1]"])
        self.assertEqual(nodes["first/card-title"]["text"]["characters"], "One")
        self.assertEqual(nodes["Card[2]/card-title"]["text"]["characters"], "Two")
        self.assertEqual((nodes["Card[2]/card"]["x"], nodes["Card[2]/card"]["y"]), (0, 80))

    def test_reads_colors_gradients_corners_borders_and_shadows(self):
        nodes = self.nodes(screen(
            '<div data-node="a" style="height: 40px; background: linear-gradient(90deg, #FF0000, #00FF0080 25%, #0000FF); '
            'border-radius: 4px 8px 12px 0; box-shadow: 0 4px 12px 1px rgba(25,22,39,0.12), inset 0 1px 0 #FFFFFF; opacity: 0.5"></div>'
            '<div data-node="b" style="display: flex; gap: 6px; padding: 1px 2px 3px 4px; border-bottom: 2px solid #E7E3F6; '
            'background: var(--surface)"></div>', head='<link rel="stylesheet" href="tokens.css">'),
            **{"tokens.css": ":root{--surface:#FFFFFF}"})
        style = nodes["a"]["style"]
        self.assertEqual(style["fills"], [{"type": "GRADIENT_LINEAR", "angle": 90, "stops": [
            {"color": "#FF0000", "opacity": 1, "position": 0}, {"color": "#00FF00", "opacity": 0.5, "position": 0.25},
            {"color": "#0000FF", "opacity": 1, "position": 1}]}])
        self.assertEqual((style["cornerRadius"], style["opacity"]), ([4, 8, 12, 0], 0.5))
        self.assertEqual([effect["type"] for effect in style["effects"]], ["DROP_SHADOW", "INNER_SHADOW"])
        self.assertEqual(style["effects"][0], {"type": "DROP_SHADOW", "color": "#191627", "opacity": 0.12, "x": 0, "y": 4,
                                               "blur": 12, "spread": 1})
        self.assertEqual(nodes["b"]["layout"], {"mode": "HORIZONTAL", "gap": 6, "padding": [1, 2, 3, 4]})
        self.assertEqual(nodes["b"]["style"], {"fills": [{"type": "SOLID", "color": "#FFFFFF", "opacity": 1}],
                                               "strokes": [{"type": "SOLID", "color": "#E7E3F6", "opacity": 1}],
                                               "strokeWeight": [0, 0, 2, 0], "strokeAlign": "INSIDE"})

    def test_mixed_text_is_one_node_with_runs(self):
        layout = self.layout(screen(
            '<p data-node="tip" style="margin: 0; letter-spacing: 0.5px">Tip:\n  <strong data-node="bold">hold</strong> '
            '<u>a <i>note</i></u> <s>now</s><br>\n  or later</p><button data-node="go" style="width: 100px; height: 40px; border: 0; padding: 0; '
            'font: inherit; background: #6E7BFF">Go</button>'))
        nodes = {node["id"]: node for node in layout["nodes"]}
        self.assertEqual(list(nodes), ["Main", "tip", "go", "go/text"])
        text = nodes["tip"]["text"]
        self.assertEqual(text["characters"], "Tip: hold a note now\nor later")
        self.assertEqual("".join(run["characters"] for run in text["runs"]), text["characters"])
        self.assertEqual((text["letterSpacing"], text["fontSize"], text["lineHeight"]), (0.5, 14, 20))
        styles = {run["characters"].strip(): (run["fontStyle"], run.get("decoration"), run.get("id")) for run in text["runs"]}
        self.assertEqual(styles["hold"], ("Bold", None, "bold"))
        self.assertEqual(styles["a"], ("Regular", "UNDERLINE", None))
        self.assertEqual(styles["note"], ("Italic", "UNDERLINE", None))
        self.assertEqual(styles["now"], ("Regular", "STRIKETHROUGH", None))
        self.assertEqual((nodes["go/text"]["y"], nodes["go/text"]["height"]), (nodes["go"]["y"] + 10, 20))

    def test_records_what_it_used_and_repeats_exactly(self):
        main = screen('<dc-import name="Card" heading="One"></dc-import><img data-node="photo" src="/_blob/abc" alt="" width="20" height="20">')
        layout = self.layout(main, **{"Card.dc.html": CARD, "_blob/abc": PNG})
        self.assertEqual((layout["version"], layout["tool"]), (1, "claude-design"))
        self.assertEqual(layout["source_sha256"], hashlib.sha256(main.encode()).hexdigest())
        self.assertEqual(layout["frame"], {"id": "Main", "name": "Main", "width": 200, "height": 300})
        self.assertEqual([item["path"] for item in layout["dependencies"]],
                         ["Card.dc.html", "_blob/abc", "fonts/Inter-400-normal.ttf", "support.js"])
        self.assertEqual(layout["dependencies"][0]["sha256"], hashlib.sha256(CARD.encode()).hexdigest())
        self.assertEqual(layout["nodes"][-1]["style"]["fills"], [{"type": "IMAGE"}])
        picture = self.out.with_name("state.png")
        self.assertEqual(struct.unpack(">II", picture.read_bytes()[16:24]), (200, 300))
        first = self.out.read_bytes(), picture.read_bytes()
        for _ in range(3):
            self.assertEqual(self.extract().returncode, 0)
            self.assertEqual((self.out.read_bytes(), picture.read_bytes()), first)

    # --- Refusing

    def test_refuses_missing_and_computer_fonts(self):
        self.fonts = self.fonts[:1]
        self.freeze({"Main.dc.html": screen("<b>Bold</b>")})
        self.refused(self.extract(), "missing font: Inter 700 normal")
        self.freeze({"Main.dc.html": screen("Plain")})
        self.assertEqual(self.extract().returncode, 0, "an unused missing weight must not matter")
        shutil.rmtree(self.out.parent)
        self.freeze({"Main.dc.html": screen('<span data-node="a" style="font-family: monospace">Mono</span>')})
        self.refused(self.extract(), "from this computer")
        self.freeze({"Main.dc.html": screen("Emoji \U0001F600")})
        self.refused(self.extract(), "from this computer")

    def test_refuses_a_copy_edited_after_it_was_stored(self):
        self.freeze({"Main.dc.html": screen('<dc-import name="Card"></dc-import>'), "Card.dc.html": CARD})
        card = self.stored / "Card.dc.html"
        card.write_text(card.read_text().replace("18px", "8px"))
        self.refused(self.extract(), "Card.dc.html was changed after it was copied")
        card.unlink()
        self.refused(self.extract(), "Card.dc.html is used by the screen but is not stored")

    def test_refuses_what_the_layout_cannot_describe(self):
        cases = {"filter (blur(2px)) is not supported": "filter: blur(2px)",
                 "mixBlendMode": "mix-blend-mode: multiply",
                 "an elliptical corner radius": "border-radius: 10px / 20px",
                 "borders with different colors": "border-top: 1px solid red; border-left: 1px solid blue",
                 "background conic-gradient": "background: conic-gradient(red, blue)",
                 "color oklch": "background: oklch(0.7 0.1 200)"}
        for message, style in cases.items():
            with self.subTest(message):
                self.freeze({"Main.dc.html": screen(f'<div data-node="odd" style="width: 50px; height: 40px; {style}"></div>')})
                result = self.extract()
                self.refused(result, message)
                self.assertIn("Main/odd", result.stderr)
        self.freeze({"Main.dc.html": screen('<div class="x">a</div>', helmet=GOOGLE + "<style>.x::before{content:'!'}</style>")})
        self.refused(self.extract(), "::before content is not supported")

    def test_refuses_wrong_size_node_source_and_browser(self):
        self.freeze({"Main.dc.html": page('<div style="width: 200px; height: 299px"></div>')})
        self.refused(self.extract(), "Main.dc.html is 200x299, but its $preview is 200x300")
        self.freeze({"Main.dc.html": screen("x")})
        self.refused(self.run_script("claude_design_layout.py", "--source", self.stored / "Main.dc.html", "--node", "Other",
                                     "--out", self.out), "node Other is not this screen")
        self.refused(self.extract(source=self.stored / "manifest.json"), "source must be an existing .dc.html file")
        self.refused(self.extract(HLS_CHROMIUM=str(self.root / "none")), "HLS_CHROMIUM is not an executable")
        self.refused(self.extract(HLS_CHROMIUM="/usr/bin/false"), "Chromium stopped before the screen was read")
        self.refused(self.extract(HOME=str(self.root), HLS_CHROMIUM=""), "no Chromium found")


if __name__ == "__main__":
    print(f"Runtime under test: {RUNTIME.name}", file=sys.stderr)
    unittest.main(verbosity=2)
