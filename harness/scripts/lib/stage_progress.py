"""Stage progress for a `.scratch/<YYYY-MM-DD>-<feature-id>/` workspace, computed from receipts.

One `summary.md` per workspace, every lane. Its Stage Progress table is generated from
`evidence/stage-receipts.jsonl`, never edited by hand:

  - a stage gate (`check-stage-artifacts.sh`) appends a receipt when it passes;
  - `record-stage.py` appends one for stages without a gate: after a wrapped command exits 0,
    or with an explicit N/A / Blocked reason, or an existing evidence path.

Rows come from `harness/templates/summary-profiles/<profile>.md`. A feature uses
`harness-planning` plus `sliced-lane-generator` once per slice in the `implementation-plan.md`
`## Slices` table (a legacy workspace: `feature_list.json`) (Scope = slice id); before the plan
has slices it shows only the planning rows. A fix pass adds `harness-fix` rows (Scope = `fix`).
A bug fix (`**Type**: bugfix` or a `-fix-` workspace) uses `bug-fixing`; one written before
2026-12-09 (it has `test-plan.md`) uses `bug-fixing-legacy`. A workspace with `android_logic_map.md` starts with
`android-to-ios-migration`.

A row is Complete when every platform seen in this workspace's receipts has a passing receipt
(a receipt without a platform covers all). Later receipts replace earlier ones for the same
stage, scope, and platform.

A receipt for one platform also stores `source_sha256`, a fingerprint of that app's working tree
(tracked and untracked, not ignored, files), so a later gate can tell whether the code it would
check is the code an earlier stage already proved (see stage_gates.py).
"""

from __future__ import annotations

import os
import datetime as _dt
import hashlib
import json
import re
import subprocess
from pathlib import Path

START, END = "<!-- STAGE_PROGRESS_START -->", "<!-- STAGE_PROGRESS_END -->"
RECEIPTS = "evidence/stage-receipts.jsonl"
FEATURE_SCOPE, FIX_SCOPE = "—", "fix"
DONE = {"Complete", "Complete (legacy)", "N/A"}
STATUS_HEADER = re.compile(r"^\*\*Status\*\*:.*$", re.M)
TYPE_HEADER = re.compile(r"^\*\*Type\*\*:\s*(.+)$", re.M)
HARNESS_ROOT = Path(os.path.abspath(__file__)).parents[3].resolve()
PROFILE_DIR = HARNESS_ROOT / "harness/templates/summary-profiles"


class ProgressError(Exception):
    pass


# --- profiles -----------------------------------------------------------------

def profile_stages(name: str) -> list[str]:
    path = PROFILE_DIR / f"{name}.md"
    if not path.is_file():
        raise ProgressError(f"missing stage profile {path}")
    stages = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.startswith("|") or len(cells) < 2 or cells[0] in ("Stage", "") or set(cells[0]) <= {"-"}:
            continue
        stages.append(cells[0])
    return stages


