#!/usr/bin/env python3
"""Slice contract of a sliced-lane workspace, read from the files that own each fact.

Owners (workspaces planned on or after 2026-12-08):

  implementation-plan.md
    ## Slices                               one row per user story: title, priority, dependencies,
                                            independent test, UI and visual ownership, journey decision
    ## Rule Applicability                   Required rule -> planned work and evidence
    ## Verification Strategy
      ### Acceptance Coverage               user story and test layer -> requirement IDs
    ## Platform Capability & Environment Contract
                                            platform-bound declaration; real boundary tests; matrix
  tasks.md                                  `## US-n — <title>` sections of `- [ ] T### ...` tasks
  summary.md  `## Slice US-n`               written during the slice, never approved:
      ### Tests[ — <platform>]              acceptance test table; tests are found by their AC tag
      ### Production Journey[ — <platform>] journey test, when the slice requires one
      ### UI State Verification[ — <platform>]  review capture and structural check per state
      ### Test Evidence[ — <platform>]      executed command and exit status per test
      ### IME Production Boundary           when UI_contract.md declares IME State Coverage
  (a workspace dated 2026-12-10 or later has neither of the two tables above: tests are tagged)
  evidence/stage-receipts.jsonl             slice status (derived, never hand-edited)

Gates written against the earlier `feature_list.json` + `test-plan.md` pair read the views this
module renders (`features`, `test-plan`); a legacy workspace keeps its own files and is not
rendered. Views are generated: edit the owning file named above, never the view.

  slice_plan.py features  <workspace> [--tested-only]
  slice_plan.py test-plan <workspace> [--tested-only]
  slice_plan.py status    <workspace>
  slice_plan.py check     <workspace> [--planning]
  slice_plan.py recorded-tests <workspace> --output <dir>

recorded-tests writes the test sources a finished feature is checked against into <dir> and prints
their app commit; it prints nothing when the current source applies (see finished_commit).
--tested-only limits a view to slices whose summary section already has a Tests table.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent))
sys.path.insert(0, str(Path(os.path.abspath(__file__)).parents[1]))
import harness_platform  # noqa: E402
import stage_progress as sp  # noqa: E402
import test_tags  # noqa: E402
import spec_change  # noqa: E402
from slice_commits import manifest_path  # noqa: E402

PLATFORMS = ("android", "ios")
SLICE_COLUMNS = ["Slice", "Title", "Priority", "Depends on", "Independent test", "Affects UI",
                 "Visual verification", "Journey required", "Journey reason"]
COVERAGE_COLUMNS = ["Source requirement", "Capability file", "Requirement summary", "User story",
                    "Test layer", "Handling"]
# A plan groups its requirement IDs by story and layer; earlier plans have one COVERAGE_COLUMNS row per ID.
GROUPED_COVERAGE_COLUMNS = ["User story", "Test layer", "Requirements"]
ACCEPTANCE_HEADER = ("| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) "
                     "| Setup and action | Required assertions | Exact command |")
# A workspace dated test_tags.TAGGED_FROM or later: tests are found by the AC tag in their comments.
TAGGED_ACCEPTANCE_HEADER = ("| Test ID | Covers AC | Test layer | Shared scenario(s) "
                            "| Setup and action | Required assertions |")
_SCANS: dict = {}
JOURNEY_COLUMNS = ["Journey acceptance test ID", "Production entry point", "Test file and method",
                   "User actions", "Return boundary", "Post-return assertion"]
UI_COLUMNS = ["Stage ID", "Review capture (test#method)", "Structural check (test#method)", "Command"]
EVIDENCE_COLUMNS = ["Test ID", "Executed command", "Exit status", "Result"]
TASK_LINE = re.compile(r"^- \[( |x|X)\] (T\d{3,})\b(.*)$")
STORY = re.compile(r"^US-\d+$")


class PlanError(Exception):
    pass


# --- markdown helpers -----------------------------------------------------------

def _strip(cell: str) -> str:
    cell = cell.strip()
    if len(cell) >= 2 and cell.startswith("`") and cell.endswith("`"):
        cell = cell[1:-1]
    return cell.strip()


def section(text: str, heading: str, level: int = 2) -> str | None:
    """Body of the first `#{level} <heading>` (optional trailing note); None when absent."""
    marks = "#" * level
    m = re.search(rf"^{marks} {re.escape(heading)}(?:\s.*)?$", text, re.M)
    if not m:
        return None
    rest = text[m.end():]
    end = re.search(rf"^#{{1,{level}}} ", rest, re.M)
    return rest[: end.start()] if end else rest


def table(body: str | None, columns: list[str] | None = None) -> list[dict[str, str]] | list[list[str]]:
    """Rows of the first markdown table in body; dicts keyed by header when columns is given."""
    if not body:
        return []
    lines = [ln for ln in body.splitlines() if ln.startswith("|")]
    if not lines:
        return []
    header = [c.strip() for c in lines[0].strip().strip("|").split("|")]
    rows = []
    for ln in lines[1:]:
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        rows.append(cells)
    if columns is None:
        return rows
    if header[: len(columns)] != columns:
        raise PlanError(f"table header must be | {' | '.join(columns)} | (found | {' | '.join(header)} |)")
    return [dict(zip(columns, r + [""] * (len(columns) - len(r)))) for r in rows]


def _yes(value: str) -> bool:
    return _strip(value).lower().startswith("yes")


# --- workspace layout -------------------------------------------------------------

def is_legacy(ws: Path) -> bool:
    return (ws / "feature_list.json").is_file()


def is_sliced(ws: Path) -> bool:
    plan = ws / "implementation-plan.md"
    return plan.is_file() and section(plan.read_text(encoding="utf-8"), "Slices") is not None


def _read(ws: Path, name: str) -> str:
    path = ws / name
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def slices(ws: Path) -> list[dict[str, str]]:
    plan = _read(ws, "implementation-plan.md")
    body = section(plan, "Slices")
    if body is None:
        raise PlanError("implementation-plan.md has no '## Slices' table")
    rows = table(body, SLICE_COLUMNS)
    if not rows:
        raise PlanError("implementation-plan.md '## Slices' has no rows")
    seen = set()
    for row in rows:
        sid = _strip(row["Slice"])
        if not STORY.match(sid):
            raise PlanError(f"implementation-plan.md '## Slices': '{sid}' is not a US-n slice id")
        if sid in seen:
            raise PlanError(f"implementation-plan.md '## Slices' lists {sid} more than once")
        seen.add(sid)
        if not re.fullmatch(r"\d+", _strip(row["Priority"])):
            raise PlanError(f"implementation-plan.md '## Slices' {sid}: Priority must be a number")
        for col in ("Affects UI", "Visual verification", "Journey required"):
            if _strip(row[col]) not in ("Yes", "No"):
                raise PlanError(f"implementation-plan.md '## Slices' {sid}: {col} must be Yes or No")
        if not _strip(row["Journey reason"]) or not _strip(row["Independent test"]):
            raise PlanError(f"implementation-plan.md '## Slices' {sid}: Independent test and Journey reason are required")
    return rows


def slice_sections(ws: Path) -> dict[str, str]:
    """{US-n: body of '## Slice US-n' in summary.md}."""
    text = _read(ws, "summary.md")
    out = {}
    for m in re.finditer(r"^## Slice (US-\d+)\b.*$", text, re.M):
        rest = text[m.end():]
        end = re.search(r"^## ", rest, re.M)
        out[m.group(1)] = rest[: end.start()] if end else rest
    return out


def platform_subsections(body: str, heading: str) -> dict[str, str]:
    """{'' or platform: body} for '### <heading>' and '### <heading> — <platform>'."""
    out = {}
    for m in re.finditer(rf"^### {re.escape(heading)}(?: — (android|ios))?\s*$", body, re.M):
        rest = body[m.end():]
        end = re.search(r"^#{1,3} ", rest, re.M)
        out[m.group(1) or ""] = rest[: end.start()] if end else rest
    return out


def tasks(ws: Path) -> dict[str, list[dict]]:
    text = _read(ws, "tasks.md")
    out: dict[str, list[dict]] = {}
    current = None
    for line in text.splitlines():
        m = re.match(r"^## (US-\d+)\b", line)
        if m:
            current = m.group(1)
            out.setdefault(current, [])
            continue
        m = TASK_LINE.match(line)
        if m and current:
            out[current].append({"id": m.group(2), "title": m.group(3).strip(), "done": m.group(1) != " "})
    return out


def platform_validation(ws: Path) -> dict:
    plan = _read(ws, "implementation-plan.md")
    body = section(plan, "Platform Capability & Environment Contract")
    if body is None:
        raise PlanError("implementation-plan.md has no '## Platform Capability & Environment Contract' section")

    def field(name: str) -> str:
        m = re.search(rf"^- \*\*{re.escape(name)}\*\*:\s*(.+)$", body, re.M)
        return m.group(1).strip() if m else ""

    bound = field("Platform-bound")
    if not bound:
        raise PlanError("'## Platform Capability & Environment Contract' needs a '- **Platform-bound**: Yes / No — <reason>' line")
    if not bound.startswith("Yes"):
        reason = re.sub(r"^No\s*[—-]?\s*", "", bound)
        return {"required": False, "unsupported_environment_policy": "fail_loudly", "reason": reason}
    files: dict[str, list[str]] = {}
    test_ids = [_strip(t) for t in field("Real boundary tests").split(",") if _strip(t)]
    if test_tags.tagged_mode(ws):
        # The plan names the test IDs; the files are those of the tests tagged for their rows.
        for body_ in slice_sections(ws).values():
            for plat, rows in _tests(body_, ws).items():
                plat = plat or os.environ.get("HARNESS_PLATFORM", "")
                for row in rows:
                    path = _strip(row[3]).split("#")[0]
                    if plat and row[0] in test_ids and path and path not in files.setdefault(plat, []):
                        files[plat].append(path)
        files = {plat: paths for plat, paths in files.items() if paths}
    else:
        for part in field("Real boundary test files").split(";"):
            if ":" in part:
                plat, paths = part.split(":", 1)
                files[plat.strip()] = [_strip(p) for p in paths.split(",") if _strip(p)]
    return {
        "required": True,
        "unsupported_environment_policy": "fail_loudly",
        "capability_matrix": "implementation-plan.md#platform-capability-matrix",
        "real_boundary_test_required": True,
        "real_boundary_test_ids": test_ids,
        "platform_targets": files,
        "real_boundary_test_signal": _strip(field("Real boundary signal")),
    }


def capability_matrix(ws: Path) -> str:
    body = section(_read(ws, "implementation-plan.md"), "Platform Capability & Environment Contract") or ""
    matrix = section(body, "Platform Capability Matrix", level=3)
    if matrix is None:
        raise PlanError("a platform-bound plan needs '### Platform Capability Matrix' under "
                        "'## Platform Capability & Environment Contract'")
    return "## Platform Capability Matrix\n" + matrix.replace("\n#### ", "\n### ")


# --- status from receipts -----------------------------------------------------------

def status(ws: Path, sid: str) -> str:
    receipts = sp.read_receipts(ws)
    stages = {stage: recs for (scope, stage), recs in sp.latest_receipts(receipts).items() if scope == sid}
    if not stages:
        return "not_started"
    if any(r["status"] == "blocked" for recs in stages.values() for r in recs.values()):
        return "blocked"
    platforms = {r.get("platform") for r in receipts if r.get("platform")} or {""}
    done = {p for p, r in stages.get("Update State", {}).items() if r["status"] in ("complete", "na")}
    if "" in done or platforms <= done:
        return "passing"
    return "in_progress"


def finished_commit(ws: Path, plat: str, app_root) -> str | None:
    """The app commit a finished feature's evidence is about: its newest slice commit on the platform.

    Later features add and move tests, and those are not this feature's evidence. None, so the current
    source is checked, while work is open (a slice is not passing, or a slice stage or a fix pass was
    recorded after the last slice closed) and when the slice commits are not one line of the
    checkout's history.
    """
    if is_legacy(ws) or any(status(ws, _strip(r["Slice"])) != "passing" for r in slices(ws)):
        return None
    receipts = sp.read_receipts(ws)
    closed = max(i for i, r in enumerate(receipts) if r["stage"] == "Update State")
    if any(r.get("scope") == sp.FIX_SCOPE for r in receipts) or any(
            STORY.match(r.get("scope") or "") and r["stage"] not in ("Clean Exit", "Install App To Device")
            for r in receipts[closed + 1:]):
        return None

    def contains(newer: str, older: str) -> bool:
        return subprocess.run(["git", "-C", str(app_root), "merge-base", "--is-ancestor", older, newer],
                              capture_output=True).returncode == 0

    commits = []
    for row in slices(ws):
        record = manifest_path(ws, _strip(row["Slice"]))
        entry = json.loads(record.read_text(encoding="utf-8")).get(plat) if record.is_file() else None
        if entry and entry.get("commit"):
            commits.append(entry["commit"])
    return next((c for c in commits if contains("HEAD", c) and all(contains(c, other) for other in commits)), None)


# --- views ----------------------------------------------------------------------------

def _tag_scan(plat: str):
    """(adapter, tagged tests) of a platform's app; (None, []) when no platform is selected."""
    plat = plat or os.environ.get("HARNESS_PLATFORM", "")
    if plat not in harness_platform.PLATFORMS:
        return None, []
    if plat not in _SCANS:
        adapter = harness_platform.load(plat)
        root = os.environ.get("HARNESS_PROJECT_ROOT") or os.environ.get("HARNESS_APP_ROOT") or adapter.APP_ROOT
        _SCANS[plat] = adapter, test_tags.scan(adapter, root)
    return _SCANS[plat]


