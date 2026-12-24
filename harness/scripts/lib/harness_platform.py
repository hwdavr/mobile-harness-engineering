#!/usr/bin/env python3
"""Load an app's platform adapter for the common workflow gates.

The common gates (stage artifacts, quick change, traceability, journeys, UI contract, platform
evidence) are platform-neutral. Platform facts — source and test paths, test-runner commands,
source checkers — live in each app's ``<app>/harness/platform_adapter.py``. A gate selects the app
with ``--platform <android|ios>``; nested gates inherit it through ``HARNESS_PLATFORM``.

The adapter is always loaded from the real app checkout, even when ``HARNESS_PROJECT_ROOT``
points a gate at a fixture project.

CLI (for bash gates):
    harness_platform.py <platform> app-root
    harness_platform.py <platform> get <NAME>             print a constant (lists one item per line)
    harness_platform.py <platform> call <function> ARG...  a bool sets the exit status; a `*_error` function's
                                                   message is printed to stderr with exit 1 (None
                                                   exits 0); any other value is printed
"""

import importlib.util
import os
import sys
from pathlib import Path

COMMON_ROOT = Path(os.path.abspath(__file__)).parents[3].resolve()
PLATFORMS = ("android", "ios")

# Every adapter must define these; a missing one fails loudly instead of skipping a check.
REQUIRED = (
    "NAME", "LANGUAGE", "SOURCE_CHECKER", "UI_COMPARISON_SCRIPT", "MAIN_SOURCE_DIR",
    "ASSET_ROOTS", "ASSET_URL_PREFIX", "asset_candidates", "DESTINATIONS_FILE", "JOURNEY_AREAS",
    # acceptance-test traceability (sliced lane, and single-change plans: bug fix, API update)
    "ACCEPTANCE_TARGET_EXAMPLE", "acceptance_target_error", "acceptance_command_error",
    "acceptance_evidence_matches", "test_method_source_error", "test_method_source",
    "SINGLE_LANE_RENDERED_OUTPUT", "single_lane_target", "single_lane_command_error",
    "single_lane_method_body", "single_lane_evidence_scoped", "single_lane_result_error",
    # stage artifacts
    "IME_PRODUCTION_ENTRY", "reproduction_file_error",
    # platform evidence and journeys
    "REAL_BOUNDARY_TEST_FILE_PATTERN", "real_boundary_rules", "REAL_BOUNDARY_EVIDENCE_PATTERN",
    "real_boundary_test_file_error", "journey_test_file_error",
    "JOURNEY_SELECTOR_KEY", "JOURNEY_TEST_SUFFIX", "journey_registry_entry_errors",
    "journey_destinations", "journey_commands", "journey_methods_executed", "journey_runner_label",
    # quick change and UI contract
    "QUICK_CHANGE", "UI_CONTRACT",
    # tests found by the tags in their comments (lib/test_tags.py)
    "TEST_TAGS",
    # diff detectors for the rule registry's triggers (lib/rule_triggers.py)
    "RULE_TRIGGERS",
    # API calls and DTOs compared with sharedContracts/openapi.yaml (check-api-contract.py)
    "api_client_model",
)


def app_root(platform):
    return COMMON_ROOT / platform


def _check_platform(platform):
    if platform not in PLATFORMS:
        raise SystemExit(f"FAIL: --platform must be one of {', '.join(PLATFORMS)} (got '{platform}')")


_LOADED = {}


def load(platform):
    """Import <app>/harness/platform_adapter.py, with the app's harness/scripts on sys.path."""
    _check_platform(platform)
    if platform in _LOADED:
        return _LOADED[platform]
    root = app_root(platform)
    path = root / "harness" / "platform_adapter.py"
    if not path.is_file():
        raise SystemExit(f"FAIL: {path} not found; check out the {platform} app inside {COMMON_ROOT}")
    scripts = str(root / "harness" / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    spec = importlib.util.spec_from_file_location(f"platform_adapter_{platform}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    missing = [name for name in REQUIRED if not hasattr(module, name)]
    if missing:
        raise SystemExit(f"FAIL: {path} is missing {', '.join(missing)}")
    module.APP_ROOT = root
    module.APP_SCRIPTS = root / "harness" / "scripts"
    module.COMMON_ROOT = COMMON_ROOT
    _LOADED[platform] = module
    return module


def pop_platform(argv):
    """Remove `--platform <name>` from argv (any position); fall back to $HARNESS_PLATFORM.

    Exports HARNESS_PLATFORM so nested gates inherit the selection.
    """
    platform = None
    rest = []
    items = list(argv)
    while items:
        item = items.pop(0)
        if item == "--platform":
            if not items:
                raise SystemExit("FAIL: --platform needs a value (android or ios)")
            platform = items.pop(0)
        elif item.startswith("--platform="):
            platform = item.split("=", 1)[1]
        else:
            rest.append(item)
    platform = platform or os.environ.get("HARNESS_PLATFORM", "")
    if not platform:
        raise SystemExit("FAIL: pass --platform <android|ios> (or export HARNESS_PLATFORM)")
    _check_platform(platform)
    os.environ["HARNESS_PLATFORM"] = platform
    return platform, rest


def _print(value):
    if isinstance(value, (list, tuple)):
        for item in value:
            print(item)
    elif value is not None:
        print(value)


def main(argv):
    if len(argv) < 2:
        raise SystemExit(__doc__)
    platform, action, args = argv[0], argv[1], argv[2:]
    if action == "app-root":
        _check_platform(platform)
        print(app_root(platform))
        return 0
    adapter = load(platform)
    if action == "get" and len(args) == 1:
        _print(getattr(adapter, args[0]))
        return 0
    if action == "call" and args:
        name = args[0]
        result = getattr(adapter, name)(*args[1:])
        if isinstance(result, bool):
            return 0 if result else 1
        if name.endswith("_error"):
            # *_error checks return a failure message, or None when the check passes.
            if result:
                print(f"FAIL: {result}", file=sys.stderr)
                return 1
            return 0
        _print(result)
        return 0
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
