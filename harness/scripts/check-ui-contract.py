#!/usr/bin/env python3
"""Validate the per-state UI contract and its plan, test-plan, and conformance-review mappings.

Visual appearance is approved by a conformance review: each state is rendered at its contract
viewport (the Pen frame's size and density), shown beside the approved design, and approved by
the user, plus a structural check on the semantics / accessibility tree. No screenshot golden is
compared. Every state names the registered design-system components it reuses.

In a workspace dated test_tags.TAGGED_FROM or later, plans name no tests: each state and keyboard
check is found by the tag in its test's comment, must have passed in
<workspace>/evidence/test-results/<platform>/, and each approval records the capture's SHA-256.
Older workspaces name their tests in the verification tables.

Test targets, commands, result formats, the component registry table, and the screen-frame capture
rules come from the app's platform adapter (<app>/harness/platform_adapter.py, UI_CONTRACT);
select it with --platform <android|ios> (or HARNESS_PLATFORM from a parent gate).
"""

import os
import argparse
import hashlib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent / "lib"))
import harness_platform  # noqa: E402  (harness/scripts/lib/harness_platform.py)
import design_variants  # noqa: E402  (harness/scripts/lib/design_variants.py)
import ui_report  # noqa: E402  (harness/scripts/lib/ui_report.py)
import test_tags  # noqa: E402  (harness/scripts/lib/test_tags.py)
import stage_gates  # noqa: E402  (harness/scripts/lib/stage_gates.py)
import stage_progress  # noqa: E402  (harness/scripts/lib/stage_progress.py)
sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent / "design_adapters"))
import claude_design_source as claude_design  # noqa: E402  (harness/scripts/design_adapters/claude_design_source.py)

# Set from --platform in main(); the app's platform adapter and its UI_CONTRACT rules.
ADAPTER = None
UI = None
PLATFORM = None


STATE_COLUMNS = [
    "Screen", "State ID", "Design source", "Design node ID", "Design node role",
    "Design image", "Viewport", "Required regions", "State controls", "Reused components",
    "Runtime fixture", "Plan stage",
]
DESIGN_COLUMNS = ["Design source", "Design node ID", "Design node role", "Design image"]
SPEC_COLUMNS = ["Screen", "State ID", "Requirement", "Acceptance Criteria"]
PLAN_COLUMNS = ["Stage ID", "Reused registered components", "Implementation"]
VERIFY_COLUMNS = ["Stage ID", "Review capture (test#method)", "Structural check (test#method)", "Command"]
INSTRUMENTED_ONLY = "instrumented-only"
IME_COLUMNS = [
    "Screen", "Input tag", "Window viewport", "Keyboard closed state", "Keyboard open state",
    "Dismissed state", "Layout policy", "Keyboard behavior", "Required visible tags",
]
IME_BOUNDARY_COLUMNS = [
    "Screen", "Input tag", "Production activity", "Open test", "Dismiss test", "Command", "Result XML",
]
EDITABLE_INPUT = re.compile(
    r"\b(?:search(?![ -]*(?:results|history|button|icon)\b)|(?:basic)?textfield|"
    r"text[ -]*(?:box|field|input)|input[ -]*field|editable)\b", re.I,
)
NONE_WITH_REASON = re.compile(r"^None — \S.{4,}$")


def fail(message):
    raise ValueError(message)


def check(message):
    if message:
        fail(message)


def clean(value):
    return value.strip().strip("`").strip()


def heading_index(lines, heading):
    """Index of the level-2/3 heading line titled `heading` (a trailing note is allowed)."""
    pattern = re.compile(rf"^(#{{2,3}}) {re.escape(heading)}(\s|$)")
    for index, line in enumerate(lines):
        if pattern.match(line):
            return index
    return None


def table(path, heading, columns, allow_empty=False, platform_column=False, all_platforms=False):
    if not path.is_file():
        fail(f"missing {path}")
    lines = path.read_text(encoding="utf-8").splitlines()
    start = heading_index(lines, heading)
    if start is None:
        fail(f"{path} is missing ## {heading}")
    level = len(lines[start].split(" ", 1)[0])
    rows = []
    for line in lines[start + 1:]:
        if re.match(rf"^#{{1,{level}}} ", line):
            break
        if not line.startswith("|") or not line.endswith("|"):
            continue
        cells = [clean(cell) for cell in line[1:-1].split("|")]
        if all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            continue
        rows.append(cells)
    if rows and platform_column and rows[0] == ["Platform", *columns]:
        columns = ["Platform", *columns]
    if not rows or rows[0] != columns:
        fail(f"{path} ## {heading} needs columns: {', '.join(columns)}")
    if len(rows) < 2 and not allow_empty:
        fail(f"{path} ## {heading} has no state rows")
    for row in rows[1:]:
        if len(row) != len(columns) or any(not cell or "<" in cell or ">" in cell for cell in row):
            fail(f"{path} ## {heading} has an incomplete or placeholder row")
    result = [dict(zip(columns, row)) for row in rows[1:]]
    if platform_column and columns[0] == "Platform":
        for row in result:
            if row["Platform"] not in {"android", "ios", "both"}:
                fail(f"{path} ## {heading} Platform must be android, ios, or both")
        if not all_platforms:
            result = [row for row in result if row["Platform"] in {PLATFORM, "both"}]
    return result


def component_names(value):
    """Registered component names in a cell, or an empty set for `None — <reason>`."""
    value = value.strip()
    if NONE_WITH_REASON.match(value):
        return set()
    names = {clean(part) for part in re.split(r"[,;]", value) if clean(part)}
    if not names:
        fail(f"reused components cell is empty: '{value}'")
    return names