def _resolve_rows(rows: list[list[str]], plat: str, *, refactor: bool) -> list[list[str]]:
    """Resolve acceptance owners by criterion, layer and declared fixture."""
    adapter, tests = _tag_scan(plat)
    root = os.environ.get("HARNESS_PROJECT_ROOT") or os.environ.get("HARNESS_APP_ROOT")
    if adapter and not root:
        root = adapter.APP_ROOT
    out = []
    for row in rows:
        row = row + [""] * (6 - len(row))
        found = test_tags.for_row(adapter, tests, row[1], row[2], refactor=refactor)[0] if adapter else []
        scenarios = re.findall(r"sharedContracts/test-scenarios/([A-Za-z0-9_.-]+\.json)", row[3])
        if found and scenarios:
            scenario_tests = []
            for test in found:
                source = adapter.test_method_source(root, test.path, test.method)
                if all(name in source for name in scenarios):
                    scenario_tests.append(test)
            matching, error = test_tags.for_row(adapter, scenario_tests, row[1], row[2], refactor=refactor)
            if not error:
                found = matching
        for test in found or [None]:
            target = f"`{test.target}`" if test else ""
            command = f"`{adapter.TEST_TAGS.command(test)}`" if test else ""
            out.append([*row[:3], target, *row[3:6], command])
    return out


