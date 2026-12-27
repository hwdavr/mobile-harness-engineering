#!/usr/bin/env python3
"""Validate single-lane acceptance rows and their recorded test evidence.

Usage:
    check-single-lane-traceability.py [--platform <android|ios>] <feature-dir> --planning|--test|--evaluate <project-root>

Normally called by check-acceptance-test-traceability.sh, which passes the platform through
HARNESS_PLATFORM. A bug fix writes its acceptance rows during Testing in summary.md `## Tests`
(shared Android and iOS plan: `## Tests — <platform>`); a workspace written before 2026-12-09 keeps
them in test-plan.md `## Acceptance Test Cases`. Each row names a test file and method and a
suite-scoped exact command; the platform adapter (<app>/harness/platform_adapter.py) owns the test
paths, command rules, test-method detection, and result parsing (JUnit XML / xcresult).

--evaluate reads the executed evidence from summary.md `## Test Evidence` (shared Android and iOS
plan: `## Test Evidence — <platform>`):

    | Test ID | Executed command | Exit status | Test count | Result report |

Result report is the JUnit XML path or the `.xcresult` bundle, relative to the app root. A workspace
written before 2026-12-08 may instead keep acceptance-evidence[-<platform>].json.
"""
import os
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent / "lib"))
import harness_platform  # noqa: E402  (harness/scripts/lib/harness_platform.py)
import test_tags  # noqa: E402  (harness/scripts/lib/test_tags.py)

HEADER = ("| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | "
          "Setup and action | Required assertions | Exact command |")
# A workspace dated test_tags.TAGGED_FROM or later: a row names no test; its tests carry the AC tag.
TAGGED_HEADER = ("| Test ID | Covers AC | Test layer | Shared scenario(s) | "
                 "Setup and action | Required assertions |")
EVIDENCE_HEADER = "| Test ID | Executed command | Exit status | Test count | Result report |"


def summary_evidence(feature, platform, per_platform):
    """Evidence entries from summary.md '## Test Evidence[ — <platform>]', or None when absent."""
    summary = feature / "summary.md"
    if not summary.is_file():
        return None
    heading = f"Test Evidence — {platform}" if per_platform else "Test Evidence"
    section = re.search(r"(?ms)^## " + re.escape(heading) + r"\s*$\n(.*?)(?=^## |\Z)", summary.read_text())
    if not section:
        return None
    if EVIDENCE_HEADER not in section.group(1):
        fail(f"summary.md '## {heading}' must use the table {EVIDENCE_HEADER}")
    entries = []
    for line in section.group(1).splitlines():
        cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
        if not cells or not cells[0].startswith("TC-") or len(cells) < 5:
            continue
        test_id, command, status, count, report = cells[:5]
        entry = {"test_id": test_id, "executed_command": command,
                 "exit_status": int(status) if re.fullmatch(r"-?\d+", status) else status,
                 "test_count": int(count) if re.fullmatch(r"\d+", count) else count}
        entry["xcresult" if report.rstrip("/").endswith(".xcresult") else "junit_xml"] = report
        entries.append(entry)
    return entries


def fail(message):
    sys.exit(f"FAIL: {message}")


def check(message):
    if message:
        fail(message)


