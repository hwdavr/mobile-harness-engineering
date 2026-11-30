#!/usr/bin/env python3
"""Validate single-lane acceptance rows and their recorded test evidence.

Usage:
    check-single-lane-traceability.py [--platform <android|ios>] <feature-dir> --planning|--test|--evaluate <project-root>

Normally called by check-acceptance-test-traceability.sh, which passes the platform through
HARNESS_PLATFORM. Each `## Acceptance Test Cases` row names a test file and method and a
suite-scoped exact command; the platform adapter (<app>/harness/platform_adapter.py) owns the test
paths, command rules, test-method detection, and result parsing (JUnit XML / xcresult).
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import harness_platform  # noqa: E402  (harness/scripts/lib/harness_platform.py)

HEADER = ("| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | "
          "Setup and action | Required assertions | Exact command |")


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
    contract = (feature / "test-plan.md").read_text()
    platform_sections = re.findall(r"(?m)^## Acceptance Test Cases — (android|ios)\s*$", contract)
    heading = f"Acceptance Test Cases — {platform}" if platform_sections else "Acceptance Test Cases"
    section = re.search(r"(?ms)^## " + re.escape(heading) + r"\s*$\n(.*?)(?=^## |\Z)", contract)
    if not section:
        fail("missing Acceptance Test Cases section")
    if HEADER not in section.group(1):
        fail("invalid acceptance table header")
    rows = []
    for line in section.group(1).splitlines():
        cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
        if cells and cells[0].startswith("TC-") and not re.fullmatch(r"TC-[0-9]+", cells[0]):
            fail(f"invalid single-lane acceptance test ID: {cells[0]}")
        if cells and re.fullmatch(r"TC-[0-9]+", cells[0]):
            if len(cells) != 8 or any(not cell for cell in cells):
                fail(f"invalid acceptance row: {line}")
            rows.append(cells)
    if not rows or len({row[0] for row in rows}) != len(rows):
        fail("missing or duplicate single-lane acceptance test IDs")

    evidence = {}
    if mode == "--evaluate":
        try:
            evidence_file = f"acceptance-evidence-{platform}.json" if platform_sections else "acceptance-evidence.json"
            entries = json.loads((feature / evidence_file).read_text())
            evidence = {entry["test_id"]: entry for entry in entries}
            if len(evidence) != len(entries):
                fail("duplicate acceptance evidence IDs")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            fail(f"invalid acceptance-evidence.json: {exc}")

    # Shared scenarios live in the common harness (sharedContracts/); a fixture root may carry its own.
    scenario_roots = (root, harness_platform.COMMON_ROOT)
    for test_id, _ac, _layer, target, scenarios, setup, assertions, command in rows:
        if "#" not in target:
            fail(f"{test_id} must name a test file and method")
        filename, method = target.split("#", 1)
        check(adapter.single_lane_target(test_id, filename, method))
        if re.search(r"\b(?:opens?|opening|navigates? to)\s+(?:the\s+)?(?:existing\s+)?(?:target\s+)?(?:editor\s+)?route\b",
                     setup + " " + assertions, re.I):
            journey = re.search(r"(?ms)^## Production Journey Boundary\s*$\n(.*?)(?=^## |\Z)", contract)
            if not journey or filename not in journey.group(1) or method not in journey.group(1):
                fail(f"{test_id} route claim is not owned by the production journey")
        check(adapter.single_lane_command_error(test_id, filename, method, command))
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
            check(adapter.single_lane_evidence_scoped(test_id, filename, method, entry.get("executed_command", "")))
            check(adapter.single_lane_result_error(root, test_id, filename, method, entry))
    print(f"PASS: {len(rows)} single-lane acceptance test row(s) have valid traceability in {mode} mode.")


if __name__ == "__main__":
    main(sys.argv[1:])