def _tests(body: str, ws: Path) -> dict[str, list[list[str]]]:
    tagged = test_tags.tagged_mode(ws)
    refactor = tagged and spec_change.is_rigorous_refactor(ws)
    header = TAGGED_ACCEPTANCE_HEADER if tagged else ACCEPTANCE_HEADER
    out = {}
    for plat, sub in platform_subsections(body, "Tests").items():
        if header not in sub:
            raise PlanError(f"'### Tests{' — ' + plat if plat else ''}' must use the acceptance table {header}")
        rows = [r for r in table(sub) if r and r[0].startswith("TC-")]
        out[plat] = _resolve_rows(rows, plat, refactor=refactor) if tagged else rows
    return out


def _journey_rows(sub: str, ws: Path, plat: str, tests: dict[str, list[list[str]]]) -> list[dict]:
    """Production Journey rows; a tagged one gets its test from the acceptance row it names."""
    if not test_tags.tagged_mode(ws):
        return table(sub, JOURNEY_COLUMNS)
    rows = table(sub, [c for c in JOURNEY_COLUMNS if c != "Test file and method"])
    for row in rows:
        wanted = _strip(row["Journey acceptance test ID"])
        targets = [_strip(r[3]) for r in tests.get(plat, tests.get("", [])) if r[0] == wanted]
        ui = [t for t in targets if t and _tag_scan(plat)[0].TEST_TAGS.is_ui_test(t)]
        row["Test file and method"] = ui[0] if ui else ""
    return rows