def main(argv):
    platform, args = harness_platform.pop_platform(argv)
    if len(args) != 3 or args[1] not in ("--planning", "--test", "--evaluate"):
        sys.exit(__doc__)
    adapter = harness_platform.load(platform)
    feature, mode, root = Path(args[0]), args[1], Path(args[2])
    legacy = (feature / "test-plan.md").is_file()
    source = feature / ("test-plan.md" if legacy else "summary.md")
    if not source.is_file():
        fail(f"missing {source}")
    contract = source.read_text()
    title = "Acceptance Test Cases" if legacy else "Tests"
    platform_sections = re.findall(r"(?m)^## " + title + r" — (android|ios)\s*$", contract)
    heading = f"{title} — {platform}" if platform_sections else title
    section = re.search(r"(?ms)^## " + re.escape(heading) + r"\s*$\n(.*?)(?=^## |\Z)", contract)
    if not section:
        fail(f"{source.name} is missing the '## {heading}' acceptance table")
    tagged = test_tags.tagged_mode(feature)
    columns = 6 if tagged else 8
    if (TAGGED_HEADER if tagged else HEADER) not in section.group(1):
        fail("invalid acceptance table header")
    rows = []
    for line in section.group(1).splitlines():
        cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
        if cells and cells[0].startswith("TC-") and not re.fullmatch(r"TC-[0-9]+", cells[0]):
            fail(f"invalid single-lane acceptance test ID: {cells[0]}")
        if cells and re.fullmatch(r"TC-[0-9]+", cells[0]):
            if len(cells) != columns or any(not cell for cell in cells):
                fail(f"invalid acceptance row: {line}")
            rows.append(cells)
    if not rows or len({row[0] for row in rows}) != len(rows):
        fail("missing or duplicate single-lane acceptance test IDs")

    evidence = {}
    if mode == "--evaluate":
        entries = summary_evidence(feature, platform, bool(platform_sections))
        if entries is None:
            try:
                evidence_file = f"acceptance-evidence-{platform}.json" if platform_sections else "acceptance-evidence.json"
                entries = json.loads((feature / evidence_file).read_text())
            except (OSError, ValueError, KeyError, TypeError) as exc:
                fail(f"no '## Test Evidence' table in summary.md (or legacy acceptance-evidence.json): {exc}")
        try:
            evidence = {entry["test_id"]: entry for entry in entries}
        except (KeyError, TypeError) as exc:
            fail(f"invalid acceptance evidence: {exc}")
        if len(evidence) != len(entries):
            fail("duplicate acceptance evidence IDs")

    # Shared scenarios live in the common harness (sharedContracts/); a fixture root may carry its own.
    scenario_roots = (root, harness_platform.COMMON_ROOT)
    if tagged:
        tests = [] if mode == "--planning" else test_tags.scan(adapter, root)
        resolved = []
        for test_id, covers, layer, scenarios, setup, assertions in rows:
            if not test_tags.ac_tags(covers):
                fail(f"{test_id} 'Covers AC' must be <capability>#AC-###")
            if mode == "--planning":
                resolved.append([test_id, covers, layer, None, scenarios, setup, assertions, None])
                continue
            found, error = test_tags.for_row(adapter, tests, covers, layer)
            check(f"{test_id}: {error}" if error else None)
            resolved += [[test_id, covers, layer, test.target, scenarios, setup, assertions,
                          adapter.TEST_TAGS.command(test)] for test in found]
        rows = resolved

    for test_id, covers, _layer, target, scenarios, setup, assertions, command in rows:
        if target is None:  # planning a tagged row: the test is not written yet
            if not re.findall(r"sharedContracts/test-scenarios/[\w.-]+\.json", scenarios) and scenarios != "N/A — no API":
                fail(f"{test_id} has invalid shared scenarios")
            continue
        if "#" not in target:
            fail(f"{test_id} must name a test file and method")
        filename, method = target.split("#", 1)
        check(adapter.single_lane_target(test_id, filename, method))
        if re.search(r"\b(?:opens?|opening|navigates? to)\s+(?:the\s+)?(?:existing\s+)?(?:target\s+)?(?:editor\s+)?route\b",
                     setup + " " + assertions, re.I):
            journey = re.search(r"(?ms)^## Production Journey Boundary\s*$\n(.*?)(?=^## |\Z)", contract)
            owned = journey and (any(tag in journey.group(1) for tag in test_tags.ac_tags(covers)) if tagged
                                 else filename in journey.group(1) and method in journey.group(1))
            if not owned:
                fail(f"{test_id} route claim is not owned by the production journey")
        check(adapter.single_lane_command_error(test_id, filename, method, command, root))
        paths = re.findall(r"sharedContracts/test-scenarios/[\w.-]+\.json", scenarios)
        if not paths and scenarios != "N/A — no API":
            fail(f"{test_id} has invalid shared scenarios")

        if mode != "--planning":
            if not (root / filename).is_file():
                fail(f"{test_id} declared test source is missing")
            error, body = adapter.single_lane_method_body(root, test_id, filename, method)
            check(error)
            for path in paths:
                if not any((base / path).is_file() for base in scenario_roots) or Path(path).name not in body:
                    fail(f"{test_id} declared scenario is missing or not referenced")
            if adapter.SINGLE_LANE_RENDERED_OUTPUT:
                result = subprocess.run(
                    ["bash", str(Path(__file__).parent / "check-rendered-output-contract.sh"), "--platform", platform,
                     "--project-root", str(root), "--test-file", str(root / filename), "--test-method", method,
                     "--claim", setup + " " + assertions], check=False)
                if result.returncode:
                    fail(f"{test_id} rendered-output contract failed")

        if mode == "--evaluate":
            entry = evidence.get(test_id, {})
            if entry.get("exit_status") != 0 or not isinstance(entry.get("test_count"), int) or entry["test_count"] < 1:
                fail(f"{test_id} has no successful nonempty test evidence")
            check(adapter.single_lane_evidence_scoped(test_id, filename, method, entry.get("executed_command", ""), root))
            check(adapter.single_lane_result_error(root, test_id, filename, method, entry))
    print(f"PASS: {len(rows)} single-lane acceptance test row(s) have valid traceability in {mode} mode.")


if __name__ == "__main__":
    main(sys.argv[1:])
