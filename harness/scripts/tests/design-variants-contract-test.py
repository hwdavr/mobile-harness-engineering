#!/usr/bin/env python3
"""Variant states: contract parsing and validation, and one-call generation in OpenPencil.

The live case builds its own frames in a temporary copy of the project's .fig and needs the
`openpencil` CLI; without it that case is reported as skipped (not run), never as passing.
Run it outside the agent sandbox so OpenPencil can load fonts.
"""
import os
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(os.path.abspath(__file__)).parents[3].resolve()
sys.path.insert(0, str(ROOT / "harness/scripts/lib"))
import design_variants as dv  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ui = load("ui_contract", ROOT / "harness/scripts/check-ui-contract.py")
mv = load("make_variants", ROOT / "harness/scripts/design_adapters/make_variants.py")

HEADER = ("| Screen | State ID | Design source | Design node ID | Design node role | Design image | Viewport |\n"
          "|---|---|---|---|---|---|---|\n")


def contract(states, variants):
    rows = "".join(f"| S | {s} | {src} | {node} | {role} | {img} | {vp} |\n" for s, src, node, role, img, vp in states)
    var = "".join(f"| {s} | {b} | {c} |\n" for s, b, c in variants)
    return ("# UI Contract\n\n## Screen States\n\n" + HEADER + rows +
            "\n## Variant States\n\n| State ID | Base state | Changes |\n|---|---|---|\n" + var)


def row(state, source="UX/App.fig", node="0:1", role="screen-frame", vp="390x844"):
    return {"State ID": state, "Design source": source, "Design node ID": node, "Design node role": role,
            "Viewport": vp}


class Parse(unittest.TestCase):
    def test_changes(self):
        self.assertEqual(dv.parse_changes("hide a/b ; text c / d = Only you"),
                         [{"op": "hide", "path": ["a", "b"]}, {"op": "text", "path": ["c", "d"], "value": "Only you"}])
        for bad, msg in [("move a x=1", "not `hide"), ("hide a; hide a", "changed twice"), ("", "no changes"),
                         ("hide a//b", "empty segment"), ("text =x", "not `hide")]:
            with self.assertRaisesRegex(dv.VariantError, msg):
                dv.parse_changes(bad)


class Validate(unittest.TestCase):
    def states(self, **extra):
        s = {"base": row("base"), "v": row("v", "Pending", "Pending", "Pending")}
        s.update(extra)
        return s

    def test_valid_and_rejections(self):
        ok = [{"State ID": "v", "Base state": "base", "Changes": "hide a"}]
        self.assertIn("v", dv.validate(ok, self.states()))
        cases = [
            ([{"State ID": "x", "Base state": "base", "Changes": "hide a"}], {}, "not a row of ## Screen States"),
            ([{"State ID": "v", "Base state": "nope", "Changes": "hide a"}], {}, "base state nope"),
            ([{"State ID": "v", "Base state": "v", "Changes": "hide a"}], {}, "its own base"),
            (ok + [{"State ID": "w", "Base state": "v", "Changes": "hide a"}], {"w": row("w", "Pending")},
             "itself a variant"),
            (ok, {"v": row("v", vp="768x1024")}, "another viewport"),
            (ok, {"v": row("v", source="UX/Other.fig", node="0:9")}, "differs from base"),
            (ok + ok, {}, "listed twice"),
        ]
        for rows, extra, msg in cases:
            with self.subTest(msg), self.assertRaisesRegex(dv.VariantError, msg):
                dv.validate(rows, self.states(**extra))

    def test_check_ui_contract_reads_the_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "UI_contract.md"
            states = [("base", "UX/App.fig", "0:1", "screen-frame", "design/a.png", "390x844"),
                      ("v", "Pending", "Pending", "Pending", "Pending", "390x844")]
            rows = [dict(zip(["Screen", "State ID", "Design source", "Design node ID", "Design node role",
                              "Design image", "Viewport"], ("S",) + s)) for s in states]
            path.write_text(contract(states, [("v", "base", "hide a")]))
            ui.validate_variants(path, rows)
            path.write_text(contract(states, [("v", "base", "resize a w=10")]))
            with self.assertRaisesRegex(ValueError, "needs a full design"):
                ui.validate_variants(path, rows)
            path.write_text(contract(states, []))
            with self.assertRaisesRegex(ValueError, "has no rows"):
                ui.validate_variants(path, rows)
            path.write_text(contract(states, []).split("## Variant States")[0])
            ui.validate_variants(path, rows)  # the section is optional