def profile_roles(name: str) -> dict[str, str]:
    """{stage: role} from a profile's optional Role column (a role, or `orchestrator`)."""
    path = PROFILE_DIR / f"{name}.md"
    if not path.is_file():
        raise ProgressError(f"missing stage profile {path}")
    roles, col = {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells[0] == "Stage":
            col = cells.index("Role") if "Role" in cells else None
        elif col is not None and len(cells) > col and cells[col] and not set(cells[0]) <= {"-"}:
            roles[cells[0]] = cells[col]
    return roles


def all_profile_roles() -> dict[str, str]:
    """{stage: role} across every profile; a stage assigned different roles in two profiles is left out."""
    merged: dict[str, set[str]] = {}
    for p in PROFILE_DIR.glob("*.md"):
        for stage, role in profile_roles(p.stem).items():
            merged.setdefault(stage, set()).add(role)
    return {stage: roles.pop() for stage, roles in merged.items() if len(roles) == 1}


def all_profile_stages() -> set[str]:
    return {s for p in PROFILE_DIR.glob("*.md") for s in profile_stages(p.stem)}


def summary_path(ws: Path) -> Path:
    return ws / "summary.md"


def workspace_type(ws: Path) -> str:
    text = summary_path(ws).read_text(encoding="utf-8") if summary_path(ws).is_file() else ""
    m = TYPE_HEADER.search(text)
    kind = m.group(1).strip().lower() if m else ""
    if kind.startswith("bug") or re.match(r"^\d{4}-\d{2}-\d{2}-fix-", ws.name):
        return "bugfix"
    return "feature"


def _slice_plan():
    import slice_plan  # local: slice_plan imports this module
    return slice_plan


def slice_ids(ws: Path) -> list[str]:
    path = ws / "feature_list.json"
    if not path.is_file():
        sp = _slice_plan()
        if not sp.is_sliced(ws):
            return []
        try:
            return [sp._strip(r["Slice"]) for r in sp.slices(ws)]
        except sp.PlanError as exc:
            raise ProgressError(str(exc)) from exc
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ProgressError(f"{path}: invalid JSON ({exc})") from exc
    return [str(f["id"]) for f in data.get("features", []) if isinstance(f, dict) and f.get("id")]


def slice_progress(ws: Path) -> tuple[int, int, str]:
    """(passing, total, next slice id or '') — from receipts, or a legacy feature_list.json."""
    path = ws / "feature_list.json"
    if not path.is_file():
        sp = _slice_plan()
        if not sp.is_sliced(ws):
            return 0, 0, ""
        try:
            ids = [sp._strip(r["Slice"]) for r in sp.slices(ws)]
        except sp.PlanError:
            return 0, 0, ""
        states = {sid: sp.status(ws, sid) for sid in ids}
        passing = sum(1 for v in states.values() if v == "passing")
        return passing, len(ids), next((sid for sid in ids if states[sid] != "passing"), "")
    feats = [f for f in json.loads(path.read_text(encoding="utf-8")).get("features", []) if isinstance(f, dict)]
    passing = sum(1 for f in feats if f.get("status") == "passing")
    nxt = next((str(f.get("id")) for f in sorted(feats, key=lambda f: f.get("priority", 0))
                if f.get("status") != "passing"), "")
    return passing, len(feats), nxt


def expected_rows(ws: Path, receipts: list[dict]) -> list[tuple[str, str]]:
    """Ordered (scope, stage) rows for this workspace."""
    rows: list[tuple[str, str]] = []
    if (ws / "android_logic_map.md").is_file():
        rows += [(FEATURE_SCOPE, s) for s in profile_stages("android-to-ios-migration")]
    kind = workspace_type(ws)
    if kind == "bugfix":
        profile = "bug-fixing-legacy" if (ws / "test-plan.md").is_file() else "bug-fixing"
        rows += [(FEATURE_SCOPE, s) for s in profile_stages(profile)]
    else:
        rows += [(FEATURE_SCOPE, s) for s in profile_stages("harness-planning")]
        generator_stages = profile_stages("sliced-lane-generator")
        retired_install = "Install App To Device"
        recorded_installs = {r.get("scope") for r in receipts if r["stage"] == retired_install}
        for sid in slice_ids(ws):
            rows += [(sid, s) for s in generator_stages]
            # Retiring the stage must not reorder already committed slice summaries.
            if sid in recorded_installs and retired_install not in generator_stages:
                rows.append((sid, retired_install))
    if any(r.get("scope") == FIX_SCOPE for r in receipts):
        rows += [(FIX_SCOPE, s) for s in profile_stages("harness-fix")]
    for r in receipts:  # stages recorded outside the profile still show (e.g. an extra slice)
        key = (r.get("scope") or FEATURE_SCOPE, r["stage"])
        if key not in rows:
            rows.append(key)
    return rows


# --- receipts -----------------------------------------------------------------

def read_receipts(ws: Path) -> list[dict]:
    path = ws / RECEIPTS
    if not path.is_file():
        return []
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ProgressError(f"{path}:{n}: invalid receipt ({exc})") from exc
        if not isinstance(rec, dict) or "stage" not in rec or rec.get("status") not in ("complete", "na", "blocked"):
            raise ProgressError(f"{path}:{n}: receipt needs 'stage' and status complete|na|blocked")
        out.append(rec)
    return out


def _git_head(path: Path) -> str:
    try:
        res = subprocess.run(["git", "-C", str(path), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, timeout=10)
        return res.stdout.strip() if res.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def source_fingerprint(app: Path) -> str:
    """SHA-256 over every tracked and untracked (not ignored) file of an app checkout; '' if not a git checkout."""
    try:
        res = subprocess.run(["git", "-C", str(app), "ls-files", "-co", "--exclude-standard", "-z"],
                             capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if res.returncode != 0:
        return ""
    digest = hashlib.sha256()
    for name in sorted({n for n in res.stdout.split(b"\0") if n}):
        path = app / name.decode("utf-8", "surrogateescape")
        if path.is_file() and not path.is_symlink():
            digest.update(name + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def fresh_gate_problem(ws: Path, slice_id: str, platform: str, stage: str, current: str) -> str | None:
    # A slice may have a later aggregate receipt after platform-specific receipts.
    # That receipt has no source fingerprint, so it must not supersede this platform's evidence.
    recs = [r for r in read_receipts(ws)
            if r["stage"] == stage and r.get("scope") == slice_id and r.get("platform") == platform]
    if not recs or recs[-1].get("status") != "complete":
        return f"no complete {stage} receipt for {slice_id} ({platform}); run the {stage} gate"
    if recs[-1].get("source_sha256") != current:
        return (f"{platform} source changed since {stage} was recorded at {recs[-1]['time']}; rerun the "
                f"{stage} gate and every exit gate after it")
    return None


def append_receipt(ws: Path, stage: str, status: str, *, scope: str = FEATURE_SCOPE, platform: str = "",
                   command: str = "", note: str = "", evidence: str = "", source: str = "record") -> dict:
    if status not in ("complete", "na", "blocked"):
        raise ProgressError(f"unknown receipt status {status}")
    root = ws.parent.parent
    if stage in ("Update State", "Clean Exit") and scope not in (FEATURE_SCOPE, FIX_SCOPE) and status in ("complete", "na"):
        from slice_commits import validate
        try:
            validate(ws, scope, read_receipts(ws))
        except (ValueError, KeyError, OSError) as exc:
            raise ProgressError(str(exc)) from exc
    rec = {
        "time": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "stage": stage,
        "scope": scope or FEATURE_SCOPE,
        "platform": platform,
        "status": status,
        "source": source,
        "command": command,
        "evidence": evidence,
        "note": note,
        "commit": _git_head(root),
    }
    if platform and (root / platform).is_dir():
        rec["app_commit"] = _git_head(root / platform)
        fingerprint = source_fingerprint(root / platform)
        if fingerprint:
            rec["source_sha256"] = fingerprint
    path = ws / RECEIPTS
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


# --- table --------------------------------------------------------------------

def required_platforms(receipts: list[dict]) -> list[str]:
    return sorted({r["platform"] for r in receipts if r.get("platform") and r.get("source") != "legacy"})


def latest_receipts(receipts: list[dict]) -> dict[tuple[str, str], dict[str, dict]]:
    """{(scope, stage): {platform: receipt}} holding only the receipts still in force ("" = every platform)."""
    required = set(required_platforms(receipts))
    latest: dict[tuple[str, str], dict[str, dict]] = {}
    for r in receipts:
        per_platform = latest.setdefault((r.get("scope") or FEATURE_SCOPE, r["stage"]), {})
        if not r.get("platform"):
            per_platform.clear()  # a receipt for every platform replaces earlier per-platform ones
        per_platform[r.get("platform") or ""] = r
    for per_platform in latest.values():
        if per_platform.get("", {}).get("status") == "blocked" and required and required <= set(per_platform):
            del per_platform[""]  # every platform was recorded after the block, so the block is over
    return latest


def rows_with_status(ws: Path) -> list[dict]:
    receipts = read_receipts(ws)
    required = required_platforms(receipts)
    latest = latest_receipts(receipts)
    rows = []
    for scope, stage in expected_rows(ws, receipts):
        recs = latest.get((scope, stage), {})
        newest = max(recs.values(), key=lambda r: r["time"]) if recs else None
        if not recs:
            status = "Pending"
        elif any(r["status"] == "blocked" for r in recs.values()):
            status = "Blocked"
        elif all(r["status"] == "na" for r in recs.values()):
            status = "N/A"
        else:
            covered = set(recs) if "" not in recs else set(required) | {""}
            if not set(required) <= covered:
                status = "Partial"
            elif any(r.get("source") == "legacy" for r in recs.values()):
                status = "Complete (legacy)"
            else:
                status = "Complete"
        platforms = ", ".join(sorted(p for p in recs if p)) or ("all" if recs else "—")
        note = ""
        if newest:
            note = newest.get("note") or newest.get("command") or newest.get("evidence") or ""
        rows.append({"scope": scope, "stage": stage, "status": status, "platforms": platforms,
                     "time": newest["time"][:16].replace("T", " ") if newest else "—", "note": note})
    return rows


def _cell(text: str, limit: int = 110) -> str:
    text = " ".join(str(text).split()).replace("|", "\\|")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def render_table(ws: Path) -> str:
    lines = [START,
             "<!-- Generated by harness/scripts/record-stage.py from evidence/stage-receipts.jsonl. "
             "Do not edit; record the stage instead. -->",
             "",
             "| Stage | Scope | Platform | Status | Timestamp | Notes |",
             "|---|---|---|---|---|---|"]
    for r in rows_with_status(ws):
        lines.append(f"| {r['stage']} | {r['scope']} | {r['platforms']} | {r['status']} | {r['time']} | {_cell(r['note'])} |")
    lines.append(END)
    return "\n".join(lines)


def derived_status(ws: Path) -> str:
    rows = rows_with_status(ws)
    pending = next((r for r in rows if r["status"] not in DONE), None)
    if pending is None:
        return "Complete"
    where = pending["stage"] if pending["scope"] == FEATURE_SCOPE else f"{pending['scope']} {pending['stage']}"
    return f"In Progress — next: {where} ({pending['status']})"


def rendered_summary(ws: Path) -> str:
    path = summary_path(ws)
    if not path.is_file():
        raise ProgressError(f"missing {path}; create it from harness/templates/summary-template.md")
    text = path.read_text(encoding="utf-8")
    table = render_table(ws)
    if START in text and END in text:
        before, rest = text.split(START, 1)
        _, after = rest.split(END, 1)
        text = before + table + after
    elif re.search(r"^## Stage Progress\s*$", text, re.M):
        text = re.sub(r"(^## Stage Progress\s*\n)(.*?)(?=^## |\Z)",
                      lambda m: m.group(1) + "\n" + table + "\n\n", text, count=1, flags=re.M | re.S)
    else:
        m = re.search(r"^## ", text, re.M)
        section = "## Stage Progress\n\n" + table + "\n\n"
        text = text[: m.start()] + section + text[m.start():] if m else text.rstrip() + "\n\n" + section
    status = f"**Status**: {derived_status(ws)}"
    text = STATUS_HEADER.sub(lambda _: status, text, count=1) if STATUS_HEADER.search(text) else text
    return text


def render(ws: Path) -> bool:
    """Rewrite summary.md's generated parts. Returns True when the file changed."""
    path = summary_path(ws)
    if START not in path.read_text(encoding="utf-8"):
        import_legacy(ws)  # keep a hand-written table's completed rows before replacing it
    new = rendered_summary(ws)
    if new == path.read_text(encoding="utf-8"):
        return False
    path.write_text(new, encoding="utf-8")
    return True


def order_problems(rows: list[dict]) -> list[str]:
    """A stage left open while a later stage of the same scope is done."""
    problems = []
    by_scope: dict[str, list[dict]] = {}
    for r in rows:
        by_scope.setdefault(r["scope"], []).append(r)
    for scope, scoped in by_scope.items():
        for i, r in enumerate(scoped):
            if r["status"] in DONE:
                continue
            later = next((x for x in scoped[i + 1:] if x["status"] in DONE), None)
            if later:
                label = "" if scope == FEATURE_SCOPE else f" [{scope}]"
                problems.append(f"'{r['stage']}'{label} is {r['status']} but the later stage "
                                f"'{later['stage']}' is {later['status']}; record it, or record N/A/Blocked with a reason")
    return problems


def check(ws: Path, *, require_complete: bool = False, scope: str | None = None,
          through: str | None = None) -> list[str]:
    problems = []
    path = summary_path(ws)
    if not path.is_file():
        return [f"{path} is missing"]
    text = path.read_text(encoding="utf-8")
    if START not in text or END not in text:
        problems.append(f"{path} has no generated Stage Progress table; run "
                        f"`python3 harness/scripts/record-stage.py {ws_rel(ws)} --render`")
    elif rendered_summary(ws) != text:
        problems.append(f"{path} Stage Progress or Status differs from the receipts (edited by hand, or not "
                        f"re-rendered); run `python3 harness/scripts/record-stage.py {ws_rel(ws)} --render`")
    rows = rows_with_status(ws)
    if scope is not None:
        rows = [r for r in rows if r["scope"] == scope]
        if not rows:
            problems.append(f"no stages recorded for scope '{scope}'")
    problems += order_problems(rows)
    from slice_commits import validate
    for item in rows:
        if item["stage"] in ("Update State", "Clean Exit") and item["scope"] not in (FEATURE_SCOPE, FIX_SCOPE) and item["status"] in DONE:
            try:
                validate(ws, item["scope"], read_receipts(ws))
            except (ValueError, KeyError, OSError) as exc:
                problems.append(str(exc))
    if through is not None:
        names = [r["stage"] for r in rows]
        if through not in names:
            problems.append(f"stage '{through}' is not in this workspace's rows")
        else:
            rows = rows[: names.index(through) + 1]
    if require_complete:
        problems += [f"'{r['stage']}'" + ("" if r["scope"] == FEATURE_SCOPE else f" [{r['scope']}]") +
                     f" is {r['status']}" for r in rows if r["status"] not in DONE]
    return problems


def status_line(ws: Path) -> str:
    rows = rows_with_status(ws)
    done = sum(1 for r in rows if r["status"] in DONE)
    line = f"stages {done}/{len(rows)}"
    nxt = next((r for r in rows if r["status"] not in DONE), None)
    if nxt:
        where = nxt["stage"] if nxt["scope"] == FEATURE_SCOPE else f"{nxt['scope']} {nxt['stage']}"
        line += f" · next: {where} ({nxt['status']})"
    passing, total, nxt_slice = slice_progress(ws)
    if total:
        line += f" · slices {passing}/{total} passing" + (f", next {nxt_slice}" if nxt_slice else "")
    problems = order_problems(rows)
    if problems:
        line += f" · ORDER: {problems[0]}"
    return line


def import_legacy(ws: Path) -> list[str]:
    """Turn a hand-written Stage Progress table into legacy receipts (stages without a receipt only)."""
    text = summary_path(ws).read_text(encoding="utf-8")
    m = re.search(r"^## Stage Progress\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m or START in m.group(1):
        return []
    have = {(r.get("scope") or FEATURE_SCOPE, r["stage"]) for r in read_receipts(ws)}
    imported = []
    for line in m.group(1).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.startswith("|") or len(cells) < 2 or cells[0] in ("Stage", "") or set(cells[0]) <= {"-"}:
            continue
        stage, status = cells[0], cells[1]
        note = cells[3] if len(cells) > 3 else ""
        if (FEATURE_SCOPE, stage) in have:
            continue
        if re.search(r"complete|✅", status, re.I):
            kind = "complete"
        elif re.fullmatch(r"n/?a", status, re.I):
            kind = "na"
        else:
            continue  # Pending / In Progress stay unrecorded
        append_receipt(ws, stage, kind, note=f"Imported from the hand-written table: {note}".strip(),
                       source="legacy")
        imported.append(stage)
    return imported


def ws_rel(ws: Path) -> str:
    try:
        return ws.resolve().relative_to(ws.resolve().parent.parent).as_posix()
    except ValueError:
        return str(ws)
