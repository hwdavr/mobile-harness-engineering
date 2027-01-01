#!/usr/bin/env bash
# Critical Journey Registry Checker
# Validates the journey registry, checks destination coverage,
# and executes registered journeys as a regression gate. Test-file rules, the selector field
# (gradle_selector / xcode_selector), destinations, and runner commands come from
# <app>/harness/platform_adapter.py. An entry may set `platform: android|ios`; each platform
# validates and runs only its own entries (entries without `platform` apply to both).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$SCRIPT_DIR/lib/platform.sh"
harness_platform_init "$@"; shift "$HARNESS_PLATFORM_SHIFT"
PROJECT_ROOT="${HARNESS_PROJECT_ROOT:-$HARNESS_APP_ROOT}"

REGISTRY_PATH=""
DESTINATIONS_FILE=""
MODE=""
TARGET_ID=""
APP_BASE=""
COMMON_BASE=""
FEATURE_DIR=""
SLICE=""
DRY_RUN=0

usage() {
  cat << 'EOF' >&2
Usage: bash harness/scripts/check-journey-registry.sh --platform <android|ios> [OPTIONS] <MODE>

Options:
  --registry <path>           Path to journey-registry.yaml (default: docs/product/journey-registry.yaml)
  --project-root <path>       Root directory of the app (default: the --platform app checkout)
  --destinations-file <path>  File declaring the app destinations/routes (Android default: Destinations.kt)
  --dry-run                   Print execution commands without running tests
  --app-base <commit>         App commit before the change (for --run-affected)
  --common-base <commit>      Common harness commit before the change (for --run-affected)
  --feature-dir <path>        Workspace with Verify Baseline receipts (with --slice)
  --slice <id>                Slice whose platform baseline supplies both commits

Modes (must specify exactly one):
  --validate                  Validate registry schema, file paths, methods, and selectors
  --check-coverage            Report destination coverage against the declared destinations
  --run-all                   Run registered journeys with the platform runner (Gradle/AndroidJUnitRunner, xcodebuild)
  --run-one <journey-id>      Run a specific journey test by ID
  --run-affected              Run journeys affected by the diff, or all if scope is uncertain

Exit codes:
  0: All validations/checks/tests passed
  1: Test failure or regression
  2: Schema/validation error, missing file, or invalid arguments
EOF
  exit 2
}

while [ $# -gt 0 ]; do
  case "$1" in
    --registry)
      [ $# -ge 2 ] || usage
      REGISTRY_PATH="$2"
      shift 2
      ;;
    --project-root)
      [ $# -ge 2 ] || usage
      PROJECT_ROOT="$2"
      shift 2
      ;;
    --destinations-file)
      [ $# -ge 2 ] || usage
      DESTINATIONS_FILE="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --validate)
      MODE="validate"
      shift
      ;;
    --check-coverage)
      MODE="check-coverage"
      shift
      ;;
    --run-all)
      MODE="run-all"
      shift
      ;;
    --run-affected)
      MODE="run-affected"
      shift
      ;;
    --app-base|--common-base|--feature-dir|--slice)
      [ $# -ge 2 ] || usage
      case "$1" in
        --app-base) APP_BASE="$2" ;;
        --common-base) COMMON_BASE="$2" ;;
        --feature-dir) FEATURE_DIR="$2" ;;
        --slice) SLICE="$2" ;;
      esac
      shift 2
      ;;
    --run-one)
      [ $# -ge 2 ] || usage
      MODE="run-one"
      TARGET_ID="$2"
      shift 2
      ;;
    --help|-h)
      usage
      ;;
    *)
      echo "Error: Unknown option '$1'" >&2
      usage
      ;;
  esac
done

[ -n "$MODE" ] || usage
if [ -n "$FEATURE_DIR$SLICE" ]; then
  [ "$MODE" = "run-affected" ] && [ -n "$FEATURE_DIR" ] && [ -n "$SLICE" ] \
    && [ -z "$APP_BASE$COMMON_BASE" ] || usage
fi
if [ -n "$APP_BASE$COMMON_BASE" ]; then
  [ "$MODE" = "run-affected" ] || usage
fi

if [ -z "$REGISTRY_PATH" ]; then
  REGISTRY_PATH="$(harness_product_root "$PROJECT_ROOT")/docs/product/journey-registry.yaml"