def registry(design_system):
    # A new product may register no components yet; any reused component then fails as unregistered.
    rows = table(design_system, UI.REGISTRY_HEADING, UI.REGISTRY_COLUMNS, allow_empty=True)
    names = set()
    for row in rows:
        names.add(row["Component"])
        names.add(row[UI.REGISTRY_VIEW_COLUMN].split("/")[-1].split("#")[-1].removesuffix(UI.VIEW_SUFFIX))
    return names


# Native design-tool sources (UX/design-tool.json): pen.dev `.pen`, OpenPencil `.fig`, stored Claude Design screens.
LAYOUT_TOOLS = {".pen": "pen.dev", ".fig": "openpencil", claude_design.SCREEN_SUFFIX: "claude-design"}
DESIGN_SOURCE_SUFFIXES = tuple(LAYOUT_TOOLS)


def existing_path(contract, value):
    parts = Path(value).parts
    sibling_source = (len(parts) == 3 and parts[0] == ".." and parts[1] == "UI_design"
                      and parts[2].endswith(DESIGN_SOURCE_SUFFIXES))
    if Path(value).is_absolute() or (".." in parts and not sibling_source):
        fail(f"unsafe design path: {value}")
    candidates = [contract.parent / value, Path.cwd() / value]
    return next((path for path in candidates if path.is_file() and path.stat().st_size > 0), None)


def raw_color_exceptions(contract):
    """{(file, color)} from lines `- Raw color allowed in <file>: <color> — approved by <user>, <YYYY-MM-DD>: <reason>`."""
    pattern = re.compile(r"^- Raw color allowed in `?([\w./-]+)`?: `?([^`]+?)`? — approved by [^<>,]+, \d{4}-\d{2}-\d{2}: \S.{9,}$", re.M)
    return {(file, color.lower()) for file, color in pattern.findall(contract.read_text(encoding="utf-8"))}


def validate_claude_design(contract, state, layout_ref, layout, source_path):
    """A stored Claude Design screen still matches its canvas copy and layout, and uses design-system colors."""
    folder = source_path.parent
    try:
        stored = claude_design.Stored(folder)
        scans = claude_design.used_files(source_path.name, stored.read)
        dependencies = {item["path"]: item["sha256"] for item in layout.get("dependencies") or []}
        if claude_design.RUNTIME not in dependencies:
            fail(f"{layout_ref} does not list the files the screen uses; re-extract it with claude_design_layout.py")
        for path, digest in dependencies.items():
            if claude_design.sha256(stored.read(path)) != digest:
                fail(f"{layout_ref} was extracted with an older {path}; re-run claude_design_layout.py "
                     "and review what changed")
        allowed = raw_color_exceptions(contract)
        problems = [f"{file}: {color}: {problem}" for file, color, problem in claude_design.color_problems(
            scans, claude_design.palette(folder.parent / "design-system/visual-rules.md"))
            if (file, color.lower()) not in allowed]
    except (KeyError, TypeError) as error:
        fail(f"{layout_ref} has an invalid dependencies list: {error}")
    except claude_design.DesignError as error:
        fail(f"state {state}: {error}")
    if problems:
        fail(f"state {state} uses colors outside the design system: {'; '.join(problems)}. Fix them on the canvas and copy "
             "the screen again, or record the user's approval as '- Raw color allowed in <file>: <color> — approved by "
             "<user>, <YYYY-MM-DD>: <reason>'")


def validate_layout(contract, state, source, source_path, node, image, viewport_size):
    """The state's layout file is extracted from the design source by the tool's adapter script.

    The check is tool-neutral: it never runs a design tool. A changed source file (hash) or a node id
    or frame size that differs from the contract means the layout, and anything built from it, is stale.
    """
    layout_ref = image.removesuffix(".png") + ".layout.json"
    layout_path = existing_path(contract, layout_ref)
    if not layout_path:
        fail(f"state {state} needs {layout_ref}, extracted from {source} by the design tool adapter "
             f"(harness/scripts/design_adapters/); the PNG is a review aid, not the design reference")
    try:
        layout = json.loads(layout_path.read_text(encoding="utf-8"))
        tool, frame = layout["tool"], layout["frame"]
        nodes, recorded_hash = layout["nodes"], layout["source_sha256"]
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        fail(f"{layout_ref} is not a valid design layout (see harness/templates/design-layout-template.json): {error}")
    expected_tool = next(name for suffix, name in LAYOUT_TOOLS.items() if source.endswith(suffix))
    if layout.get("version") != 1 or tool != expected_tool:
        fail(f"{layout_ref} must be version 1 for tool {expected_tool} (source {source})")
    if not isinstance(nodes, list) or not nodes or not all(
            isinstance(item, dict) and {"id", "path", "name", "type", "x", "y", "width", "height"} <= item.keys()
            for item in nodes):
        fail(f"{layout_ref} needs a nonempty nodes list with id, path, name, type, x, y, width, height")
    if frame.get("id") != node or nodes[0].get("id") != node:
        fail(f"{layout_ref} frame {frame.get('id')} differs from design node ID {node} in the contract; "
             f"fix the contract node ID or re-extract")
    if (frame.get("width"), frame.get("height")) != viewport_size:
        fail(f"{layout_ref} frame is {frame.get('width')}x{frame.get('height')}, but the viewport is "
             f"{viewport_size[0]}x{viewport_size[1]}")
    if recorded_hash != hashlib.sha256(source_path.read_bytes()).hexdigest():
        fail(f"{layout_ref} was extracted from an older {source}; re-run the design tool adapter script "
             f"(harness/scripts/design_adapters/) and review what changed")
    if tool == "claude-design":
        validate_claude_design(contract, state, layout_ref, layout, source_path)


