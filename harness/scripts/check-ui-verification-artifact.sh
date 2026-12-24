#!/usr/bin/env bash
# Validates the shape of a workspace's ui_verification.json conformance review.
# Cross-checks against UI_contract.md and the tests (found by state: tags; older workspaces: the
# planned UI State Verification table) live in check-ui-contract.py --report.
# A shared Android and iOS change keys one report by platform (lib/ui_report.py); pass the platform
# to check (default: $HARNESS_PLATFORM).
# Usage: bash harness/scripts/check-ui-verification-artifact.sh <workspace> [report-file-name] [platform]
set -euo pipefail

WORKSPACE="${1:-}"
[ -n "$WORKSPACE" ] || { echo "Usage: $0 <workspace>" >&2; exit 2; }
REPORT="$WORKSPACE/${2:-ui_verification.json}"
REPORT_PLATFORM="${3:-${HARNESS_PLATFORM:-}}"
LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib"

python3 - "$REPORT" "$REPORT_PLATFORM" "$LIB_DIR" <<'PY'
import hashlib, json, re, sys
from pathlib import Path

path = Path(sys.argv[1])
sys.path.insert(0, sys.argv[3])
import ui_report  # noqa: E402
import test_tags  # noqa: E402

def fail(message):
    print(f"FAIL: {path}: {message}", file=sys.stderr)
    sys.exit(1)

if not path.is_file():
    fail("missing conformance review report")
try:
    data = ui_report.load(path, sys.argv[2] or None)
except json.JSONDecodeError as error:
    fail(f"invalid JSON: {error}")
except ui_report.ReportError as error:
    fail(str(error))
if not isinstance(data, dict):
    fail("report must be a JSON object")

retired = sorted({"visual_target", "runtime_evidence", "evidence_contract", "design_anchors_schema",
                  "runtime_evidence_schema", "normalization", "region_decomposition"} & set(data))
if retired:
    fail(f"retired pixel-comparison fields present: {', '.join(retired)}; use the conformance review template")
if not isinstance(data.get("version"), int):
    fail("version must be an integer")
capture = data.get("capture")
if not isinstance(capture, dict) or any(not capture.get(key) for key in ("renderer", "density", "theme", "locale")):
    fail("capture must declare renderer, density, theme, and locale")
checks = data.get("build_and_static_checks")
if not isinstance(checks, dict) or not checks or any(value != "PASS" for value in checks.values()):
    fail("every build_and_static_checks entry must be PASS")

results = data.get("state_results")
if not isinstance(results, list) or not results:
    fail("state_results must be a non-empty array")
# A tagged workspace names no tests: the gate finds them by tag, and the approval records the image it saw.
tagged = test_tags.tagged_mode(path.parent)
named = () if tagged else ("review_capture_test", "structural_check", "structural_result")
required = ("screen", "state_id", "design_image", "review_capture", *named,
            "reused_components", "review_decision", "approved_by", "approved_on", "result",
            *(("capture_sha256",) if tagged else ()))
for index, item in enumerate(results):
    if not isinstance(item, dict):
        fail(f"state_results[{index}] must be an object")
    missing = [key for key in required if key not in item]
    if missing:
        fail(f"state_results[{index}] is missing {', '.join(missing)}")
    label = item.get("state_id", index)
    if "pixel_parity" in item or "comparison" in item:
        fail(f"state {label} uses retired pixel-comparison fields")
    if any(isinstance(item[key], str) and ("<" in item[key] or ">" in item[key]) for key in required):
        fail(f"state {label} still contains template placeholders")
    if not isinstance(item["reused_components"], list):
        fail(f"state {label} reused_components must be an array")
    if item["review_decision"] not in ("approved", "changes-requested"):
        fail(f"state {label} review_decision must be approved or changes-requested")
    passing = item["review_decision"] == "approved" and (tagged or item["structural_result"] == "PASS")
    if tagged and item["review_decision"] == "approved":
        image = path.parent / str(item["review_capture"])
        if not image.is_file() or hashlib.sha256(image.read_bytes()).hexdigest() != item["capture_sha256"]:
            fail(f"state {label} capture_sha256 does not match its capture: the image is not the approved one")
    if item["result"] == "PASS" and not passing:
        fail(f"state {label} cannot PASS without an approved review and a passing structural check")
    if item["result"] != "PASS":
        fail(f"state {label} has not passed the conformance review (result {item['result']})")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(item["approved_on"])):
        fail(f"state {label} approved_on must be YYYY-MM-DD")
label = f" ({sys.argv[2]})" if "platforms" in json.loads(path.read_text(encoding="utf-8")) else ""
print(f"PASS: {path}{label} records an approved conformance review for {len(results)} state(s).")
PY