elif [[ "$REGISTRY_PATH" != /* ]]; then
  REGISTRY_PATH="$PROJECT_ROOT/$REGISTRY_PATH"
fi

if [ -z "$DESTINATIONS_FILE" ]; then
  DEFAULT_DESTINATIONS="$(harness_platform get DESTINATIONS_FILE)"
  [ -z "$DEFAULT_DESTINATIONS" ] || DESTINATIONS_FILE="$PROJECT_ROOT/$DEFAULT_DESTINATIONS"
elif [[ "$DESTINATIONS_FILE" != /* ]]; then
  DESTINATIONS_FILE="$PROJECT_ROOT/$DESTINATIONS_FILE"
fi

export PROJECT_ROOT
export REGISTRY_PATH
export DESTINATIONS_FILE
export MODE
export TARGET_ID
export APP_BASE COMMON_BASE FEATURE_DIR SLICE
export DRY_RUN

python3 - "$HARNESS_COMMON_SCRIPTS/lib" << 'PYTHON_SCRIPT'
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import harness_platform  # noqa: E402

adapter = harness_platform.load(os.environ["HARNESS_PLATFORM"])
SELECTOR = adapter.JOURNEY_SELECTOR_KEY
project_root = Path(os.environ["PROJECT_ROOT"]).resolve()
registry_path = Path(os.environ["REGISTRY_PATH"]).resolve()
destinations_file = Path(os.environ["DESTINATIONS_FILE"]).resolve() if os.environ.get("DESTINATIONS_FILE") else None
mode = os.environ["MODE"]
target_id = os.environ.get("TARGET_ID", "")
dry_run = os.environ.get("DRY_RUN", "0") == "1"

def is_placeholder(val):
    if not val:
        return True
    s = str(val).strip()
    if s in {"", "N/A", "n/a", "null", "None"}:
        return True
    if re.search(r"\{[^{}]*\}", s):
        return True
    if re.search(r"<[^<>]*>", s):
        return True
    if "[Class]" in s:
        return True
    return False

def parse_yaml_journeys(text):
    journeys = []
    current = None
    current_list_key = None
    for line_num, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if line.startswith("  - id:") or line.startswith("  -"):
            if current:
                journeys.append(current)
            current = {"_line": line_num}
            current_list_key = None
            if line.startswith("  - id:"):
                val = line.split(":", 1)[1].strip().strip("\"'")
                current["id"] = val
            continue
        if current is not None:
            if line.startswith("      - "):
                val = line.strip()[2:].strip().strip("\"'")
                if current_list_key and isinstance(current.get(current_list_key), list):
                    current[current_list_key].append(val)
                continue
            if ":" in line:
                parts = line.split(":", 1)
                k = parts[0].strip()
                v = parts[1].strip()
                if not v:
                    current[k] = []
                    current_list_key = k
                else:
                    current_list_key = None
                    v = v.strip("\"'")
                    current[k] = v
    if current:
        journeys.append(current)
    return journeys

def validate_registry():
    if not registry_path.is_file():
        print(f"FAIL: Journey registry file not found: {registry_path}", file=sys.stderr)
        return False, []

    content = registry_path.read_text(encoding="utf-8")
    if not content.strip():
        print(f"FAIL: Journey registry is empty: {registry_path}", file=sys.stderr)
        return False, []

    journeys = parse_yaml_journeys(content)
    if not journeys:
        print(f"FAIL: No journeys found in registry: {registry_path}", file=sys.stderr)
        return False, []

    # A shared registry may hold one entry per platform (`platform: android|ios`).
    # Entries without `platform` apply to every platform. Each platform validates and runs only its own.
    platform = os.environ["HARNESS_PLATFORM"]
    unknown_platform = [j.get("id", "UNKNOWN") for j in journeys if j.get("platform", platform) not in ("android", "ios")]
    if unknown_platform:
        print(f"FAIL: journey(s) declare an unknown platform (expected android or ios): {', '.join(unknown_platform)}", file=sys.stderr)
        return False, []
    journeys = [j for j in journeys if j.get("platform", platform) == platform]
    if not journeys:
        print(f"FAIL: No journeys declared for platform '{platform}' in registry: {registry_path}", file=sys.stderr)
        return False, []

    required_fields = [
        "id",
        "description",
        "introduced_by",
        "destinations",
        "test_file",
        "test_method",
        SELECTOR,
        "boundary",
        "post_return_assertion",
    ]

    violations = []
    seen_ids = set()

    for idx, j in enumerate(journeys):
        entry_desc = f"entry #{idx+1} (id='{j.get('id', 'UNKNOWN')}')"
        for field in required_fields:
            val = j.get(field)
            if val is None:
                violations.append(f"{entry_desc}: missing required field '{field}'")
            elif isinstance(val, list):
                if len(val) == 0:
                    violations.append(f"{entry_desc}: field '{field}' must not be empty")
                else:
                    for item in val:
                        if is_placeholder(item):
                            violations.append(f"{entry_desc}: field '{field}' contains placeholder item '{item}'")
            elif is_placeholder(val):
                violations.append(f"{entry_desc}: field '{field}' has empty or placeholder value '{val}'")

        jid = j.get("id")
        if jid:
            if jid in seen_ids:
                violations.append(f"{entry_desc}: duplicate journey id '{jid}'")
            seen_ids.add(jid)

        test_file_str = j.get("test_file")
        if test_file_str and not is_placeholder(test_file_str):
            test_file_path = (project_root / test_file_str).resolve()
            if not test_file_path.is_file():
                violations.append(f"{entry_desc}: test_file does not exist: {test_file_str}")
            elif not test_file_str.endswith(adapter.JOURNEY_TEST_SUFFIX):
                violations.append(f"{entry_desc}: test_file must end with {adapter.JOURNEY_TEST_SUFFIX}")
            else:
                test_content = test_file_path.read_text(encoding="utf-8")
                method = j.get("test_method")
                selector = j.get(SELECTOR)
                violations += adapter.journey_registry_entry_errors(
                    entry_desc, test_file_str, test_content,
                    method if method and not is_placeholder(method) else None,
                    selector if selector and not is_placeholder(selector) else None)

    if violations:
        print("======================================================", file=sys.stderr)
        print("  Journey Registry Validation FAILED", file=sys.stderr)
        print("======================================================", file=sys.stderr)
        for v in violations:
            print(f"  FAIL: {v}", file=sys.stderr)
        return False, journeys

    print("======================================================")
    print("  Journey Registry Validation PASSED")
    print("======================================================")
    print(f"  Registry: {registry_path}")
    print(f"  Total valid journeys: {len(journeys)}")
    for j in journeys:
        print(f"    - [{j['id']}] {j['description']}")
        print(f"        Selector: {j[SELECTOR]}")
        print(f"        Boundary: {j['boundary']}")
    return True, journeys

def check_coverage(journeys):
    if destinations_file is None or not destinations_file.is_file():
        print(f"FAIL: Destinations file not found: {destinations_file}", file=sys.stderr)
        sys.exit(2)

    content = destinations_file.read_text(encoding="utf-8")
    app_destinations = adapter.journey_destinations(content)

    dest_to_journeys = {}
    for d in app_destinations:
        dest_to_journeys[d] = []

    for j in journeys:
        for d in j.get("destinations", []):
            if d in dest_to_journeys:
                dest_to_journeys[d].append(j["id"])
            else:
                dest_to_journeys[d] = [j["id"]]

    covered = [d for d in app_destinations if dest_to_journeys.get(d)]
    uncovered = [d for d in app_destinations if not dest_to_journeys.get(d)]

    pct = (len(covered) / len(app_destinations) * 100.0) if app_destinations else 0.0

    print("======================================================")
    print("  Critical Journey Destination Coverage")
    print("======================================================")
    print(f"  Destinations source: {destinations_file}")
    print(f"  Coverage: {len(covered)} / {len(app_destinations)} ({pct:.1f}%)\n")

    print("  COVERED DESTINATIONS:")
    for d in covered:
        ids = ", ".join(dest_to_journeys[d])
        print(f"    [+] {d:<20} -> covered by {ids}")

    print("\n  UNCOVERED DESTINATIONS:")
    for d in uncovered:
        print(f"    [-] {d}")

    print("======================================================")

def preflight():
    """Stop before a device run that would have to be repeated."""
    problems = []
    workspace, scope = os.environ.get("FEATURE_DIR", ""), os.environ.get("SLICE", "")
    if workspace:
        import stage_progress

        platform = os.environ["HARNESS_PLATFORM"]
        ws = Path(workspace).resolve()
        current = stage_progress.source_fingerprint(ws.parent.parent / platform)
        if current:
            problem = stage_progress.fresh_gate_problem(ws, scope, platform, "Implement", current)
        else:
            problem = f"cannot fingerprint {platform}/ (not a git checkout)"
        if problem:
            problems.append(f"{problem}. Journeys run only on source that has passed Implement.")
    check = getattr(adapter, "journey_preflight_errors", None)
    if check:
        problems += check()
    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
    if problems:
        sys.exit(1)

def run_journey_command(cmd, expected_methods):
    import time

    start_ns = time.time_ns()
    result = subprocess.run(
        cmd,
        cwd=project_root,
        capture_output=True,
        text=True,
    )
    output = (result.stdout or "") + (result.stderr or "")
    print(output, end="")
    if result.returncode != 0:
        return result.returncode

    missing_methods = adapter.journey_methods_executed(project_root, start_ns, output, expected_methods)
    if missing_methods:
        print(
            f"FAIL: {adapter.journey_runner_label(cmd)} exited 0 but did not execute registered journey "
            f"method(s): {', '.join(missing_methods)}",
            file=sys.stderr,
        )
        return 1
    return 0

if mode == "validate":
    valid, _ = validate_registry()
    sys.exit(0 if valid else 2)

elif mode == "check-coverage":
    valid, journeys = validate_registry()
    if not valid:
        sys.exit(2)
    check_coverage(journeys)
    sys.exit(0)

elif mode == "run-one":
    valid, journeys = validate_registry()
    if not valid:
        sys.exit(2)

    entry = next((j for j in journeys if j.get("id") == target_id), None)
    if not entry:
        print(f"FAIL: Journey ID '{target_id}' not found in registry.", file=sys.stderr)
        sys.exit(2)

    commands = adapter.journey_commands([entry])
    if len(commands) != 1:
        print(f"FAIL: Journey '{target_id}' maps to an ambiguous test runner.", file=sys.stderr)
        sys.exit(2)
    cmd, expected_methods = commands[0]

    print("======================================================")
    print(f"  Executing Critical Journey: {target_id}")
    print("======================================================")
    print(f"  Description: {entry.get('description')}")
    print(f"  Boundary:    {entry.get('boundary')}")
    print(f"  Selector:    {entry[SELECTOR]}")
    print(f"  Command:     {' '.join(cmd)}")
    print("======================================================")

    if dry_run:
        print("[DRY-RUN] Command would be executed successfully.")
        sys.exit(0)

    preflight()
    sys.exit(0 if run_journey_command(cmd, expected_methods) == 0 else 1)

elif mode in ("run-all", "run-affected"):
    valid, journeys = validate_registry()
    if not valid:
        sys.exit(2)

    if mode == "run-affected":
        import journey_impact

        platform = os.environ["HARNESS_PLATFORM"]
        app_base, common_base = os.environ["APP_BASE"], os.environ["COMMON_BASE"]
        if os.environ["FEATURE_DIR"]:
            try:
                app_base, common_base = journey_impact.slice_baselines(
                    os.environ["FEATURE_DIR"], os.environ["SLICE"], platform,
                )
            except (OSError, journey_impact.stage_progress.ProgressError) as error:
                print(f"FAIL: cannot read Verify Baseline receipts: {error}", file=sys.stderr)
                sys.exit(2)
        journeys, reasons = journey_impact.select(
            journeys, platform, project_root, Path(os.environ["HARNESS_COMMON_ROOT"]),
            app_base, common_base, registry_path,
        )
        print("Journey selection from changed files:")
        for reason in reasons:
            print(f"  {reason}")

    commands = adapter.journey_commands(journeys)

    print("======================================================")
    if mode == "run-all":
        print(f"  Executing ALL Critical Journeys ({len(journeys)} registered)")
    else:
        print(f"  Executing Selected Critical Journeys ({len(journeys)} selected)")
    print("======================================================")
    for j in journeys:
        print(f"    - {j['id']}: {j[SELECTOR]}")
    for cmd, _ in commands:
        print(f"  Command: {' '.join(cmd)}")
    print("======================================================")

    if dry_run:
        print("[DRY-RUN] Command would be executed successfully.")
        sys.exit(0)

    preflight()
    for cmd, expected_methods in commands:
        result = run_journey_command(cmd, expected_methods)
        if result != 0:
            sys.exit(1)
    sys.exit(0)

else:
    print(f"FAIL: Unknown mode '{mode}'", file=sys.stderr)
    sys.exit(2)
PYTHON_SCRIPT