def png_dimensions(path):
    with path.open("rb") as image:
        header = image.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        fail(f"design image is not a valid PNG: {path}")
    return struct.unpack(">II", header[16:24])


def viewport(value, state_id):
    match = re.fullmatch(r"([1-9][0-9]{1,4})\s*[x×]\s*([1-9][0-9]{1,4})", value)
    if not match:
        fail(f"state {state_id} needs a viewport in WIDTHxHEIGHT form")
    width, height = (int(part) for part in match.groups())
    if min(width, height) < 240 or width * height < 76800:
        fail(f"state {state_id} viewport is too small for a complete screen: {value}")
    return width, height


def complete_regions(value, state_id):
    regions = {region.strip().lower() for region in value.split(";") if region.strip()}
    required = {"primary-content", "state-controls", "persistent-controls"}
    missing = sorted(required - regions)
    if missing:
        fail(f"state {state_id} is missing required visible regions: {', '.join(missing)}")


KEYBOARD_BEHAVIORS = {"screen-no-toolbar", "screen-toolbar-dismissed", "screen-toolbar-stays-visible", "sheet-stays-open"}


def toolbar_reason(contract, input_tag):
    """A documented reason for keeping a screen bottom toolbar above the keyboard."""
    lines = contract.read_text(encoding="utf-8").splitlines()
    start = heading_index(lines, "IME State Coverage")
    if start is None:
        return False
    level = len(lines[start].split(" ", 1)[0])
    pattern = re.compile(rf"^- Toolbar stays visible \(`?{re.escape(input_tag)}`?\): \S.{{9,}}$")
    for line in lines[start + 1:]:
        if re.match(rf"^#{{1,{level}}} ", line):
            break
        if pattern.match(line.strip()):
            return True
    return False


def ime_states(contract, rows):
    input_screens = {
        row["Screen"] for row in rows
        if EDITABLE_INPUT.search(row["State controls"])
        and not re.search(r"\bread[ -]*only\b|\bno text input\b", row["State controls"], re.I)
    }
    has_inventory = heading_index(contract.read_text(encoding="utf-8").splitlines(), "IME State Coverage") is not None
    if not has_inventory:
        if input_screens:
            fail("editable text input requires ## IME State Coverage with closed, open, and dismissed designs")
        return []
    inventory = table(contract, "IME State Coverage", IME_COLUMNS, platform_column=True)
    by_state = {(row["Screen"], row["State ID"]): row for row in rows}
    seen = set()
    for item in inventory:
        key = (item["Screen"], item["Input tag"])
        if key in seen:
            fail(f"duplicate IME input: {key}")
        seen.add(key)
        dimensions = viewport(item["Window viewport"], item["Input tag"])
        for label, column in (("keyboard-closed", "Keyboard closed state"),
                              ("keyboard-open", "Keyboard open state"), ("dismissed", "Dismissed state")):
            if item[column] == INSTRUMENTED_ONLY:
                # Every editable input needs a designed keyboard-open state; the real IME is checked by the
                # IME Production Boundary test in addition to, never instead of, the design.
                fail(f"{label} state needs a design; instrumented-only is not allowed for an editable input "
                     "(a dismissed state may reuse the closed design)")
            state = by_state.get((item["Screen"], item[column]))
            if state is None:
                fail(f"unknown {label} state: {item[column]}")
            if viewport(state["Viewport"], state["State ID"]) != dimensions:
                fail(f"IME {label} design must use the full window viewport {item['Window viewport']}")
            has_ime = "system-ime" in {region.strip() for region in state["Required regions"].split(";")}
            if label == "keyboard-open" and not has_ime:
                fail(f"keyboard-open design {item[column]} must include system-ime")
            if label != "keyboard-open" and has_ime:
                fail(f"IME {label} design must not include system-ime")
        if item["Keyboard open state"] in (item["Keyboard closed state"], item["Dismissed state"]):
            fail("keyboard-open design must be distinct from the closed and dismissed states")
        if item["Layout policy"] not in {"resize", "pan", "overlay"}:
            fail("IME Layout policy must be resize, pan, or overlay")
        behavior = item["Keyboard behavior"]
        if behavior not in KEYBOARD_BEHAVIORS:
            fail("IME Keyboard behavior must be screen-no-toolbar, screen-toolbar-dismissed, "
                 "screen-toolbar-stays-visible, or sheet-stays-open")
        input_states = {item[column] for column in ("Keyboard closed state", "Keyboard open state", "Dismissed state")}
        controls = " ".join(row["State controls"] for row in rows
                            if row["Screen"] == item["Screen"] and row["State ID"] in input_states)
        if re.search(r"bottom[ -]*sheet", controls, re.I) and behavior != "sheet-stays-open":
            fail("bottom-sheet input must declare sheet-stays-open")
        has_toolbar = (not re.search(r"bottom[ -]*sheet", controls, re.I)
                       and re.search(r"bottom[ -]*(?:tool)?bar", controls, re.I))
        if has_toolbar and behavior not in {"screen-toolbar-dismissed", "screen-toolbar-stays-visible"}:
            fail("screen input with a bottom toolbar must declare screen-toolbar-dismissed or screen-toolbar-stays-visible")
        if behavior == "screen-toolbar-stays-visible":
            if not has_toolbar:
                fail("screen-toolbar-stays-visible requires a screen bottom toolbar in the input states' controls")
            if not toolbar_reason(contract, item["Input tag"]):
                fail(f"screen-toolbar-stays-visible for {item['Input tag']} needs a documented reason line "
                     f"'- Toolbar stays visible ({item['Input tag']}): <reason>' under ## IME State Coverage")
        visible = {tag.strip() for tag in item["Required visible tags"].split(";")}
        if item["Input tag"] not in visible:
            fail("IME Required visible tags must include the focused Input tag")
    missing = input_screens - {item["Screen"] for item in inventory}
    if missing:
        fail(f"editable screens missing IME coverage: {sorted(missing)}")
    return inventory