def features(ws: Path, tested_only: bool = False) -> dict:
    sections = slice_sections(ws)
    task_map = tasks(ws)
    out = []
    for row in slices(ws):
        sid = _strip(row["Slice"])
        body = sections.get(sid, "")
        tests = _tests(body, ws) if body else {}
        if tested_only and not tests:
            continue
        ids: list[str] = []
        for rows in tests.values():
            for r in rows:
                if r[0] not in ids:
                    ids.append(r[0])
        journey = {"required": _yes(row["Journey required"]), "reason": _strip(row["Journey reason"]),
                   "acceptance_test_id": None, "production_entry_point": None, "test_file": None,
                   "test_method": None, "user_actions": None, "return_boundary": None,
                   "post_return_assertion": None}
        jsubs = platform_subsections(body, "Production Journey")
        targets = {}
        for plat, sub in jsubs.items():
            jrows = _journey_rows(sub, ws, plat, tests)
            if not jrows:
                continue
            j = jrows[0]
            target = _strip(j["Test file and method"])
            tfile, _, tmethod = target.partition("#")
            journey.update({"acceptance_test_id": _strip(j["Journey acceptance test ID"]),
                            "user_actions": _strip(j["User actions"]),
                            "return_boundary": _strip(j["Return boundary"]),
                            "post_return_assertion": _strip(j["Post-return assertion"])})
            point = {"production_entry_point": _strip(j["Production entry point"]),
                     "test_file": tfile, "test_method": tmethod}
            if plat:
                targets[plat] = point
            else:
                journey.update(point)
        if targets:
            journey["platform_targets"] = targets
        evidence = []
        for plat, sub in platform_subsections(body, "Test Evidence").items():
            for e in table(sub, EVIDENCE_COLUMNS):
                code = _strip(e["Exit status"])
                evidence.append({"test_id": _strip(e["Test ID"]), "executed_command": _strip(e["Executed command"]),
                                 "exit_status": int(code) if re.fullmatch(r"-?\d+", code) else code,
                                 "result": _strip(e["Result"]), "platform": plat})
        out.append({
            "id": sid, "priority": int(_strip(row["Priority"])), "title": _strip(row["Title"]),
            "description": _strip(row["Independent test"]),
            "user_visible_behavior": _strip(row["Independent test"]),
            "depends_on": [d.strip() for d in _strip(row["Depends on"]).split(",") if STORY.match(d.strip())],
            "affects_ui": _yes(row["Affects UI"]), "requires_visual_verification": _yes(row["Visual verification"]),
            "production_journey": journey, "status": status(ws, sid), "tasks": task_map.get(sid, []),
            "acceptance_test_ids": ids, "verification": [], "evidence": evidence, "notes": "",
        })
    return {
        "_generated": "slice_plan.py view — edit implementation-plan.md ## Slices, tasks.md, or summary.md slice sections",
        "rules": {"passing_requires_evidence": True, "passing_requires_acceptance_test_evidence": True,
                  "do_not_skip_verification": True},
        "platform_validation": platform_validation(ws),
        "features": out,
        "lane": "sliced",
    }


