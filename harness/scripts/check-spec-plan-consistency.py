#!/usr/bin/env python3
"""Analyze gate (Spec Kit /analyze): cross-artifact consistency for one dated feature workspace.

Every feature is sliced (one or more user stories). The single lane remains only for bug-fix Fix
Plans (summary `**Type**: bugfix` or a `-fix-` workspace); a feature plan declaring it fails.

Single lane (no user stories): implementation-plan.md holds Root Cause & Reproduction (with its
### Reproduction Test) and ## Verification, and Rule Applicability is complete with planned work for
every Required row. Tests are written in summary.md during Testing and are not approved here. A
workspace written before 2026-12-09 keeps test-plan.md, whose acceptance tests cover every
ADDED/MODIFIED AC-### of its approved change artifacts.

Every Required rule has planned work and a planned verification. In the sliced lane each Required
rule other than the standing ARCH/IMPL/TEST also tags at least one task in tasks.md.

Sliced lane (one or more user stories), planned on or after 2026-12-08: implementation-plan.md owns
the `## Slices` table and the `## Verification Strategy` (Rule Verification; Acceptance Coverage:
every ADDED/MODIFIED FR/AC and every SC in exactly one row, In scope rows owned by a slice with a
test layer). The slices match the user stories; tasks.md has one `## US-n — <title>` section per
slice; NAV Required needs a slice with a journey; the last UI slice alone owns visual verification.
Tests are written per slice in summary.md during the Test stage and are not approved here.

A sliced workspace dated INVARIANTS_FROM or later lists its invariants (logic and UI) in intent.md:
each has a story and an In scope criterion, and a UI invariant is cited by a UI_contract.md state.

Legacy sliced workspace (feature_list.json present): test-plan.md, tasks.md and feature_list.json
agree with the stories, the Spec Coverage Matrix, the per-story acceptance tests, and the journey
contract; every task belongs to exactly one slice, and each slice's tasks match in both files.

--pre-approval runs every check except the approval fields (intent.md **Status** Approved and the
recorded artifact SHA-256 values), so the package can be analyzed before it is presented for approval.

Usage:
  python3 harness/scripts/check-spec-plan-consistency.py <feature-dir> [--project-root <dir>] [--pre-approval]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent))
import spec_change as sc  # noqa: E402

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent / "lib"))
import stage_progress as sp  # noqa: E402
import slice_plan as slp  # noqa: E402

RULE_IDS = ["ARCH", "IMPL", "TEST", "SUI", "L10N", "NAV", "API", "OBS", "ANL", "SEC"]
# Always-loaded rules that apply to every line of code: verified by Final checks and review, so a
# Required row needs planned work and a test mapping but no dedicated tagged task.
STANDING_RULES = {"ARCH", "IMPL", "TEST"}
RULE_TAG = re.compile(r"\[(" + "|".join(RULE_IDS) + r")\]")
FR_DEF = re.compile(r"^#{3,6}\s+(?:Requirement:\s*)?(FR-\d{3})\b", re.M)
AC_DEF = re.compile(r"\*\*(AC-\d{3})\*\*|^#### Scenario:\s*(AC-\d{3})\b", re.M)
SC_DEF = re.compile(r"\*\*(SC-\d{3})\*\*")
US_DEF = re.compile(r"^#{3,6}\s+(US-\d+)\b", re.M)
TC_ID = re.compile(r"^TC-[A-Z0-9-]+$")
SHA = re.compile(r"^[0-9a-f]{64}$")
INVARIANTS_FROM = "2026-12-28"  # older workspaces were approved without an Invariants section
INVARIANT_COLUMNS = ["ID", "Must always hold", "Scope", "Proven by", "Stories"]
INVARIANT_SCOPES = ("Logic", "UI", "Logic + UI")
INV_ID = re.compile(r"\bINV-\d+\b")
CRITERION_REF = re.compile(r"\b([a-z0-9][a-z0-9-]*)(?:\.md)?#((?:AC|SC)-\d{3})\b")


class Report:
    def __init__(self) -> None:
        self.failures: list[str] = []

    def fail(self, message: str) -> None:
        self.failures.append(message)


def section(text: str, heading: str) -> str:
    """Body of the level-2 section whose title starts with `heading`, up to the next level-2 heading."""
    match = re.search(rf"^## {re.escape(heading)}\b.*$", text, re.M)
    if not match:
        return ""
    rest = text[match.end():]
    nxt = re.search(r"^## ", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


def subsections(body: str) -> dict[str, str]:
    """Level-3 subsections keyed by their leading US-n ID."""
    parts = re.split(r"^### (US-\d+)\b.*$", body, flags=re.M)
    return {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}


def sliced_sections(r: Report, text: str, heading: str) -> list[tuple[str, str]]:
    platforms = re.findall(rf"^## {re.escape(heading)} — (android|ios)[ \t]*$", text, re.M)
    if not platforms:
        return [(heading, section(text, heading))]
    for platform in ("android", "ios"):
        if platforms.count(platform) != 1:
            r.fail(f"test-plan.md needs exactly one '## {heading} — {platform}' section")
    return [(title, section(text, title))
            for title in (f"{heading} — android", f"{heading} — ios")]


def table_rows(body: str) -> list[list[str]]:
    rows = []
    for line in body.splitlines():
        line = line.strip()
        if not line.startswith("|") or re.match(r"^\|[\s:|-]+\|$", line):
            continue
        rows.append([c.strip() for c in line.strip("|").split("|")])
    return rows


def unquote(cell: str) -> str:
    return cell.strip().strip("`").strip()


def duplicates(values: list[str]) -> list[str]:
    seen, dup = set(), set()
    for v in values:
        (dup if v in seen else seen).add(v)
    return sorted(dup)


def ac_ids(text: str) -> list[str]:
    return [a or b for a, b in AC_DEF.findall(text)]


class Spec:
    """Requirement IDs and stories collected from the change workspace."""

    def __init__(self) -> None:
        self.required: dict[str, dict[str, set[str]]] = {}  # capability file name -> kind -> IDs to verify
        self.known_acs: set[str] = set()                     # every AC in the listed capabilities and deltas
        self.refactor = False
        self.preserved: dict[str, dict[str, set[str]]] = {}
        self.stories: dict[str, set[str]] = {}               # US-n -> {'<capability>.md#FR-###'}
        self.files: list[str] = []
        self.lane = ""


APPROVED_ARTIFACTS = ("intent.md",)
LEGACY_ARTIFACTS = ("design.md",)  # approved only in workspaces written before 2026-12-08


def approved_artifacts(workspace: Path) -> tuple[str, ...]:
    return APPROVED_ARTIFACTS + tuple(n for n in LEGACY_ARTIFACTS if (workspace / n).is_file())


def check_hash(r: Report, path: Path, recorded: str, label: str, pre_approval: bool) -> None:
    actual = sc.artifact_hash(path)
    if pre_approval:
        return
    if not SHA.match(recorded):
        r.fail(f"{label}: approved SHA-256 is not recorded in implementation-plan.md (current: {actual})")
    elif recorded != actual:
        r.fail(f"{label} changed after approval (recorded {recorded}, current {actual}); re-approve the change")


def read_requirements(r: Report, plan: str, feature_id: str, root: Path, workspace: Path,
                      pre_approval: bool = False) -> Spec:
    spec = Spec()
    rows = [row for row in table_rows(section(plan, "Product Requirements")) if row]
    rows = [row for row in rows if row[0] and not row[0].startswith("Artifact")]
    by_artifact = {unquote(row[0]): row for row in rows}
    deltas = sc.delta_files(workspace)
    spec.refactor = sc.is_rigorous_refactor(workspace)

    # Bug fix restoring delivered behavior: no change artifacts, one 'none' row per capability.
    restore_rows = [row for row in rows if any(unquote(c).lower().startswith("none") for c in row[:2])]
    if restore_rows and not deltas and not spec.refactor:
        for row in restore_rows:
            cap = next((unquote(c) for c in row[:2] if "docs/product/requirements/" in c), "")
            if not re.search(r"FR-\d{3}", " ".join(row)):
                r.fail(f"{cap or 'Product Requirements'}: a row without a delta must cite the restored FR-###")
            if cap:
                spec.files.append(cap)
                if (root / cap).is_file():
                    spec.known_acs |= set(ac_ids((root / cap).read_text(encoding="utf-8")))
        return spec

    if spec.refactor and deltas:
        r.fail("a rigorous refactor must not have specs/ deltas")
    if not deltas and not spec.refactor:
        r.fail(f"{workspace.name}/specs/ has no requirement delta; Specify writes specs/<capability>.md")
    for name in approved_artifacts(workspace):
        path = workspace / name
        if not path.is_file():
            r.fail(f"missing {name} in {workspace.name}")
            continue
        row = by_artifact.get(name)
        if not row:
            r.fail(f"implementation-plan.md '## Product Requirements' needs a `{name}` row")
        elif not spec.refactor:
            recorded = unquote(row[3]) if len(row) >= 4 else ""
            check_hash(r, path, recorded, name, pre_approval)
        if "[NEEDS CLARIFICATION" in path.read_text(encoding="utf-8"):
            r.fail(f"{name} still contains [NEEDS CLARIFICATION] markers")
    status = sc.intent_status(workspace)
    if not pre_approval and not re.search(r"\b(Approved|Archived)\b", status):
        r.fail("intent.md **Status** is not Approved")
    intent_path = workspace / "intent.md"
    intent = intent_path.read_text(encoding="utf-8") if intent_path.is_file() else ""
    spec.required["intent.md"] = {"FR": set(), "AC": set(), "SC": set(SC_DEF.findall(intent))}
    if spec.refactor:
        if not spec.required["intent.md"]["SC"]:
            r.fail("a rigorous refactor needs at least one SC-### success criterion in intent.md")
        for cap in sorted(set(re.findall(r"docs/product/requirements/([a-z0-9-]+)\.md\b",
                                         section(plan, "Product Requirements")))):
            path = sc.capability_path(root, cap)
            if not path.is_file():
                r.fail(f"Product Requirements references missing capability {cap}.md")
                continue
            living = path.read_text(encoding="utf-8")
            spec.preserved[path.name] = {"FR": {m[0] for m in sc.REQ_HEADING.findall(living)},
                                         "AC": set(ac_ids(living))}
            spec.known_acs |= spec.preserved[path.name]["AC"]
    for dup in duplicates(SC_DEF.findall(intent)):
        r.fail(f"intent.md: {dup} is defined more than once")

    # After archive-change.py the deltas are merged, so living-file ID comparisons no longer apply.
    archived = "Archived" in status
    listed = {f"specs/{p.name}" for p in deltas}
    for artifact in sorted(set(by_artifact) - listed - set(approved_artifacts(workspace))):
        if artifact.startswith("specs/"):
            r.fail(f"implementation-plan.md lists {artifact}, which does not exist in {workspace.name}")
    for path in deltas:
        rel = f"specs/{path.name}"
        delta = sc.parse_delta(path)
        for error in delta.errors:
            r.fail(error)
        if "[NEEDS CLARIFICATION" in path.read_text(encoding="utf-8"):
            r.fail(f"{rel} still contains [NEEDS CLARIFICATION] markers")
        row = by_artifact.get(rel)
        if not row or len(row) < 4:
            r.fail(f"implementation-plan.md '## Product Requirements' needs a `{rel}` row with its approved SHA-256")
        else:
            check_hash(r, path, unquote(row[3]), rel, pre_approval)
            if f"docs/product/requirements/{path.name}" not in row[1]:
                r.fail(f"implementation-plan.md row {rel} must name docs/product/requirements/{path.name}")
        cap_path = sc.capability_path(root, delta.capability)
        cap_rel = cap_path.relative_to(root).as_posix()
        spec.files.append(cap_rel)
        living_frs: set[str] = set()
        if archived:
            if cap_path.is_file():
                spec.known_acs |= set(ac_ids(cap_path.read_text(encoding="utf-8")))
        elif cap_path.is_file():
            text = cap_path.read_text(encoding="utf-8")
            living_frs = set(FR_DEF.findall(text))
            living_acs = set(ac_ids(text))
            spec.known_acs |= living_acs
            for ids in (FR_DEF.findall(text), ac_ids(text)):
                for dup in duplicates(ids):
                    r.fail(f"{cap_rel}: {dup} is defined more than once; IDs are never reused")
            for ac in sorted(delta.scenarios("ADDED") & living_acs):
                r.fail(f"{rel}: ADDED scenario {ac} already exists in {cap_rel}; IDs are never reused")
        elif delta.ids("MODIFIED", "REMOVED"):
            r.fail(f"{rel}: MODIFIED/REMOVED requires an existing {cap_rel}")
        elif not delta.title or not delta.user_goal:
            r.fail(f"{rel}: a new capability delta needs a '# <Title>' line and a '**User goal**:' line")
        for fr in sorted(set() if archived else delta.ids("ADDED") & living_frs):
            r.fail(f"{rel}: ADDED {fr} already exists in {cap_rel}; continue the file's FR sequence")
        for fr in sorted(set() if archived else delta.ids("MODIFIED", "REMOVED") - living_frs):
            r.fail(f"{rel}: {fr} is not a '### Requirement:' in {cap_rel}; convert the capability file "
                   f"to capability-spec-template.md format or fix the ID")
        spec.known_acs |= delta.scenarios()
        spec.required[path.name] = {"FR": delta.ids("ADDED", "MODIFIED"),
                                    "AC": delta.scenarios("ADDED", "MODIFIED"), "SC": set()}

    default_cap = deltas[0].stem if len(deltas) == 1 else None
    stories, errors = sc.spec_stories(workspace, default_cap)
    source = sc.story_source(workspace).name
    for error in errors:
        r.fail(error)
    for story, refs in stories.items():
        qualified = set()
        for ref in sorted(refs):
            cap, fr = ref.split("#")
            kinds = (spec.preserved if spec.refactor else spec.required).get(f"{cap}.md")
            if kinds is None or fr not in kinds["FR"]:
                owner = "listed existing capability" if spec.refactor else "ADDED/MODIFIED delta"
                r.fail(f"{source}: {story} lists {cap}.md#{fr}, which no {owner} defines")
            qualified.add(f"{cap}.md#{fr}")
        spec.stories[story] = qualified
    spec.lane = sc.spec_lane(workspace)
    return spec


def check_rules(r: Report, plan: str) -> dict[str, str]:
    """Validate the ten Rule Applicability rows; return {rule: decision}."""
    rows = table_rows(section(plan, "Rule Applicability"))
    header = rows[0] if rows else []
    column = next((i for i, cell in enumerate(header) if cell.startswith("Decision")), 2)
    work_column = next((i for i, cell in enumerate(header) if cell.startswith("Planned work")), len(header) - 1)
    rules = {unquote(row[0]): row for row in rows[1:] if row}
    decisions: dict[str, str] = {}
    for rule in RULE_IDS:
        row = rules.get(rule)
        if not row or len(row) <= column:
            r.fail(f"implementation-plan.md Rule Applicability is missing the {rule} row")
            continue
        decision = row[column]
        if not (decision == "Required" or re.match(r"^Not applicable — \S", decision)
                or re.match(r"^Exception — approved by \S", decision)):
            r.fail(f"implementation-plan.md Rule Applicability {rule} has an unsupported decision: '{decision}'")
            continue
        decisions[rule] = "Required" if decision == "Required" else decision.split(" —")[0]
        if decision == "Required":
            work = row[work_column] if len(row) > work_column else ""
            if not work or work.startswith("<"):
                r.fail(f"implementation-plan.md Rule Applicability {rule} is Required but has no planned work and evidence")
    return decisions


def check_rule_test_mapping(r: Report, test_plan: str, decisions: dict[str, str]) -> None:
    """Every Required rule maps to a planned verification in test-plan.md."""
    rows = table_rows(section(test_plan, "Rule Applicability Test Mapping"))
    mapped = {unquote(row[0]): row[1] for row in rows if len(row) > 1 and unquote(row[0]) in RULE_IDS}
    for rule in RULE_IDS:
        if decisions.get(rule) != "Required":
            continue
        verification = mapped.get(rule, "")
        if not verification or verification.startswith("<"):
            r.fail(f"test-plan.md Rule Applicability Test Mapping has no planned verification for Required rule {rule}")


def test_cases(r: Report, rows: list[list[str]], where: str, into: dict[str, set[str]]) -> list[str]:
    ids = []
    for row in rows:
        if row and TC_ID.match(unquote(row[0])):
            tc = unquote(row[0])
            if tc in into:
                r.fail(f"test-plan.md defines acceptance test {tc} more than once")
            covers = set(re.findall(r"AC-\d{3}", row[1] if len(row) > 1 else ""))
            if not covers:
                r.fail(f"test-plan.md {where} {tc} does not name the AC-### it covers")
            into[tc] = covers
            ids.append(tc)
    return ids


def out_of_scope_acs(test_plan: str) -> set[str]:
    """`<cap>#AC-###` rows the approved Spec Coverage Matrix marks 'Out of scope — <reason>'."""
    rows = [row for row in table_rows(section(test_plan, "Spec Coverage Matrix"))[1:] if len(row) >= 6]
    return {f"{Path(unquote(row[1])).name}#{unquote(row[0])}" for row in rows
            if unquote(row[0]).startswith("AC-") and re.match(r"^Out of scope — \S", row[5])}


def check_coverage(r: Report, spec: Spec, covers: dict[str, set[str]], exempt: set[str] = frozenset()) -> None:
    covered = set().union(*covers.values()) if covers else set()
    for cap, kinds in spec.required.items():
        for ac in sorted(kinds["AC"] - covered):
            if f"{cap}#{ac}" not in exempt:
                r.fail(f"test-plan.md has no acceptance test covering {cap}#{ac}")
    for tc, acs in sorted(covers.items()):
        for ac in sorted(acs - spec.known_acs):
            r.fail(f"test-plan.md {tc} cites {ac}, which no listed capability file or delta defines")


def check_single_basics(r: Report, spec: Spec, workspace: Path) -> None:
    if sp.workspace_type(workspace) != "bugfix":
        r.fail("the single lane is retired for features; plan the change as one slice in the sliced lane "
               "(one user story, '**Lane**: sliced'). Only bug-fix plans use it")
    if spec.stories:
        r.fail(f"single lane must not define user stories (found {', '.join(sorted(spec.stories))}); "
               "use the sliced lane or remove the User Scenarios section")
    for name in ("tasks.md", "feature_list.json"):
        if (workspace / name).exists():
            r.fail(f"single lane does not use {name}; remove it or switch the plan to the sliced lane")


def check_single_plan(r: Report, spec: Spec, plan: str, workspace: Path) -> None:
    """Bug fix planned on or after 2026-12-09: implementation-plan.md and summary.md only."""
    check_single_basics(r, spec, workspace)
    root_cause = section(plan, "Root Cause & Reproduction")
    if not root_cause:
        r.fail("implementation-plan.md is missing '## Root Cause & Reproduction'")
    elif not re.search(r"^### Reproduction Test\b", root_cause, re.M):
        r.fail("implementation-plan.md '## Root Cause & Reproduction' has no '### Reproduction Test'")
    if not re.search(r"^## Verification[ \t]*$", plan, re.M):
        r.fail("implementation-plan.md is missing '## Verification' (reproduction test, related tests, "
               "affected UI_contract.md states); test names are written in summary.md during Testing")


def check_single(r: Report, spec: Spec, test_plan: str, workspace: Path, decisions: dict[str, str]) -> None:
    if sp.workspace_type(workspace) != "bugfix":
        r.fail("the single lane is retired for features; plan the change as one slice in the sliced lane "
               "(one user story, '**Lane**: sliced'). Only bug-fix plans use it")
    if spec.stories:
        r.fail(f"single lane must not define user stories (found {', '.join(sorted(spec.stories))}); "
               "use the sliced lane or remove the User Scenarios section")
    for name in ("tasks.md", "feature_list.json"):
        if (workspace / name).exists():
            r.fail(f"single lane does not use {name}; remove it or switch the plan to the sliced lane")
    covers: dict[str, set[str]] = {}
    body = section(test_plan, "Acceptance Test Cases")
    if subsections(body):
        r.fail("single lane keeps one flat '## Acceptance Test Cases' table, without '### US-n' subsections")
    if not test_cases(r, table_rows(body), "Acceptance Test Cases", covers):
        r.fail("test-plan.md '## Acceptance Test Cases' defines no TC-* acceptance test")
    check_coverage(r, spec, covers)


def check_sliced(r: Report, spec: Spec, test_plan: str, workspace: Path, decisions: dict[str, str]) -> None:
    stories = set(spec.stories)
    if not stories:
        r.fail("sliced lane needs at least one user story; a feature that does not split has one story (US-1)")
    owned = set().union(*spec.stories.values()) if spec.stories else set()
    for cap, kinds in spec.required.items():
        for fr in sorted(kinds["FR"]):
            if f"{cap}#{fr}" not in owned:
                r.fail(f"{cap}: {fr} is not owned by any user story")

    # Acceptance tests per story in test-plan.md.
    reference_cases: dict[str, tuple[str, str]] | None = None
    tc_story: dict[str, str] = {}
    for heading, acceptance_section in sliced_sections(r, test_plan, "Acceptance Test Cases"):
        covers: dict[str, set[str]] = {}
        platform_cases: dict[str, tuple[str, str]] = {}
        per_story = subsections(acceptance_section)
        for story in sorted(stories - set(per_story)):
            r.fail(f"test-plan.md '## {heading}' has no '### {story}' subsection")
        for story, body in per_story.items():
            if story not in stories:
                r.fail(f"test-plan.md '### {story}' is not a user story in {sc.story_source(workspace).name}")
            rows = table_rows(body)
            claims = {unquote(row[0]): unquote(row[1]) for row in rows if len(row) >= 2}
            for tc in test_cases(r, rows, story, covers):
                platform_cases[tc] = story, claims.get(tc, "")
        check_coverage(r, spec, covers, out_of_scope_acs(test_plan))
        if reference_cases is None:
            reference_cases = platform_cases
            tc_story = {tc: details[0] for tc, details in platform_cases.items()}
        elif platform_cases != reference_cases:
            r.fail("Android and iOS sliced acceptance tables must cover the same test IDs, stories, and criteria")

    # Spec Coverage Matrix.
    matrix = [row for row in table_rows(section(test_plan, "Spec Coverage Matrix"))[1:] if row]
    for cap, kinds in spec.required.items():
        for kind in ("FR", "AC", "SC"):
            for req_id in sorted(kinds[kind]):
                hits = [row for row in matrix if len(row) >= 6 and unquote(row[0]) == req_id
                        and Path(unquote(row[1])).name == cap]
                if not hits:
                    r.fail(f"test-plan.md Spec Coverage Matrix is missing {cap}#{req_id}")
                    continue
                handling, story, test = hits[0][5], unquote(hits[0][3]), unquote(hits[0][4])
                if handling.startswith("Out of scope"):
                    if spec.refactor and kind == "SC":
                        r.fail(f"rigorous refactor success criterion {req_id} must be In scope")
                    if not re.match(r"^Out of scope — \S", handling):
                        r.fail(f"test-plan.md {cap}#{req_id} out-of-scope handling needs a reason")
                    continue
                if handling != "In scope":
                    r.fail(f"test-plan.md {cap}#{req_id} handling must be 'In scope' or 'Out of scope — <reason>'")
                    continue
                if story not in stories:
                    r.fail(f"test-plan.md {cap}#{req_id} maps to unknown user story '{story}'")
                if test not in tc_story:
                    r.fail(f"test-plan.md {cap}#{req_id} primary test '{test}' is not an acceptance test case")
                elif tc_story[test] != story:
                    r.fail(f"test-plan.md {cap}#{req_id} test {test} belongs to {tc_story[test]}, not {story}")

    tasks_by_story = check_tasks_md(r, stories, workspace, decisions)
    reference_journeys = None
    for heading, journey_section in sliced_sections(r, test_plan, "Production Journey Planning Contract"):
        journeys = {unquote(row[0]): row for row in table_rows(journey_section)
                    if row and re.match(r"^US-\d+$", unquote(row[0]))}
        for story in sorted(stories - set(journeys)):
            r.fail(f"test-plan.md {heading} has no row for {story}")
        shared_details = {sid: row[1:4] + row[6:] for sid, row in journeys.items()}
        if reference_journeys is None:
            reference_journeys = shared_details
            check_feature_list(r, stories, tc_story, journeys, workspace, tasks_by_story)
        elif shared_details != reference_journeys:
            r.fail("Android and iOS production journey tables must agree on slice ownership and shared boundaries")


STORY_SECTION = re.compile(r"^## (US-\d+):[^\n]*\n(.*?)(?=^## |\Z)", re.M | re.S)
TASK_ROW = re.compile(r"^- \[([ xX])\] (T\d{3})\b(.*)$", re.M)


def expand_task_ids(cell: str) -> set[str]:
    """T001, T001-T004, T001–T004, comma lists -> a set of task IDs."""
    ids: set[str] = set()
    for first, last in re.findall(r"T(\d{3})\s*[–—-]\s*T(\d{3})", cell):
        ids.update(f"T{n:03d}" for n in range(int(first), int(last) + 1))
    ids.update(re.findall(r"T\d{3}", re.sub(r"T\d{3}\s*[–—-]\s*T\d{3}", "", cell)))
    return ids


def check_tasks_md(r: Report, stories: set[str], workspace: Path,
                   decisions: dict[str, str]) -> dict[str, dict[str, bool]]:
    """tasks.md: a Slices table, then one '## US-n:' section per slice owning every task.

    Returns {story: {task id: checked}} for the feature_list.json comparison.
    """
    tasks_path = workspace / "tasks.md"
    if not tasks_path.is_file():
        r.fail(f"missing {tasks_path} (required in the sliced lane)")
        return {}
    tasks = tasks_path.read_text(encoding="utf-8")
    sections = [(m.group(1), m.group(2), m.span()) for m in STORY_SECTION.finditer(tasks)]
    order = [story for story, _, _ in sections]
    for dup in duplicates(order):
        r.fail(f"tasks.md has more than one section for {dup}")
    for story in sorted(stories - set(order)):
        r.fail(f"tasks.md has no '## {story}:' section")
    for story in sorted(set(order) - stories):
        r.fail(f"tasks.md section {story} is not a user story in {sc.story_source(workspace).name}")

    by_story: dict[str, dict[str, bool]] = {}
    tagged: set[str] = set()
    for index, (story, body, _) in enumerate(sections):
        if not re.search(rf"^\*\*Slice\*\*:\s*`{story}`", body, re.M):
            r.fail(f"tasks.md section {story} must declare '**Slice**: `{story}`'")
        if index != 0 and re.search(r"^### Prerequisites\b", body, re.M):
            r.fail(f"tasks.md section {story} has '### Prerequisites'; only the first slice ({order[0]}) may")
        if index != len(sections) - 1 and re.search(r"^### Final checks\b", body, re.M):
            r.fail(f"tasks.md section {story} has '### Final checks'; only the last slice ({order[-1]}) may")
        by_story.setdefault(story, {})
        for m in TASK_ROW.finditer(body):
            task_id, rest = m.group(2), m.group(3)
            labels = re.findall(r"\[(US-\d+)\]", rest)
            if not labels:
                r.fail(f"tasks.md {task_id} has no [US-n] label; every task belongs to a slice")
            elif labels != [story]:
                r.fail(f"tasks.md {task_id} is in the {story} section but labelled {', '.join(labels)}")
            by_story[story][task_id] = m.group(1) in "xX"
            for tag in RULE_TAG.findall(rest):
                if decisions.get(tag) != "Required":
                    r.fail(f"tasks.md {task_id} is tagged [{tag}], but Rule Applicability does not mark {tag} Required")
                tagged.add(tag)

    for rule in RULE_IDS:
        if decisions.get(rule) == "Required" and rule not in STANDING_RULES and rule not in tagged:
            r.fail(f"tasks.md has no task tagged [{rule}] for Required rule {rule}")

    spans = [span for _, _, span in sections]
    all_ids = [m.group(2) for m in TASK_ROW.finditer(tasks)]
    if not all_ids:
        r.fail("tasks.md has no '- [ ] T### …' tasks")
    for dup in duplicates(all_ids):
        r.fail(f"tasks.md reuses task ID {dup}")
    for m in TASK_ROW.finditer(tasks):
        if not any(a <= m.start() < b for a, b in spans):
            r.fail(f"tasks.md {m.group(2)} is outside every slice section")

    overview = {unquote(row[0]): row for row in table_rows(section(tasks, "Slices"))
                if row and re.match(r"^US-\d+$", unquote(row[0]))}
    for story in sorted(stories - set(overview)):
        r.fail(f"tasks.md Slices table has no row for {story}")
    for story in sorted(set(overview) - stories):
        r.fail(f"tasks.md Slices table lists {story}, which is not a user story")
    for story, row in overview.items():
        if story not in by_story:
            continue
        listed = expand_task_ids(row[3]) if len(row) > 3 else set()
        actual = set(by_story[story])
        if listed != actual:
            r.fail(f"tasks.md Slices table tasks for {story} ({', '.join(sorted(listed)) or 'none'}) "
                   f"do not match its section ({', '.join(sorted(actual)) or 'none'})")
    return by_story


def check_feature_list(r: Report, stories: set[str], tc_story: dict[str, str], journeys: dict,
                       workspace: Path, tasks_by_story: dict[str, dict[str, bool]]) -> None:
    list_path = workspace / "feature_list.json"
    if not list_path.is_file():
        r.fail(f"missing {list_path} (required in the sliced lane)")
        return
    try:
        features = json.loads(list_path.read_text(encoding="utf-8")).get("features")
    except (json.JSONDecodeError, AttributeError) as exc:
        r.fail(f"{list_path} is not a valid slice contract: {exc}")
        return
    if not isinstance(features, list) or not features:
        r.fail("feature_list.json must contain a non-empty 'features' array")
        return
    slice_ids = [f.get("id") for f in features if isinstance(f, dict)]
    for dup in duplicates([s for s in slice_ids if s]):
        r.fail(f"feature_list.json repeats slice {dup}")
    if set(slice_ids) != stories:
        r.fail(f"feature_list.json slices {sorted(map(str, slice_ids))} do not match user stories {sorted(stories)}")
    for feature in features:
        if not isinstance(feature, dict):
            continue
        sid = feature.get("id")
        expected = {tc for tc, story in tc_story.items() if story == sid}
        listed = set(feature.get("acceptance_test_ids") or [])
        for tc in sorted(expected - listed):
            r.fail(f"feature_list.json {sid} is missing acceptance test {tc}")
        for tc in sorted(listed - expected):
            r.fail(f"feature_list.json {sid} lists {tc}, which test-plan.md does not define for {sid}")
        row, pj = journeys.get(sid), feature.get("production_journey")
        if row and isinstance(pj, dict) and len(row) > 1:
            if bool(pj.get("required")) != row[1].strip().lower().startswith("yes"):
                r.fail(f"feature_list.json {sid} production_journey.required disagrees with test-plan.md")
        check_slice_tasks(r, sid, feature.get("tasks"), tasks_by_story.get(sid))


def check_slice_tasks(r: Report, sid: str, listed, md_tasks: dict[str, bool] | None) -> None:
    """The slice's `tasks` array lists the same tasks as its tasks.md section, with matching progress."""
    if not isinstance(listed, list) or not listed:
        r.fail(f"feature_list.json {sid} needs a non-empty 'tasks' array (id, title, file, done)")
        return
    ids = []
    for task in listed:
        if not isinstance(task, dict) or not re.fullmatch(r"T\d{3}", str(task.get("id", ""))):
            r.fail(f"feature_list.json {sid} has a task without a T### id")
            continue
        ids.append(task["id"])
        if not isinstance(task.get("done"), bool):
            r.fail(f"feature_list.json {sid} {task['id']} needs a boolean 'done'")
        if not task.get("title") or not task.get("file"):
            r.fail(f"feature_list.json {sid} {task['id']} needs 'title' and 'file'")
    for dup in duplicates(ids):
        r.fail(f"feature_list.json {sid} repeats task {dup}")
    if md_tasks is None:
        return
    for task_id in sorted(set(md_tasks) - set(ids)):
        r.fail(f"feature_list.json {sid} is missing task {task_id} from tasks.md")
    for task_id in sorted(set(ids) - set(md_tasks)):
        r.fail(f"feature_list.json {sid} lists {task_id}, which is not in its tasks.md section")
    for task in listed:
        if isinstance(task, dict) and task.get("id") in md_tasks and isinstance(task.get("done"), bool):
            if task["done"] != md_tasks[task["id"]]:
                r.fail(f"{task['id']} is {'done' if task['done'] else 'not done'} in feature_list.json "
                       f"but {'checked' if md_tasks[task['id']] else 'unchecked'} in tasks.md")