def ime_boundary_check(project_root, file, method, entry, transition):
    boundary_check = subprocess.run([
        sys.executable, str(ADAPTER.APP_SCRIPTS / ADAPTER.SOURCE_CHECKER), "ime-boundary",
        "--project-root", str(project_root), "--test-file", file, "--test-method", method,
        "--production-entry", entry, "--transition", transition,
    ], capture_output=True, text=True)
    if boundary_check.returncode:
        fail(boundary_check.stdout + boundary_check.stderr)


def tagged_ime_runtime(inventory, workspace, project_root):
    """Each declared input has tests tagged keyboard-open:/keyboard-dismiss: that drive the real keyboard and passed."""
    tests = test_tags.scan(ADAPTER, project_root)
    screens = {}
    for item in inventory:
        screens.setdefault(item["Input tag"], set()).add(item["Screen"])
    ran = []
    for item in inventory:
        name = item["Input tag"]
        if len(screens[name]) > 1:
            name = f"{item['Screen'].replace(' ', '-')}/{name}"
        for transition in ("open", "dismiss"):
            tag = f"keyboard-{transition}:{name}"
            found = test_tags.find(tests, tag)
            if not found:
                fail(f"no test is tagged {tag} (add the tag in a comment above the keyboard test)")
            for test in found:
                if not ADAPTER.TEST_TAGS.is_ui_test(test.path):
                    fail(f"{tag} must be on an instrumented/UI test, not {test.target}")
                ime_boundary_check(project_root, test.path, test.method, ADAPTER.TEST_TAGS.PRODUCTION_ENTRY, transition)
            ran.extend(found)
    check(test_tags.result_error(ADAPTER, workspace, PLATFORM, ran))


def ime_runtime(inventory, test_plan, runtime, project_root, workspace=None):
    if workspace and test_tags.tagged_mode(workspace):
        if runtime and inventory:
            tagged_ime_runtime(inventory, workspace, project_root)
        return
    if not inventory or test_plan is None:
        if runtime and inventory:
            fail("IME runtime validation requires --test-plan")
        return
    # A change on both apps keeps one table per platform under "IME Production Boundary — <platform>".
    platform_heading = f"IME Production Boundary — {PLATFORM}"
    has_platform_heading = heading_index(test_plan.read_text(encoding="utf-8").splitlines(), platform_heading) is not None
    boundary = table(test_plan, platform_heading if has_platform_heading else "IME Production Boundary",
                     IME_BOUNDARY_COLUMNS)
    expected = {(item["Screen"], item["Input tag"]) for item in inventory}
    actual = {(item["Screen"], item["Input tag"]) for item in boundary}
    if len(actual) != len(boundary) or expected != actual:
        fail("IME Production Boundary must cover every declared input exactly once")
    for item in boundary:
        for column in ("Open test", "Dismiss test"):
            target = item[column]
            if not UI.INSTRUMENTED_TARGET.fullmatch(target) or ".." in Path(target.split("#")[0]).parts:
                fail(UI.IME_TARGET_MESSAGE.format(column=column))
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", item["Production activity"]):
            fail(UI.IME_ENTRY_MESSAGE)
        check(UI.ime_command_error(item, project_root))
        result_ref = Path(item["Result XML"])
        if result_ref.is_absolute() or ".." in result_ref.parts:
            fail("IME Result XML must stay under the project or artifact directory")
        if not runtime:
            continue
        for transition, column in (("open", "Open test"), ("dismiss", "Dismiss test")):
            file, method = item[column].split("#")
            ime_boundary_check(project_root, file, method, item["Production activity"], transition)
        result_path = next((path for path in (test_plan.parent / result_ref, project_root / result_ref)
                            if UI.ime_result_present(path)), None)
        if result_path is None:
            fail(UI.IME_MISSING_RESULT.format(ref=result_ref))
        check(UI.ime_result_error(project_root, item, result_path))


