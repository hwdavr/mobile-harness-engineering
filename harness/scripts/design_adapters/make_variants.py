#!/usr/bin/env python3
"""Generate variant state frames in an OpenPencil candidate from UI_contract.md, in one write.

Usage:
  make_variants.py --contract <feature>/UI_contract.md --candidate <candidate.fig>
                   [--state <variant id>...] [--replace]

For each row of the contract's `## Variant States` (see harness/scripts/lib/design_variants.py), it
clones the base state's frame (its `Design node ID` in `## Screen States`) next to the existing frames,
names the clone after the variant's State ID, and:
- replaces each main component inside the clone with an instance of the original component, so no
  duplicate main component is created;
- applies only `text` (characters of an existing TEXT layer) and `hide` (an existing layer whose parent
  uses auto-layout) changes; anything else is refused and needs a full design;
- re-assigns each auto-layout child's computed position, because OpenPencil 0.16 otherwise saves the
  reflow only for the first moved sibling.

Then it reopens the candidate and checks each variant against its base: the same layers (a main
component may become its instance), different characters only on `text` targets, different visibility
only on `hide` targets, and saved geometry equal to the geometry computed during the write (a
mismatch means the reflow was not saved; design that state in full).

Run it outside the agent sandbox so OpenPencil can load fonts. It prints one line per variant and the
design_check.py command for the new frames. Record each variant's frame ID, PNG, and layout file in
`## Screen States` like any designed state.
Exit codes: 0 all variants PASS; 1 any FAIL; 2 usage or contract error.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import design_variants as dv  # noqa: E402

GEOMETRY_TOLERANCE = 0.5

COMMON_JS = r"""
function top(n){ return !!n && !!n.parent && ['PAGE','CANVAS'].includes(n.parent.type); }
function pathOf(root,n){ const p=[]; while(n!==root){ p.unshift(n.parent.children.indexOf(n)); n=n.parent; } return p; }
function at(root,p){ return p.reduce((n,i)=>n.children[i],root); }
function resolve(root,segs){
  const hits=[];
  (function walk(n,anc){
    if(n!==root && n.name===segs[segs.length-1]){
      let i=0; for(const a of anc){ if(i<segs.length-1 && a===segs[i]) i++; }
      if(i===segs.length-1) hits.push(n);
    }
    (n.children||[]).forEach(c=>walk(c, n===root?anc:anc.concat([n.name])));
  })(root,[]);
  return hits;
}
function snapshot(root){
  const out=[];
  (function walk(n,p){
    out.push({p:p.join('.'),type:n.type,name:n.name,visible:n.visible,
              chars:n.type==='TEXT'?n.characters:null,
              g:[n.x,n.y,n.width,n.height].map(v=>Math.round(v*100)/100)});
    (n.children||[]).forEach((c,i)=>walk(c,p.concat([i])));
  })(root,[]);
  return out;
}
"""

WRITE_JS = COMMON_JS + r"""
const SPEC = %(spec)s, REPLACE = %(replace)s;
const errors=[], plans=[];
for(const s of SPEC){
  const base=figma.getNodeById(s.base);
  if(!base || !top(base)){ errors.push(s.state+': base node '+s.base+' ('+s.baseState+') is not a top-level frame'); continue; }
  const existing=base.parent.children.filter(n=>n.name===s.state);
  if(existing.length && !REPLACE){ errors.push(s.state+': a frame with this name exists; pass --replace to regenerate it'); continue; }
  const ops=[];
  for(const c of s.changes){
    const label=c.op+' '+c.path.join('/');
    const hits=resolve(base,c.path);
    if(hits.length!==1){ errors.push(s.state+': '+label+' matches '+hits.length+' layers in '+s.baseState+'; it must match exactly one'); continue; }
    const n=hits[0];
    if(c.op==='text' && n.type!=='TEXT'){ errors.push(s.state+': '+label+' is a '+n.type+', not a TEXT layer'); continue; }
    if(c.op==='text' && typeof n.fontName!=='object'){ errors.push(s.state+': '+label+' mixes fonts; design this state in full'); continue; }
    if(c.op==='hide' && (!n.parent.layoutMode || n.parent.layoutMode==='NONE')){
      errors.push(s.state+': '+label+' sits in a fixed-position parent ('+n.parent.name+'); hiding it would leave a gap, so design this state in full'); continue; }
    if(c.op==='hide' && !n.visible){ errors.push(s.state+': '+label+' is already hidden in '+s.baseState); continue; }
    ops.push({c, p:pathOf(base,n)});
  }
  plans.push({s, base, existing, ops});
}
if(errors.length) throw new Error('VARIANT_REFUSED '+JSON.stringify(errors));
const out=[];
for(const {s, base, existing, ops} of plans){
  existing.forEach(n=>n.remove());
  const right=Math.max(...base.parent.children.map(n=>n.x+n.width));
  const v=base.clone(); v.name=s.state; v.x=right+80; v.y=base.y;
  const mains=[]; (function w(n){ if(n.type==='COMPONENT'){ mains.push(n); return; } (n.children||[]).forEach(w); })(base);
  for(const m of mains){
    const c=at(v,pathOf(base,m)), par=c.parent, inst=m.createInstance();
    par.insertChild(par.children.indexOf(c),inst);
    if(!par.layoutMode || par.layoutMode==='NONE'){ inst.x=c.x; inst.y=c.y; }
    inst.resize(c.width,c.height); inst.layoutAlign=c.layoutAlign; inst.layoutGrow=c.layoutGrow; inst.visible=c.visible;
    c.remove();
  }
  for(const {c,p} of ops){
    const n=at(v,p);
    if(c.op==='hide') n.visible=false;
    else { await figma.loadFontAsync(n.fontName); n.characters=c.value; }
  }
  (function w(n){ if(n.type==='INSTANCE') return;
    if(n.layoutMode && n.layoutMode!=='NONE') n.children.forEach(k=>{ const y=k.y, x=k.x; k.y=y+0.5; k.y=y; k.x=x+0.5; k.x=x; });
    (n.children||[]).forEach(w); })(v);
  out.push({state:s.state, swapped:mains.map(m=>pathOf(base,m).join('.')), geometry:snapshot(v)});
}
return JSON.stringify(out);
"""

READ_JS = COMMON_JS + r"""
const SPEC = %(spec)s, out={};
for(const s of SPEC){
  const base=figma.getNodeById(s.base);
  const frames=base.parent.children.filter(n=>n.name===s.state);
  out[s.state]={count:frames.length, id:frames.length===1?frames[0].id:null,
                base:snapshot(base), variant:frames.length===1?snapshot(frames[0]):null,
                targets:s.changes.map(c=>{ const h=resolve(base,c.path); return h.length===1?pathOf(base,h[0]).join('.'):null; })};
}
return JSON.stringify(out);
"""


def eval_js(fig: Path, code: str, write: bool) -> object:
    cmd = ["openpencil", "eval", str(fig), "--stdin"] + (["-w"] if write else [])
    r = subprocess.run(cmd, input=code, text=True, capture_output=True)
    text = r.stdout + r.stderr
    if "VARIANT_REFUSED " in text:
        raw = text.split("VARIANT_REFUSED ", 1)[1].splitlines()[0]
        try:
            raise dv.VariantError("\n".join(json.loads(raw)))
        except json.JSONDecodeError:
            raise dv.VariantError(raw)
    line = next((ln for ln in r.stdout.splitlines() if ln.startswith('"')), None)
    if r.returncode or line is None:
        detail = next((ln for ln in text.splitlines() if ln.startswith("✗")), text.strip()[-300:])
        raise RuntimeError(f"openpencil eval failed on {fig}: {detail}")
    return json.loads(json.loads(line))


def compare(state: dict, written: dict, change_ops: list[dict]) -> list[str]:
    """Problems with a reopened variant: its layers, text, visibility, and saved geometry."""
    if state["count"] != 1:
        return [f"expected one frame named after the state after reopening, found {state['count']}"]
    base, var = state["base"], state["variant"]
    if len(base) != len(var):
        return [f"has {len(var)} layers, base has {len(base)}; only text and visibility may differ"]
    targets = dict(zip(state["targets"], change_ops))
    swapped = set(written["swapped"])
    problems = []
    for b, v in zip(base, var):
        where = f"layer {v['p'] or '(frame)'} '{v['name']}'"
        if b["p"] != v["p"]:
            return [f"layer order differs from the base at {where}"]
        if b["type"] != v["type"] and not (b["type"] == "COMPONENT" and v["type"] == "INSTANCE" and b["p"] in swapped):
            problems.append(f"{where} is {v['type']}, base has {b['type']}")
        if v["p"] and b["name"] != v["name"]:
            problems.append(f"{where} was renamed (base '{b['name']}')")
        op = targets.get(b["p"])
        if b["chars"] != v["chars"] and not (op and op["op"] == "text"):
            problems.append(f"{where} text changed without a text change in the contract")
        if op and op["op"] == "text" and v["chars"] != op["value"]:
            problems.append(f"{where} text is '{v['chars']}', expected '{op['value']}'")
        if b["visible"] != v["visible"] and not (op and op["op"] == "hide"):
            problems.append(f"{where} visibility changed without a hide change in the contract")
        if op and op["op"] == "hide" and v["visible"]:
            problems.append(f"{where} is still visible")
    saved = {g["p"]: g["g"] for g in var}
    for g in written["geometry"]:
        if g["p"] and any(abs(a - b) > GEOMETRY_TOLERANCE for a, b in zip(g["g"], saved.get(g["p"], g["g"]))):
            problems.append(f"layer {g['p']} '{g['name']}' was saved at {saved[g['p']]} but laid out at {g['g']}: "
                            f"OpenPencil did not save the reflow; design this state in full")
            break
    return problems


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--contract", required=True, type=Path)
    ap.add_argument("--candidate", required=True, type=Path, help="OpenPencil .fig candidate copy (written in place)")
    ap.add_argument("--state", action="append", help="variant State ID to generate (repeatable; default all)")
    ap.add_argument("--replace", action="store_true", help="regenerate frames that already exist")
    a = ap.parse_args(argv)

    try:
        if a.candidate.suffix != ".fig" or not a.candidate.is_file():
            raise dv.VariantError(f"--candidate must be an existing OpenPencil .fig file: {a.candidate}")
        rows = dv.read_table(a.contract)
        if rows is None:
            raise dv.VariantError(f"{a.contract} has no ## {dv.HEADING} section")
        states = screen_states(a.contract)
        variants = dv.validate(rows, states)
        chosen = a.state or list(variants)
        unknown = [s for s in chosen if s not in variants]
        if unknown:
            raise dv.VariantError(f"not variant states in the contract: {', '.join(unknown)}")
        spec = []
        for state in chosen:
            row = variants[state]
            base = states[row["Base state"]]
            if base["Design node ID"] in ("Pending", "external"):
                raise dv.VariantError(f"variant {state}: base {row['Base state']} has no design node yet; "
                                      f"design and record the base first")
            spec.append({"state": state, "baseState": row["Base state"], "base": base["Design node ID"],
                         "changes": dv.parse_changes(row["Changes"], state)})
    except dv.VariantError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2

    try:
        written = {w["state"]: w for w in eval_js(a.candidate, WRITE_JS % {
            "spec": json.dumps(spec), "replace": json.dumps(a.replace)}, write=True)}
        reread = eval_js(a.candidate, READ_JS % {"spec": json.dumps(spec)}, write=False)
    except dv.VariantError as exc:
        print(f"FAIL: refused, nothing written:\n{exc}", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1

    failed, ids = False, []
    for s in spec:
        problems = compare(reread[s["state"]], written[s["state"]], s["changes"])
        if problems:
            failed = True
            print(f"FAIL {s['state']}: " + "; ".join(problems[:5]))
        else:
            ids.append((reread[s["state"]]["id"], s["base"]))
            print(f"PASS {s['state']}: frame {reread[s['state']]['id']} from {s['baseState']} "
                  f"({len(s['changes'])} change(s))")
    if ids:
        nodes = " ".join(f"--node {i} --variant {i}={b}" for i, b in ids)
        print(f"next: python3 harness/scripts/design_adapters/design_check.py --source <source.fig> "
              f"--candidate {a.candidate} {nodes} --out <artifact-dir>")
    return 1 if failed else 0


def screen_states(contract: Path) -> dict[str, dict]:
    """{State ID: row} from ## Screen States (only the columns variants need)."""
    lines = contract.read_text(encoding="utf-8").splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.startswith("## Screen States")), None)
    if start is None:
        raise dv.VariantError(f"{contract} has no ## Screen States")
    header, out = None, {}
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        if not line.startswith("|"):
            continue
        cells = dv._cells(line)
        if header is None:
            header = cells
            continue
        if all(set(c) <= set(":-") for c in cells):
            continue
        row = dict(zip(header, cells))
        if "State ID" in row:
            out[row["State ID"]] = row
    return out


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