def state_invariants(workspace: Path) -> set[str]:
    """INV-# cited by the Requirements line of a UI_contract.md state."""
    path = workspace / "UI_contract.md"
    if not path.is_file():
        return set()
    details = section(path.read_text(encoding="utf-8"), "State Details")
    lines = re.findall(r"^- Requirements:.*(?:\n[ \t]+\S.*)*", details, re.M)
    return set(INV_ID.findall("\n".join(lines)))


def check_invariants(r: Report, spec: Spec, workspace: Path, coverage: list[dict[str, str]]) -> None:
    if workspace.name[:10] < INVARIANTS_FROM:
        return
    intent_path = workspace / "intent.md"
    if not intent_path.is_file():
        return  # reported by read_requirements
    body = slp.section(intent_path.read_text(encoding="utf-8"), "Invariants") or ""
    try:
        rows = slp.table(body, INVARIANT_COLUMNS)
    except slp.PlanError as exc:
        r.fail(f"intent.md '## Invariants': {exc}")
        return
    if not rows and not re.search(r"^None — [^\s<]", body, re.M):
        r.fail("intent.md needs a '## Invariants' table, or 'None — <reason>' when the change has none")
    handling = {(Path(slp._strip(c["Capability file"])).stem, slp._strip(c["Source requirement"])):
                slp._strip(c["Handling"]) for c in coverage}
    in_states = state_invariants(workspace)
    ids = [slp._strip(row["ID"]) for row in rows]
    for dup in duplicates(ids):
        r.fail(f"intent.md {dup} is defined more than once")
    for inv, row in zip(ids, rows):
        if not re.fullmatch(r"INV-\d+", inv):
            r.fail(f"intent.md '## Invariants' has a row without an INV-# ID: '{inv}'")
            continue
        if not row["Must always hold"] or row["Must always hold"].startswith("<"):
            r.fail(f"intent.md {inv} does not state what must always hold")
        scope = slp._strip(row["Scope"])
        if scope not in INVARIANT_SCOPES:
            r.fail(f"intent.md {inv} Scope must be 'Logic', 'UI' or 'Logic + UI' (found '{scope}')")
        stories = re.findall(r"US-\d+", row["Stories"])
        if not stories:
            r.fail(f"intent.md {inv} names no user story")
        for story in sorted(set(stories) - set(spec.stories)):
            r.fail(f"intent.md {inv} names {story}, which is not a user story")
        refs = CRITERION_REF.findall(row["Proven by"])
        if len(refs) != len(re.findall(r"(?:AC|SC)-\d+", row["Proven by"])):
            r.fail(f"intent.md {inv} must cite each criterion as <capability>#AC-### or intent#SC-###")
        for ref in refs:
            if ref not in handling and ref[1] not in spec.known_acs:
                r.fail(f"intent.md {inv} cites {'#'.join(ref)}, which no listed criterion defines")
        if not any(handling.get(ref) == "In scope" for ref in refs):
            r.fail(f"intent.md {inv} has no In scope criterion in Acceptance Coverage that proves it")
        if "UI" in scope and inv not in in_states:
            r.fail(f"intent.md {inv} covers UI, but no UI_contract.md state cites it in its Requirements line")
    for inv in sorted(in_states - set(ids)):
        r.fail(f"UI_contract.md cites {inv}, which intent.md does not define")