def validate(contract, spec, plan, report, test_plan=None, runtime=False, project_root=None,
             inventory_only=False, design_system=None, evidence_root="evidence/ui"):
    if UI is None:
        use_platform()
    if inventory_only and (plan or report or runtime):
        fail("--inventory cannot validate planning or runtime evidence")
    project_root = (project_root or Path.cwd()).resolve()
    all_rows = table(contract, "Screen States", STATE_COLUMNS, platform_column=True, all_platforms=True)
    rows = table(contract, "Screen States", STATE_COLUMNS, platform_column=True)
    if not rows:
        fail(f"UI contract has no states for {PLATFORM}")
    all_stages = [row["Plan stage"] for row in all_rows]
    if len(set(all_stages)) != len(all_stages):
        fail("invalid or duplicate plan stage across platforms")
    known_components = registry(design_system) if design_system else None
    states, nodes, images, fixtures, stages = set(), set(), set(), set(), set()
    reused_by_stage = {}
    for row in rows:
        key = (row["Screen"], row["State ID"])
        if key in states:
            fail(f"duplicate screen/state: {key[0]} / {key[1]}")
        states.add(key)
        deferrable = DESIGN_COLUMNS + ["Screen", "State ID"] + (["Reused components"] if inventory_only else [])
        unresolved = [column for column in STATE_COLUMNS
                      if column not in deferrable and row[column].lower() in {"pending", "tbd", "todo"}]
        if unresolved:
            fail(f"state {key[1]} has unresolved state inventory: {', '.join(unresolved)}")
        viewport_width, viewport_height = viewport(row["Viewport"], key[1])
        pending = [row[column] == "Pending" for column in DESIGN_COLUMNS]
        if any(pending) and not all(pending):
            fail(f"state {key[1]} must complete all design reference fields or mark all four Pending")
        if all(pending) and not inventory_only:
            fail(f"state {key[1]} has pending design references; complete the design before UX approval or planning")
        source, node, role = row["Design source"], row["Design node ID"], row["Design node role"]
        if not all(pending) and not existing_path(contract, source):
            fail(f"missing or empty design source: {source}")
        if not all(pending) and source.endswith(DESIGN_SOURCE_SUFFIXES):
            if node.lower() == "external" or role != "screen-frame":
                fail(f"design-tool state {key[1]} needs a top-level screen-frame node")
        elif not all(pending) and (node.lower() != "external" or role != "external-screen"):
            fail(f"external design state {key[1]} must use node ID external and role external-screen")
        if not all(pending):
            if (source, node) in nodes:
                fail(f"design node reused across states: {source} / {node}")
            nodes.add((source, node))
            image = row["Design image"]
            image_path = existing_path(contract, image)
            if not image.startswith("design/") or not image.endswith(".png") or not image_path:
                fail(f"missing or empty design PNG: {image}")
            image_width, image_height = png_dimensions(image_path)
            expected_ratio = viewport_width / viewport_height
            if abs(image_width / image_height - expected_ratio) / expected_ratio > 0.015:
                fail(f"state {key[1]} design PNG aspect ratio {image_width}x{image_height} "
                     f"does not match viewport {viewport_width}x{viewport_height}")
            if image in images:
                fail(f"design image reused across states: {image}")
            images.add(image)
            if source.endswith(DESIGN_SOURCE_SUFFIXES):
                validate_layout(contract, key[1], source, existing_path(contract, source), node, image,
                                (viewport_width, viewport_height))
        complete_regions(row["Required regions"], key[1])
        controls = row["State controls"].strip().lower()
        if controls in ("none", "n/a") or len(controls) < 8:
            fail(f"state {key[1]} needs named state-specific controls")
        if row["Reused components"] != "Pending":
            reused = component_names(row["Reused components"])
            if known_components is not None:
                unknown = sorted(reused - known_components)
                if unknown:
                    fail(f"state {key[1]} reuses unregistered components {unknown}; add them to the "
                         f"design-system Component Registry with approval, or record `None — <reason>`")
            reused_by_stage[row["Plan stage"]] = reused
        fixture = row["Runtime fixture"]
        if fixture in fixtures:
            fail(f"runtime fixture reused across states: {fixture}")
        fixtures.add(fixture)
        stage = row["Plan stage"]
        if not re.fullmatch(r"UI-[0-9]+", stage) or stage in stages:
            fail(f"invalid or duplicate plan stage: {stage}")
        stages.add(stage)

    validate_variants(contract, all_rows)
    validate_shared_shell_reuse(contract, all_rows)
    inventory = ime_states(contract, rows)
    ime_runtime(inventory, test_plan, runtime, project_root, contract.parent)
    # A legacy spec (design.md) listed Screen States; UI_contract.md is now the only inventory.
    if spec and heading_index(spec.read_text(encoding="utf-8").splitlines(), "Screen States") is not None:
        spec_rows = table(spec, "Screen States", SPEC_COLUMNS)
        spec_states = {(row["Screen"], row["State ID"]) for row in spec_rows}
        if len(spec_states) != len(spec_rows) or states != spec_states:
            fail(f"UI contract states differ from spec: missing {sorted(spec_states - states)}, extra {sorted(states - spec_states)}")
    # UI_contract.md owns the states; only earlier plans repeat them, and then the copies must agree.
    if plan and heading_index(plan.read_text(encoding="utf-8").splitlines(), "UI State Stages") is not None:
        plan_rows = table(plan, "UI State Stages", PLAN_COLUMNS)
        plan_stages = {row["Stage ID"] for row in plan_rows}
        all_stage_set = set(all_stages)
        if len(plan_stages) != len(plan_rows) or all_stage_set != plan_stages:
            fail(f"UI plan stages differ from contract: missing {sorted(all_stage_set - plan_stages)}, extra {sorted(plan_stages - all_stage_set)}")
        for plan_row in plan_rows:
            stage = plan_row["Stage ID"]
            if stage not in stages:
                continue
            if component_names(plan_row["Reused registered components"]) != reused_by_stage.get(stage, set()):
                fail(f"UI plan stage {stage} reused components differ from UI_contract.md")
    verification = {}
    tagged = test_tags.tagged_mode(contract.parent)
    if plan and test_plan and not tagged:
        verification = verification_targets(test_plan, stages, project_root)
    if plan and runtime:
        if heading_index(plan.read_text(encoding="utf-8").splitlines(), "Project Structure") is not None:
            validate_component_usage(plan, reused_by_stage, project_root)
        else:
            validate_changed_component_usage(contract.parent, reused_by_stage, project_root)
    if report and tagged:
        verification = tagged_targets(rows, project_root) if runtime else None
        validate_report(report, rows, verification, runtime, project_root, evidence_root, contract.parent)
    elif report:
        if not test_plan:
            fail("conformance review validation requires --test-plan")
        verification = verification or verification_targets(test_plan, stages, project_root)
        validate_report(report, rows, verification, runtime, project_root, evidence_root)
    if inventory_only:
        print(f"PASS: {len(states)} UI state(s) defined before Pen design; only design references may be Pending.")
    else:
        print(f"PASS: {len(states)} complete UI state(s) have unique screen-frame, viewport, regions, "
              f"registered components, fixture, and plan mappings.")


