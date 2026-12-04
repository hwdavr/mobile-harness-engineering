"""Variant states: a UI state whose design frame is generated from a base state's frame.

`UI_contract.md` may hold a `## Variant States` table:

| State ID | Base state | Changes |
|---|---|---|
| owner-only | manage-access-shared | hide userRow2; hide userRow3; text header/Text=Only you |

A variant's frame differs from its base frame only by:
- `text <layer path>=<value>`: new characters for an existing TEXT layer;
- `hide <layer path>`: hide an existing layer whose parent uses auto-layout, so the layout reflows.

Anything else (new layers, moved or resized layers, a fixed-position parent, another viewport) is a
full design. A layer path is layer names separated by `/`; it matches the layer whose name is the last
segment and whose ancestors inside the base frame include the earlier segments in order. It must match
exactly one layer. Values cannot contain `;` or `|`.

Shared by `check-ui-contract.py` (validation) and `design_adapters/make_variants.py` (generation).
"""

from __future__ import annotations

import re
from pathlib import Path

HEADING = "Variant States"
COLUMNS = ["State ID", "Base state", "Changes"]
CHANGE = re.compile(r"^(?:(?P<hide>hide)\s+(?P<hpath>\S(?:.*\S)?)|(?P<text>text)\s+(?P<tpath>[^=]*\S)\s*=(?P<value>.*))$")


class VariantError(ValueError):
    pass


def _cells(line: str) -> list[str]:
    return [c.strip().strip("`").strip() for c in line.strip()[1:-1].split("|")]


def read_table(contract: Path) -> list[dict] | None:
    """Rows of `## Variant States`, or None when the contract has no such section."""
    lines = contract.read_text(encoding="utf-8").splitlines()
    start = next((i for i, line in enumerate(lines) if re.match(rf"^##\s+{HEADING}(\s|$)", line)), None)
    if start is None:
        return None
    rows = []
    for line in lines[start + 1:]:
        if re.match(r"^#{1,2} ", line):
            break
        if not (line.startswith("|") and line.rstrip().endswith("|")):
            continue
        cells = _cells(line)
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        rows.append(cells)
    if not rows or rows[0] != COLUMNS:
        raise VariantError(f"{contract} ## {HEADING} needs columns: {', '.join(COLUMNS)}")
    out = []
    for cells in rows[1:]:
        if len(cells) != len(COLUMNS) or any(not c or "<" in c or ">" in c for c in cells):
            raise VariantError(f"{contract} ## {HEADING} has an incomplete or placeholder row: {' | '.join(cells)}")
        out.append(dict(zip(COLUMNS, cells)))
    if not out:
        raise VariantError(f"{contract} ## {HEADING} has no rows; remove the section or add a variant")
    return out


def parse_path(text: str) -> list[str]:
    segs = [s.strip() for s in text.split("/")]
    if not segs or any(not s for s in segs):
        raise VariantError(f"layer path '{text}' has an empty segment")
    return segs


def parse_changes(text: str, state: str = "") -> list[dict]:
    """`hide a/b; text c=Value` → [{"op": "hide", "path": [...]}, {"op": "text", "path": [...], "value": ...}]."""
    where = f"variant {state}: " if state else ""
    changes, seen = [], set()
    for part in text.split(";"):
        part = part.strip()
        if not part:
            continue
        m = CHANGE.match(part)
        if not m:
            raise VariantError(f"{where}'{part}' is not `hide <layer path>` or `text <layer path>=<value>`; "
                               f"any other change needs a full design")
        if m["hide"]:
            change = {"op": "hide", "path": parse_path(m["hpath"])}
        else:
            change = {"op": "text", "path": parse_path(m["tpath"]), "value": m["value"].strip()}
        key = "/".join(change["path"])
        if key in seen:
            raise VariantError(f"{where}layer '{key}' is changed twice")
        seen.add(key)
        changes.append(change)
    if not changes:
        raise VariantError(f"{where}no changes; a state identical to its base is not a separate state")
    return changes


def validate(rows: list[dict], states: dict[str, dict]) -> dict[str, dict]:
    """Check variant rows against the Screen States rows ({state id: row}); return {variant: row}."""
    variants = {}
    for row in rows:
        state, base = row["State ID"], row["Base state"]
        if state in variants:
            raise VariantError(f"variant {state} is listed twice in ## {HEADING}")
        if state not in states:
            raise VariantError(f"variant {state} is not a row of ## Screen States")
        if base not in states:
            raise VariantError(f"variant {state}: base state {base} is not a row of ## Screen States")
        if base == state:
            raise VariantError(f"variant {state} cannot be its own base")
        parse_changes(row["Changes"], state)
        variants[state] = row
    for state, row in variants.items():
        base = row["Base state"]
        if base in variants:
            raise VariantError(f"variant {state}: base {base} is itself a variant; use a designed state as the base")
        s, b = states[state], states[base]
        if s["Viewport"] != b["Viewport"]:
            raise VariantError(f"variant {state}: viewport {s['Viewport']} differs from base {base} "
                               f"({b['Viewport']}); another viewport needs a full design")
        if s["Design source"] != "Pending" and s["Design source"] != b["Design source"]:
            raise VariantError(f"variant {state}: design source {s['Design source']} differs from base "
                               f"{base} ({b['Design source']})")
        if s["Design source"] != "Pending" and b["Design node role"] != "screen-frame":
            raise VariantError(f"variant {state}: base {base} must be a design-tool screen-frame")
    return variants