def _plan_part(ws: Path, heading: str) -> str:
    body = section(_read(ws, "implementation-plan.md"), "Verification Strategy") or ""
    return section(body, heading, level=3) or ""


def _requirement_ids(cell: str) -> list[tuple[str, str]]:
    """`notes#FR-001, AC-002–004; intent#SC-001` -> [("notes", "FR-001"), ("notes", "AC-002"), ...]."""
    out = []
    capability = None
    for part in (p.strip() for p in re.split(r"[,;]", cell.replace("`", ""))):
        m = re.fullmatch(r"(?:([a-z0-9][a-z0-9-]*)#)?(FR|AC|SC)-(\d{3,})(?:[–-](?:\2-)?(\d{3,}))?", part)
        capability = (m and m.group(1)) or capability
        if not m or not capability:
            raise PlanError(f"cannot read '{part}'; write <capability>#AC-001, AC-003–005 or intent#SC-001")
        first, last = int(m.group(3)), int(m.group(4) or m.group(3))
        if last < first:
            raise PlanError(f"range '{part}' ends before it starts")
        out += [(capability, f"{m.group(2)}-{n:0{len(m.group(3))}d}") for n in range(first, last + 1)]
    return out


def coverage_rows(ws: Path) -> list[dict[str, str]]:
    """Acceptance Coverage as one COVERAGE_COLUMNS row per requirement, for both plan formats."""
    body = _plan_part(ws, "Acceptance Coverage")
    header = next((ln for ln in body.splitlines() if ln.startswith("|")), "")
    if [c.strip() for c in header.strip().strip("|").split("|")] != GROUPED_COVERAGE_COLUMNS:
        return table(body, COVERAGE_COLUMNS)
    out = []
    for row in table(body, GROUPED_COVERAGE_COLUMNS):
        layer = row["Test layer"]
        excluded = layer.startswith("Out of scope")
        for capability, rid in _requirement_ids(row["Requirements"]):
            out.append({"Source requirement": rid, "Capability file": f"{capability}.md",
                        "Requirement summary": f"see {capability}#{rid}", "User story": row["User story"],
                        "Test layer": "" if excluded else layer, "Handling": layer if excluded else "In scope"})
    return out