class Compare(unittest.TestCase):
    def snap(self, p, name, visible=True, chars=None, g=(0, 0, 10, 10), type_="FRAME"):
        return {"p": p, "type": type_, "name": name, "visible": visible, "chars": chars, "g": list(g)}

    def test_only_declared_changes_and_saved_geometry(self):
        base = [self.snap("", "F"), self.snap("0", "row1"), self.snap("1", "row2", g=(0, 50, 10, 10)),
                self.snap("2", "title", chars="Old", type_="TEXT")]
        ops = [{"op": "hide", "path": ["row1"]}, {"op": "text", "path": ["title"], "value": "New"}]
        var = [self.snap("", "v"), self.snap("0", "row1", visible=False), self.snap("1", "row2", g=(0, 0, 10, 10)),
               self.snap("2", "title", chars="New", type_="TEXT")]
        state = {"count": 1, "base": base, "variant": var, "targets": ["0", "2"]}
        written = {"swapped": [], "geometry": var}
        self.assertEqual(mv.compare(state, written, ops), [])
        stale = dict(written, geometry=[dict(g, g=[0, 0, 10, 10]) if g["p"] == "1" else g for g in var])
        stale_state = dict(state, variant=[dict(v, g=[0, 50, 10, 10]) if v["p"] == "1" else v for v in var])
        self.assertIn("did not save the reflow", " ".join(mv.compare(stale_state, stale, ops)))
        extra = dict(state, variant=[dict(v, visible=False) if v["p"] == "1" else v for v in var])
        self.assertIn("visibility changed without a hide", " ".join(mv.compare(extra, written, ops)))
        self.assertIn("text changed without", " ".join(mv.compare(state, written, ops[:1])))


FIXTURE_JS = r"""
const f=figma.createFrame(); f.name='variant-fixture-base'; f.resize(200,400); f.x=-5000; f.y=-5000;
f.layoutMode='VERTICAL'; f.primaryAxisSizingMode='FIXED'; f.itemSpacing=10;
await figma.loadFontAsync({family:'Inter',style:'Regular'});
const t=figma.createText(); t.name='title'; t.fontName={family:'Inter',style:'Regular'}; t.characters='Shared'; f.appendChild(t);
for(const n of ['row1','row2','row3']){ const r=figma.createFrame(); r.name=n; r.layoutMode='HORIZONTAL';
  r.primaryAxisSizingMode='FIXED'; r.counterAxisSizingMode='AUTO'; r.paddingTop=r.paddingBottom=8; r.resize(200,40);
  const m=figma.createFrame(); m.name=n+'-meta'; m.layoutMode='VERTICAL'; m.primaryAxisSizingMode='AUTO';
  const l=figma.createText(); l.fontName={family:'Inter',style:'Regular'}; l.characters=n; m.appendChild(l);
  r.appendChild(m); f.appendChild(r); }
const c=figma.createComponent(); c.name='variant-fixture-badge'; c.resize(40,20); f.appendChild(c);
const g=figma.createFrame(); g.name='variant-fixture-fixed'; g.resize(200,400); g.x=-4700; g.y=-5000;
const box=figma.createFrame(); box.name='box'; box.resize(50,50); g.appendChild(box);
return JSON.stringify({base:f.id, fixed:g.id});
"""