def check_sliced_plan(r: Report, spec: Spec, workspace: Path, decisions: dict[str, str]) -> None:
    """Sliced lane without feature_list.json: the plan's Slices and Verification Strategy, and tasks.md."""
    stories = set(spec.stories)
    if not stories:
        r.fail("sliced lane needs at least one user story; a feature that does not split has one story (US-1)")
    owned = set().union(*spec.stories.values()) if spec.stories else set()
    for cap, kinds in spec.required.items():
        for fr in sorted(kinds["FR"]):
            if f"{cap}#{fr}" not in owned:
                r.fail(f"{cap}: {fr} is not owned by any user story")
    try:
        ids = [slp._strip(row["Slice"]) for row in slp.slices(workspace)]
    except slp.PlanError as exc:
        r.fail(str(exc))
        return
    for story in sorted(stories - set(ids)):
        r.fail(f"implementation-plan.md '## Slices' has no row for {story}")
    for story in sorted(set(ids) - stories):
        r.fail(f"implementation-plan.md '## Slices' lists {story}, which is not a user story in intent.md")
    for problem in slp.check(workspace, planning=True):
        r.fail(problem)

    try:
        coverage = slp.table(slp._plan_part(workspace, "Acceptance Coverage"), slp.COVERAGE_COLUMNS)
    except slp.PlanError:
        coverage = []  # reported by slp.check
    if not coverage:
        r.fail("implementation-plan.md '## Verification Strategy' needs an '### Acceptance Coverage' table")
    for cap, kinds in spec.required.items():
        for kind in ("FR", "AC", "SC"):
            for req_id in sorted(kinds[kind]):
                hits = [c for c in coverage if slp._strip(c["Source requirement"]) == req_id
                        and Path(slp._strip(c["Capability file"])).name == cap]
                if not hits:
                    r.fail(f"implementation-plan.md Acceptance Coverage is missing {cap}#{req_id}")
                    continue
                if len(hits) > 1:
                    r.fail(f"implementation-plan.md Acceptance Coverage lists {cap}#{req_id} more than once")
                handling = slp._strip(hits[0]["Handling"])
                if handling.startswith("Out of scope"):
                    if not re.match(r"^Out of scope — \S", handling):
                        r.fail(f"implementation-plan.md Acceptance Coverage {cap}#{req_id} out-of-scope handling needs a reason")
                elif handling != "In scope":
                    r.fail(f"implementation-plan.md Acceptance Coverage {cap}#{req_id} handling must be "
                           "'In scope' or 'Out of scope — <reason>'")
    for c in coverage:
        req_id = slp._strip(c["Source requirement"])
        if spec.refactor and req_id.startswith(("FR-", "AC-")):
            cap = Path(slp._strip(c["Capability file"])).name
            if req_id not in spec.preserved.get(cap, {}).get(req_id[:2], set()):
                r.fail(f"implementation-plan.md Acceptance Coverage cites unknown existing {cap}#{req_id}")
        if req_id.startswith("AC-") and req_id not in spec.known_acs:
            r.fail(f"implementation-plan.md Acceptance Coverage cites {req_id}, which no listed capability file or delta defines")
    check_invariants(r, spec, workspace, coverage)

    tasks_path = workspace / "tasks.md"
    if not tasks_path.is_file():
        return  # reported by slp.check
    text = tasks_path.read_text(encoding="utf-8")
    first_section = re.search(r"^## US-\d+\b", text, re.M)
    all_ids, tagged = [], set()
    for m in TASK_ROW.finditer(text):
        all_ids.append(m.group(2))
        if not first_section or m.start() < first_section.start():
            r.fail(f"tasks.md {m.group(2)} is outside every '## US-n — <title>' section")
        for tag in RULE_TAG.findall(m.group(3)):
            if decisions.get(tag) != "Required":
                r.fail(f"tasks.md {m.group(2)} is tagged [{tag}], but Rule Applicability does not mark {tag} Required")
            tagged.add(tag)
    for dup in duplicates(all_ids):
        r.fail(f"tasks.md reuses task ID {dup}")
    for rule in RULE_IDS:
        if decisions.get(rule) == "Required" and rule not in STANDING_RULES and rule not in tagged:
            r.fail(f"tasks.md has no task tagged [{rule}] for Required rule {rule}")