def rule_verification(ws: Path) -> dict[str, str]:
    """{rule: planned verification}: the Rule Applicability row, or an earlier plan's Rule Verification table."""
    plan = _read(ws, "implementation-plan.md")
    if section(section(plan, "Verification Strategy") or "", "Rule Verification", level=3) is not None:
        return {_strip(r[0]): _strip(r[1]) for r in table(_plan_part(ws, "Rule Verification")) if len(r) > 1}
    required = required_rules(ws)
    return {_strip(r[0]): _strip(r[-1]) for r in table(section(plan, "Rule Applicability"))
            if len(r) > 4 and _strip(r[0]) in required}


def test_plan(ws: Path, tested_only: bool = True) -> str:
    """test-plan.md-shaped view: rule mapping and coverage from the plan; tests from the slice sections."""
    plan = _read(ws, "implementation-plan.md")
    sections = slice_sections(ws)
    rows = slices(ws)
    coverage = coverage_rows(ws)
    refactor = spec_change.is_rigorous_refactor(ws)
    out = ["# Test Plan — generated view (slice_plan.py); edit implementation-plan.md or summary.md slice sections", ""]
    nav = re.search(r"^\|\s*NAV\s*\|.*$", plan, re.M)
    out += ["## Rule Applicability Test Mapping", "",
            "Rule decisions: implementation-plan.md#rule-applicability", "",
            "| Required Rule ID | Planned verification |", "|---|---|"]
    out += [f"| {rule} | {planned} |" for rule, planned in rule_verification(ws).items()]
    if nav:
        out += ["", "| Rule ID | Decision |", "|---|---|", nav.group(0)]
    out.append("")

    by_platform: dict[str, list[tuple[str, str, list[list[str]]]]] = {}
    journeys: dict[str, list[str]] = {}
    ui: dict[str, list[str]] = {}
    for row in rows:
        sid, title = _strip(row["Slice"]), _strip(row["Title"])
        body = sections.get(sid, "")
        tests = _tests(body, ws) if body else {}
        if tested_only and not tests:
            continue
        for plat, trows in (tests or {"": []}).items():
            if refactor and tests:
                covered = set().union(*(test_tags.criterion_tags(r[1]) for r in trows))
                for criterion in coverage:
                    rid = _strip(criterion["Source requirement"])
                    if (rid.startswith(("AC-", "SC-")) and _strip(criterion["User story"]) == sid
                            and _strip(criterion["Handling"]) == "In scope"):
                        tag = f"{Path(_strip(criterion['Capability file'])).stem}#{rid}"
                        if tag not in covered:
                            raise PlanError(f"summary.md {sid} Tests{' — ' + plat if plat else ''}: no test covers {tag}")
            by_platform.setdefault(plat, []).append((sid, title, trows))
        jsubs = platform_subsections(body, "Production Journey")
        plats = sorted(set(tests) | set(jsubs)) or [""]
        for plat in plats:
            jsub = jsubs.get(plat) or jsubs.get("")
            j = _journey_rows(jsub, ws, plat, tests) if jsub else []
            req = "Yes" if _yes(row["Journey required"]) else "No"
            cells = ([_strip(j[0][c]) for c in JOURNEY_COLUMNS] if j else ["N/A"] * 6)
            journeys.setdefault(plat, []).append(
                f"| {sid} | {req} | {_strip(row['Journey reason'])} | {cells[0]} | {cells[1]} | {cells[2]} | "
                f"{cells[3]} | {cells[4]} | {cells[5]} |")
        for plat, sub in platform_subsections(body, "UI State Verification").items():
            ui.setdefault(plat, []).extend(ln for ln in sub.splitlines()
                                           if ln.startswith("| UI-"))

    def heading(name: str, plat: str) -> str:
        return f"## {name} — {plat}" if plat else f"## {name}"

    for plat in sorted(by_platform):
        out += [heading("Acceptance Test Cases", plat), ""]
        for sid, title, trows in by_platform[plat]:
            out += [f"### {sid} — {title}", "", ACCEPTANCE_HEADER, "|---|---|---|---|---|---|---|---|"]
            out += ["| " + " | ".join(r + [""] * (8 - len(r))) + " |" for r in trows]
            out.append("")
    out += ["## Spec Coverage Matrix", "",
            "| Source requirement | Capability file | Requirement summary | User story | Primary acceptance test | Handling |",
            "|---|---|---|---|---|---|"]
    for c in coverage:
        primary = ""
        for plat_rows in by_platform.values():
            for sid, _, trows in plat_rows:
                if sid != _strip(c["User story"]):
                    continue
                hit = next((r[0] for r in trows if re.search(rf"\b{re.escape(_strip(c['Source requirement']))}\b",
                                                             r[1] if len(r) > 1 else "")), "")
                primary = primary or hit
        out.append(f"| {c['Source requirement']} | {c['Capability file']} | {c['Requirement summary']} | "
                   f"{c['User story']} | {primary or 'N/A'} | {c['Handling']} |")
    out.append("")
    for plat in sorted(journeys):
        out += [heading("Production Journey Planning Contract", plat), "",
                "| User story | Journey required | Journey reason | Journey acceptance test ID | Production entry point "
                "| Planned test file and method | User actions | Return boundary | Post-return assertion |",
                "|---|---|---|---|---|---|---|---|---|"] + journeys[plat] + [""]
    for plat in sorted(ui):
        out += [heading("UI State Verification", plat), "",
                "| Stage ID | Review capture (test#method) | Structural check (test#method) | Command |",
                "|---|---|---|---|"] + ui[plat] + [""]
    ime = [ln for body in sections.values() for sub in platform_subsections(body, "IME Production Boundary").values()
           for ln in sub.splitlines() if ln.startswith("|")]
    if ime:
        header = ime[0]
        out += ["## IME Production Boundary", "", header, "|" + "---|" * (header.count("|") - 1)]
        out += [ln for ln in ime if ln != header and not re.fullmatch(r"\|(\s*:?-{3,}:?\s*\|)+", ln)]
        out.append("")
    return "\n".join(out).rstrip() + "\n"