def validate_variants(contract, rows):
    """`## Variant States` (optional): each variant is a Screen States row generated from a designed base."""
    try:
        variant_rows = design_variants.read_table(contract)
        if variant_rows is None:
            return
        by_id = {}
        for row in rows:
            if row["State ID"] in by_id:
                ids = {v["State ID"] for v in variant_rows} | {v["Base state"] for v in variant_rows}
                if row["State ID"] in ids:
                    fail(f"state ID {row['State ID']} is used by two screens; a variant or base needs a unique ID")
            by_id[row["State ID"]] = row
        design_variants.validate(variant_rows, by_id)
    except design_variants.VariantError as exc:
        fail(str(exc))


def validate_shared_shell_reuse(contract, rows):
    """A content-only fixture change can reuse an approved shell, not waive its runtime checks."""
    lines = contract.read_text(encoding="utf-8").splitlines()
    reuse_heading = heading_index(lines, "Shared Shell Reuse")
    plan_heading = heading_index(lines, "Frame Plan")
    if plan_heading is None:
        if reuse_heading is not None:
            fail("Shared Shell Reuse requires a Frame Plan")
        return
    prefix = "Reused from shared shell"
    if reuse_heading is None and not any(prefix in line for line in lines[plan_heading + 1:]):
        return
    plans = table(contract, "Frame Plan", ["State ID", "Design", "Also covers"])
    marked = [r for r in plans if r["Design"].startswith(prefix)]
    if not marked and reuse_heading is None:
        return
    if reuse_heading is None:
        fail("Reused from shared shell requires a Shared Shell Reuse declaration")
    declarations = table(contract, "Shared Shell Reuse", [
        "State ID", "Shared implementation", "Prior approval", "Unchanged shell",
        "Runtime fixture", "Content assertions",
    ])
    expected = {r["State ID"] for r in marked}
    declared = {r["State ID"] for r in declarations}
    if len(marked) != len(expected) or len(declarations) != len(declared) or expected != declared:
        fail("Shared Shell Reuse must map exactly once to each marked Frame Plan state")
    by_id = {r["State ID"]: r for r in rows}
    for item in declarations:
        state = item["State ID"]
        if state not in by_id or sum(r["State ID"] == state for r in rows) != 1:
            fail(f"shared shell {state} needs a unique Screen States row")
        row = by_id[state]
        if any(row[column] == "Pending" for column in DESIGN_COLUMNS):
            fail(f"shared shell {state} needs its approved full-screen reference, not Pending")
        if item["Runtime fixture"] != row["Runtime fixture"]:
            fail(f"shared shell {state} runtime fixture differs from Screen States")
        if not re.search(r"\b\d{4}-\d{2}-\d{2}\b", item["Prior approval"]):
            fail(f"shared shell {state} needs dated prior approval evidence")
        for field in ("Shared implementation", "Prior approval", "Unchanged shell", "Content assertions"):
            value = item[field].strip()
            if len(value) < 8 or value.lower() in {"pending", "not applicable", "same as before"}:
                fail(f"shared shell {state} needs a concrete {field}")
        if not next(r for r in marked if r["State ID"] == state)["Design"].startswith(prefix + " "):
            fail(f"shared shell {state} needs an approved design reference in Frame Plan")


def validate_changed_component_usage(workspace, reused_by_stage, project_root):
    """Each reused registered component is called from an app source file changed since the workspace's first receipt."""
    try:
        changed = stage_gates.changed_files(workspace.resolve(), stage_progress.FEATURE_SCOPE, PLATFORM)
    except stage_progress.ProgressError as exc:
        fail(str(exc))
    suffixes = {"android": (".kt", ".java"), "ios": (".swift",)}[PLATFORM]
    sources = "\n".join((project_root / name).read_text(encoding="utf-8") for name in sorted(set(changed))
                        if name.startswith(ADAPTER.MAIN_SOURCE_DIR + "/") and name.endswith(suffixes)
                        and (project_root / name).is_file())
    main_sources = [path.read_text(encoding="utf-8") for path in sorted((project_root / ADAPTER.MAIN_SOURCE_DIR).rglob("*"))
                    if path.suffix in suffixes and path.is_file()]
    for stage, components in sorted(reused_by_stage.items()):
        for component in sorted(components):
            # A registry display name ("Sheet cancel button") names the symbol SheetCancelButton.
            names = {component, "".join(word[:1].upper() + word[1:] for word in component.split())}
            if not any(calls(name, sources) for name in names | wrappers_of(names, main_sources)):
                fail(f"UI state {stage} lists {component}, but no changed {PLATFORM} source file calls it")


def calls(name, sources):
    """A call of `name`; its own declaration (`fun Name(`) is not a use."""
    return re.search(rf"(?<!fun )(?<!func )\b{re.escape(name)}\s*\(", sources) is not None


# A function or view declaration, used to find whose body a call sits in.
DECLARATION = re.compile(r"^[ \t]*(?:[@\w()]+[ \t]+)*?(?:fun|func|struct)[ \t]+(?:<[^>\n]*>[ \t]+)?(?:\w+\.)?(\w+)", re.M)


def wrappers_of(names, sources):
    """Functions and views whose body calls one of `names`, e.g. a shared button row around a button."""
    found = set()
    for text in sources:
        declarations = list(DECLARATION.finditer(text))
        for index, declaration in enumerate(declarations):
            end = declarations[index + 1].start() if index + 1 < len(declarations) else len(text)
            if any(calls(name, text[declaration.end():end]) for name in names):
                found.add(declaration.group(1))
    return found - names