@unittest.skipUnless(shutil.which("openpencil"), "NOT RUN: openpencil CLI is not installed")
class LiveOpenPencil(unittest.TestCase):
    def test_generate_reflow_refuse_and_replace(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            fig = tmp / "candidate.fig"
            shutil.copy(ROOT / "UX/NotesApp.fig", fig)
            r = subprocess.run(["openpencil", "eval", str(fig), "-w", "--stdin"], input=FIXTURE_JS,
                               text=True, capture_output=True)
            line = next(ln for ln in r.stdout.splitlines() if ln.startswith('"'))
            ids = json.loads(json.loads(line))
            # Ids are regenerated on reopen; resolve the saved frames by name.
            r = subprocess.run(["openpencil", "eval", str(fig), "-c",
                                "JSON.stringify(Object.fromEntries(figma.currentPage.children"
                                ".filter(n=>n.name.startsWith('variant-fixture-')).map(n=>[n.name,n.id])))"],
                               text=True, capture_output=True)
            saved = json.loads(json.loads(next(ln for ln in r.stdout.splitlines() if ln.startswith('"'))))
            base, fixed = saved["variant-fixture-base"], saved["variant-fixture-fixed"]
            self.assertTrue(ids)
            path = tmp / "UI_contract.md"
            states = [("shared", "UX/NotesApp.fig", base, "screen-frame", "design/a.png", "390x844"),
                      ("owner-only", "Pending", "Pending", "Pending", "Pending", "390x844"),
                      ("fixed", "UX/NotesApp.fig", fixed, "screen-frame", "design/b.png", "390x844"),
                      ("fixed-variant", "Pending", "Pending", "Pending", "Pending", "390x844")]

            def run(variants, *extra):
                path.write_text(contract(states, variants))
                return subprocess.run([sys.executable, str(ROOT / "harness/scripts/design_adapters/make_variants.py"),
                                       "--contract", str(path), "--candidate", str(fig), *extra],
                                      text=True, capture_output=True)

            good = [("owner-only", "shared", "hide row2; hide row3; text title=Only you")]
            r = run(good)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("PASS owner-only", r.stdout)
            self.assertNotIn("--variant", r.stdout)

            q = subprocess.run(["openpencil", "eval", str(fig), "-c",
                                "const v=figma.currentPage.children.filter(n=>n.name==='owner-only');"
                                "JSON.stringify({n:v.length, kids:v[0].children.map(k=>[k.name,k.type,k.visible,Math.round(k.y)]),"
                                "mains:figma.currentPage.findAll(n=>n.type==='COMPONENT'&&n.name==='variant-fixture-badge').length})"],
                               text=True, capture_output=True)
            got = json.loads(json.loads(next(ln for ln in q.stdout.splitlines() if ln.startswith('"'))))
            self.assertEqual(got["n"], 1)
            kids = {k[0]: k for k in got["kids"]}
            self.assertFalse(kids["row2"][2])
            self.assertEqual(kids["variant-fixture-badge"][1], "INSTANCE", "the main component must become an instance")
            self.assertEqual(got["mains"], 1, "no duplicate main component")
            self.assertLess(kids["variant-fixture-badge"][3], 150, "rows after the hidden ones must reflow upward")

            r = run(good)
            self.assertEqual(r.returncode, 1)
            self.assertIn("pass --replace", r.stderr)
            self.assertEqual(run(good, "--replace").returncode, 0)

            # A frame loaded from the real design file: OpenPencil 0.16 saves its reflow only for the first
            # moved sibling unless make_variants re-assigns the computed positions.
            q = subprocess.run(["openpencil", "eval", str(fig), "-c",
                                "const f=figma.currentPage.children.find(n=>n.findOne&&n.findOne(c=>c.name==='manageContent'));"
                                "JSON.stringify(f?f.id:null)"], text=True, capture_output=True)
            real = json.loads(json.loads(next(ln for ln in q.stdout.splitlines() if ln.startswith('"'))))
            self.assertTrue(real, "UX/NotesApp.fig no longer has the Manage Access frame (manageContent); "
                                  "pick another stored auto-layout frame for this regression case")
            states.extend([("manage", "UX/NotesApp.fig", real, "screen-frame", "design/c.png", "390x844"),
                           ("manage-owner", "Pending", "Pending", "Pending", "Pending", "390x844")])
            r = run([("manage-owner", "manage", "hide userRow2; hide userRow3")])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            for variants, msg in [
                ([("fixed-variant", "fixed", "hide box")], "fixed-position parent"),
                ([("owner-only", "shared", "text row1=Hi")], "not a TEXT layer"),
                ([("owner-only", "shared", "hide row")], "matches 0 layers"),
            ]:
                with self.subTest(msg):
                    before = fig.read_bytes()
                    r = run(variants, "--replace")
                    self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                    self.assertIn(msg, r.stderr)
                    self.assertEqual(fig.read_bytes(), before, "a refused run must write nothing")


if __name__ == "__main__":
    unittest.main()