# --- checks -----------------------------------------------------------------------------

def required_rules(ws: Path) -> list[str]:
    """Rule IDs whose Rule Applicability decision is Required."""
    out = []
    for line in (section(_read(ws, "implementation-plan.md"), "Rule Applicability") or "").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) > 1 and re.fullmatch(r"[A-Z0-9]+", _strip(cells[0])) and "Required" in cells[1:3]:
            out.append(_strip(cells[0]))
    return out


def _plan_decision_problems(ws: Path, rows: list[dict[str, str]]) -> list[str]:
    """Approved verification decisions: rule verification, journey ownership, visual ownership."""
    problems = []
    mapped = rule_verification(ws)
    required = required_rules(ws)
    for rule in required:
        if not mapped.get(rule) or mapped[rule].startswith("<"):
            problems.append(f"implementation-plan.md has no planned verification for Required rule {rule}")
    if "NAV" in required and not any(_yes(r["Journey required"]) for r in rows):
        problems.append("NAV is Required, but no slice in '## Slices' has Journey required = Yes")
    ui = [_strip(r["Slice"]) for r in rows if _yes(r["Affects UI"])]
    visual = [_strip(r["Slice"]) for r in rows if _yes(r["Visual verification"])]
    if ui and visual != ui[-1:]:
        problems.append(f"'## Slices': exactly one slice owns visual verification, the last UI slice ({ui[-1]}); "
                        f"found {', '.join(visual) or 'none'}")
    if not ui and visual:
        problems.append(f"'## Slices': {', '.join(visual)} owns visual verification, but no slice affects UI")
    return problems