def validate_component_usage(plan, reused_by_stage, project_root):
    """Each reused registered component is called from a UI-layer file the plan changes."""
    lines = plan.read_text(encoding="utf-8").splitlines()
    start = heading_index(lines, "Project Structure")
    ui_files = []
    if start is not None:
        for line in lines[start + 1:]:
            if re.match(r"^#{1,3} ", line):
                break
            cells = [clean(cell) for cell in line.strip().strip("|").split("|")] if line.startswith("|") else []
            if len(cells) >= 2 and cells[0] == "UI":
                # Shared plans list each platform's files in one cell (comma or semicolon separated); keep this platform's.
                # A bare file name inherits the platform root of the path before it in the same cell.
                current_root = None
                for part in re.split(r"[,;]", cells[1]):
                    name = clean(part).strip("`").strip()
                    if not name:
                        continue
                    head = name.split("/", 1)[0]
                    if head in ("android", "ios") and "/" in name:
                        current_root = head
                        name = name[len(head) + 1:]
                    if current_root not in (None, PLATFORM):
                        continue
                    ui_files.append(name)
    sources = ""
    for name in ui_files:
        candidates = [project_root / name] + list((project_root / ADAPTER.MAIN_SOURCE_DIR).rglob(Path(name).name))
        path = next((c for c in candidates if c.is_file() or c.is_dir()), None)
        if path is None:
            fail(f"UI file named in the plan's Project Structure does not exist: {name}")
        if path.is_file():
            source_files = [path]
        else:
            suffixes = {"android": {".kt", ".java"}, "ios": {".swift"}}.get(PLATFORM, set())
            source_files = sorted(
                source for source in path.rglob("*")
                if source.is_file() and source.suffix in suffixes
            )
            if not source_files:
                fail(f"UI directory named in the plan's Project Structure contains no {PLATFORM} source files: {name}")
        sources += "\n".join(source.read_text(encoding="utf-8") for source in source_files)
    for stage, components in sorted(reused_by_stage.items()):
        for component in sorted(components):
            if not re.search(rf"\b{re.escape(component)}\s*\(", sources):
                fail(f"UI state {stage} lists {component}, but no UI file in the plan's Project Structure calls it")


def verification_targets(test_plan, stages, project_root):
    lines = test_plan.read_text(encoding="utf-8").splitlines()
    heading = f"UI State Verification — {PLATFORM}"
    # The table sits wherever the mode keeps it: intent.md `### UI State Verification` (fast and
    # standard), summary.md (bug fix, rigorous slice), or a legacy test-plan.md.
    has_platform_sections = any(re.fullmatch(r"#{2,3} UI State Verification — (android|ios)", line.strip())
                                for line in lines)
    if has_platform_sections and not any(re.fullmatch(rf"#{{2,3}} {re.escape(heading)}", line.strip()) for line in lines):
        fail(f"{test_plan} is missing ## {heading}")
    if not has_platform_sections:
        heading = "UI State Verification"
    rows = table(test_plan, heading, VERIFY_COLUMNS)
    found = {row["Stage ID"] for row in rows}
    if len(found) != len(rows) or found != stages:
        fail(f"{test_plan.name} UI State Verification differs from contract: missing {sorted(stages - found)}, extra {sorted(found - stages)}")
    seen, targets = set(), {}
    for row in rows:
        stage = row["Stage ID"]
        review, structural, command = (row["Review capture (test#method)"], row["Structural check (test#method)"],
                                       row["Command"])
        check(UI.review_target_error(stage, review, command))
        check(UI.structural_target_error(stage, structural))
        for target in (review, structural):
            if target in seen:
                fail(f"verification target reused across UI states: {target}")
            seen.add(target)
            check(UI.target_command_error(stage, target, command, project_root))
        check(UI.structural_runner_error(stage, structural, command))
        targets[stage] = {"review": review, "structural": structural}
    return targets


def tagged_targets(rows, project_root):
    """Per state: the review capture and the layout tests, found by `state:<State ID>`."""
    tests = test_tags.scan(ADAPTER, project_root)
    targets = {}
    for row in rows:
        state, stage = row["State ID"], row["Plan stage"]
        tagged = test_tags.find(tests, f"state:{state}")
        captures = [test for test in tagged if ADAPTER.TEST_TAGS.is_review_capture(test.path)]
        structural = [test for test in tagged if test not in captures]
        previews = ADAPTER.TEST_TAGS.preview_target(project_root, state)
        reviews = previews or [test.target for test in captures]
        if len(reviews) != 1:
            kind = "review captures" if reviews else "review capture"
            fail(f"UI state {state} needs exactly one {kind} (a review capture test tagged state:{state}, "
                 f"or on iOS a #Preview named \"{state}\"); found {reviews or 'none'}")
        if not structural:
            fail(f"UI state {state} has no layout test tagged state:{state}")
        for test in tagged:
            if len([tag for tag in test.tags if tag.startswith("state:")]) > 1:
                fail(f"verification target reused across UI states: {test.target}")
        targets[stage] = {"review": reviews[0], "tests": structural + ([] if previews else captures)}
    return targets


def use_platform(platform=None):
    """Select the platform adapter (default: $HARNESS_PLATFORM); main() calls it from --platform."""
    global ADAPTER, UI, PLATFORM
    if platform is None:
        platform, _ = harness_platform.pop_platform([])
    PLATFORM = platform
    ADAPTER = harness_platform.load(platform)
    UI = ADAPTER.UI_CONTRACT


def validate_screen_frame_capture(project_root, review_target, state_id, state_controls, images=None):
    """A screen-frame design is a whole screen; the platform adapter owns what its capture must show."""
    if UI is None:
        use_platform()
    extra = {"images": images} if images and getattr(UI, "READS_CAPTURE_IMAGE", False) else {}
    check(UI.screen_frame_capture_error(project_root, review_target, state_id, state_controls, **extra))