def check(workspace: Path, root: Path, pre_approval: bool = False) -> Report:
    r = Report()
    plan_path, test_plan_path = workspace / "implementation-plan.md", workspace / "test-plan.md"
    if not plan_path.is_file():
        r.fail(f"missing {plan_path}")
        return r
    plan = plan_path.read_text(encoding="utf-8")
    # Sliced lane planned on or after 2026-12-08: no test-plan.md and no feature_list.json.
    slice_layout = slp.is_sliced(workspace) and not slp.is_legacy(workspace)
    single_plan = (not slice_layout and not test_plan_path.is_file()
                   and re.search(r"^\*\*Lane\*\*:\s*`?single", plan, re.M) is not None)
    if not slice_layout and not single_plan and not test_plan_path.is_file():
        r.fail(f"missing {test_plan_path}")
        return r
    test_plan = "" if slice_layout or single_plan else test_plan_path.read_text(encoding="utf-8")

    m = re.search(r"^\*\*Feature ID\*\*:\s*`?([a-z0-9][a-z0-9-]*)`?\s*$", plan, re.M)
    if not m:
        r.fail("implementation-plan.md must declare '**Feature ID**: `<feature-id>`'")
        return r
    feature_id = m.group(1)
    if not workspace.name.endswith(feature_id):
        r.fail(f"workspace '{workspace.name}' does not end with feature ID '{feature_id}'")
    m = re.search(r"^\*\*Lane\*\*:\s*`?(single|sliced)`?\s*(\*\(.*\)\*)?\s*$", plan, re.M)
    if not m:
        r.fail("implementation-plan.md must declare '**Lane**: single' or '**Lane**: sliced'")
        return r

    spec = read_requirements(r, plan, feature_id, root, workspace, pre_approval)
    if spec.refactor and not slice_layout:
        r.fail("a rigorous refactor requires a sliced plan with plan-owned Verification Strategy")
    if spec.refactor and not pre_approval and not re.search(r"^\*\*Status\*\*:[ \t]*Approved\b", plan, re.M):
        r.fail("rigorous refactor implementation-plan.md **Status** is not Approved")
    if spec.lane and spec.lane != m.group(1):
        r.fail(f"{sc.story_source(workspace).name} makes the change {spec.lane}, "
               f"but implementation-plan.md declares {m.group(1)}")
    decisions = check_rules(r, plan)
    if slice_layout:
        if m.group(1) != "sliced":
            r.fail("implementation-plan.md has a '## Slices' table but declares '**Lane**: single'")
        elif test_plan_path.is_file():
            r.fail("a sliced plan keeps its verification strategy in implementation-plan.md and its tests "
                   "in summary.md slice sections; remove test-plan.md")
        else:
            check_sliced_plan(r, spec, workspace, decisions)
        return r
    if single_plan:
        check_single_plan(r, spec, plan, workspace)
        return r
    check_rule_test_mapping(r, test_plan, decisions)
    (check_single if m.group(1) == "single" else check_sliced)(r, spec, test_plan, workspace, decisions)
    return r


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("feature_dir")
    parser.add_argument("--project-root", default=os.environ.get("HARNESS_PROJECT_ROOT", os.getcwd()))
    parser.add_argument("--pre-approval", action="store_true",
                        help="skip the approval fields (intent.md Status and recorded SHA-256 values)")
    args = parser.parse_args()
    root = Path(args.project_root).resolve()
    workspace = Path(args.feature_dir)
    workspace = (workspace if workspace.is_absolute() else root / workspace).resolve()
    report = check(workspace, root, args.pre_approval)
    for message in report.failures:
        print(f"FAIL: {message}", file=sys.stderr)
    if report.failures:
        print(f"FAIL: analyze gate found {len(report.failures)} inconsistency(ies) in {workspace.name}", file=sys.stderr)
        return 1
    suffix = " (pre-approval: intent Status and SHA-256 not yet required)" if args.pre_approval else ""
    print(f"OK: requirements and plans are consistent for {workspace.name}{suffix}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