def check(ws: Path, planning: bool = False) -> list[str]:
    """Problems in the owning files; planning checks only what is approved at planning."""
    problems: list[str] = []
    try:
        rows = slices(ws)
        platform_validation(ws)
    except PlanError as exc:
        return [str(exc)]
    ids = [_strip(r["Slice"]) for r in rows]
    for r in rows:
        for dep in _strip(r["Depends on"]).split(","):
            dep = dep.strip()
            if STORY.match(dep) and dep not in ids:
                problems.append(f"implementation-plan.md '## Slices' {_strip(r['Slice'])} depends on unknown slice {dep}")
    task_map = tasks(ws)
    if not (ws / "tasks.md").is_file():
        problems.append("missing tasks.md")
    for sid in ids:
        if not task_map.get(sid):
            problems.append(f"tasks.md has no '## {sid} — <title>' section with tasks")
    for sid in sorted(set(task_map) - set(ids)):
        problems.append(f"tasks.md section {sid} is not a slice in implementation-plan.md '## Slices'")
    try:
        coverage = coverage_rows(ws)
    except PlanError as exc:
        return problems + [f"implementation-plan.md '### Acceptance Coverage': {exc}"]
    for c in coverage:
        story = _strip(c["User story"])
        if _strip(c["Handling"]) == "In scope":
            if story not in ids:
                problems.append(f"Acceptance Coverage {c['Source requirement']}: '{story}' is not a slice")
            if not _strip(c["Test layer"]):
                problems.append(f"Acceptance Coverage {c['Source requirement']}: no test layer")
    problems += _plan_decision_problems(ws, rows)
    if planning:
        return problems
    sections = slice_sections(ws)
    for sid in ids:
        body = sections.get(sid)
        if body is None:
            continue
        try:
            tests = _tests(body, ws)
        except PlanError as exc:
            problems.append(f"summary.md ## Slice {sid}: {exc}")
            continue
        for plat, trows in tests.items():
            covered = " ".join(r[1] for r in trows if len(r) > 1)
            for c in coverage:
                ac = _strip(c["Source requirement"])
                if (_strip(c["User story"]) == sid and _strip(c["Handling"]) == "In scope"
                        and ac.startswith("AC-") and not re.search(rf"\b{ac}\b", covered)):
                    problems.append(f"summary.md ## Slice {sid} Tests{' — ' + plat if plat else ''}: "
                                    f"no test covers {ac} (planned for {sid} in Acceptance Coverage)")
            for r in trows:
                if not r[0].startswith(f"TC-{sid}-"):
                    problems.append(f"summary.md ## Slice {sid}: {r[0]} must be named TC-{sid}-NN")
    return problems


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("view", choices=("features", "test-plan", "status", "check", "matrix", "recorded-tests"))
    ap.add_argument("workspace")
    ap.add_argument("--tested-only", action="store_true")
    ap.add_argument("--planning", action="store_true")
    ap.add_argument("--output", help="recorded-tests: directory to write the test sources to")
    args = ap.parse_args(argv)
    ws = Path(args.workspace).resolve()
    try:
        if args.view == "features":
            print(json.dumps(features(ws, args.tested_only), indent=2))
        elif args.view == "test-plan":
            sys.stdout.write(test_plan(ws, tested_only=True))
        elif args.view == "matrix":
            sys.stdout.write(capability_matrix(ws))
        elif args.view == "recorded-tests":
            plat = os.environ.get("HARNESS_PLATFORM", "")
            if not args.output or plat not in harness_platform.PLATFORMS:
                ap.error("recorded-tests needs --output and a platform (HARNESS_PLATFORM)")
            adapter = harness_platform.load(plat)
            root = os.environ.get("HARNESS_PROJECT_ROOT") or adapter.APP_ROOT
            commit = finished_commit(ws, plat, root)
            if commit and test_tags.extract_tests(adapter, root, commit, args.output):
                print(commit)
        elif args.view == "status":
            for row in slices(ws):
                sid = _strip(row["Slice"])
                print(f"{sid}\t{status(ws, sid)}\t{_strip(row['Priority'])}\t{_strip(row['Title'])}")
        else:
            problems = check(ws, args.planning)
            for p in problems:
                print(f"FAIL: {p}", file=sys.stderr)
            if problems:
                return 1
            print(f"OK: slice contract of {ws.name} is consistent")
    except (PlanError, sp.ProgressError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