def validate_report(report, rows, targets, runtime, project_root, evidence_root="evidence/ui", workspace=None):
    """`workspace` is given only for a tagged workspace."""
    if not report.is_file():
        fail(f"missing {report}")
    try:
        data = ui_report.load(report, PLATFORM)
    except ui_report.ReportError as error:
        fail(str(error))
    results = data.get("state_results", [])
    if not isinstance(results, list) or any(not isinstance(item, dict) for item in results):
        fail("state_results must be an array of objects")
    by_key = {(row["Screen"], row["State ID"]): row for row in rows}
    result_keys = {(item.get("screen"), item.get("state_id")) for item in results}
    if len(result_keys) != len(results) or result_keys != set(by_key):
        fail(f"UI verification states differ from contract: missing {set(by_key) - result_keys}, extra {result_keys - set(by_key)}")
    findings = report.parent / evidence_root / "compare/findings.md"
    if not findings.is_file():
        fail(f"missing {findings} (record the pre-review findings for every state before user approval)")
    findings_text = findings.read_text(encoding="utf-8")
    captures = set()
    for item in results:
        key = (item["screen"], item["state_id"])
        row, stage = by_key[key], by_key[key]["Plan stage"]
        if not re.search(rf"^### {re.escape(key[1])}\s*$", findings_text, re.M):
            fail(f"UI state {key[1]} has no '### {key[1]}' entry in {findings}")
        if item.get("design_image") != row["Design image"]:
            fail(f"UI verification design image differs for {key[1]}")
        capture_ref = item.get("review_capture", "")
        if not isinstance(capture_ref, str) or not capture_ref.startswith(evidence_root + "/") or ".." in Path(capture_ref).parts:
            fail(f"UI state {key[1]} review_capture must stay under {evidence_root}/")
        capture = report.parent / capture_ref
        if not capture.is_file():
            fail(f"missing review capture for {key[1]}: {capture}")
        if capture_ref in captures:
            fail(f"review capture reused across states: {capture_ref}")
        captures.add(capture_ref)
        width, height = png_dimensions(capture)
        vw, vh = viewport(row["Viewport"], key[1])
        if abs(width / height - vw / vh) / (vw / vh) > 0.015:
            fail(f"UI state {key[1]} review capture {width}x{height} was not rendered at the contract viewport {row['Viewport']}")
        if workspace:
            if item.get("capture_sha256") != hashlib.sha256(capture.read_bytes()).hexdigest():
                fail(f"UI state {key[1]} capture_sha256 does not match {capture_ref}: the image is not the "
                     f"approved one; ask the user to approve it again")
        elif item.get("review_capture_test") != targets[stage]["review"]:
            fail(f"UI state {key[1]} review_capture_test must be {targets[stage]['review']}")
        if not workspace and (item.get("structural_check") != targets[stage]["structural"]
                              or item.get("structural_result") != "PASS"):
            fail(f"UI state {key[1]} needs a passing structural_check {targets[stage]['structural']}")
        comparison_ref = item.get("comparison_image", "")
        if comparison_ref != f"{evidence_root}/compare/{key[1]}.png":
            fail(f"UI state {key[1]} comparison_image must be {evidence_root}/compare/{key[1]}.png")
        comparison = report.parent / comparison_ref
        if not comparison.is_file():
            fail(f"missing side-by-side comparison for {key[1]}: {comparison} (run {ADAPTER.UI_COMPARISON_SCRIPT})")
        inputs = (report.parent / row["Design image"], capture)
        if any(comparison.stat().st_mtime < source.stat().st_mtime for source in inputs if source.is_file()):
            fail(f"UI state {key[1]} comparison is older than its design or capture; rerun {ADAPTER.UI_COMPARISON_SCRIPT}")
        if item.get("review_decision") != "approved" or not item.get("approved_by") or \
                not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(item.get("approved_on", ""))):
            fail(f"UI state {key[1]} needs review_decision 'approved' with approved_by and approved_on (YYYY-MM-DD)")
        if item.get("result") != "PASS":
            fail(f"UI state {key[1]} result must be PASS")
        if runtime and workspace:
            check(test_tags.result_error(ADAPTER, workspace, PLATFORM, targets[stage]["tests"]))
            if row["Design node role"] == "screen-frame":
                validate_screen_frame_capture(project_root, targets[stage]["review"], key[1], row["State controls"],
                                              (capture, report.parent / row["Design image"]))
        elif runtime:
            for target in (targets[stage]["review"], targets[stage]["structural"]):
                if not (project_root / target.split("#")[0]).is_file():
                    fail(f"UI state {key[1]} test source does not exist: {target}")
            if row["Design node role"] == "screen-frame":
                validate_screen_frame_capture(project_root, targets[stage]["review"], key[1], row["State controls"])


if __name__ == "__main__":
    platform, argv = harness_platform.pop_platform(sys.argv[1:])
    use_platform(platform)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("contract", type=Path)
    parser.add_argument("--spec", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--test-plan", type=Path)
    parser.add_argument("--design-system", type=Path, help="Validate reused components against its Component Registry")
    parser.add_argument("--runtime", action="store_true")
    parser.add_argument("--project-root", type=Path)
    parser.add_argument("--inventory", action="store_true", help="Validate complete state behavior before Pen assets exist")
    parser.add_argument("--evidence-root", default="evidence/ui", help="Workspace-relative evidence folder (per platform: evidence/<platform>/ui)")
    args = parser.parse_args(argv)
    try:
        validate(args.contract, args.spec, args.plan, args.report, args.test_plan, args.runtime,
                 args.project_root, args.inventory, args.design_system, args.evidence_root)
    except (ValueError, json.JSONDecodeError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
