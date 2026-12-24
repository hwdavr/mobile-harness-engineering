#!/usr/bin/env python3
"""iOS quality gate uses the explicit destination and conditional dependency exclusion.

Invariant: the coverage run measures the unit-test target only (check-coverage.sh excludes views, design
system, previews and UI-test support, so UI tests add no measured coverage); it never runs the UI-test
target, whose full run exceeds the gate timeout. UI-test runs may opt in to parallel simulators."""
import json
import os
import subprocess
import sys
from pathlib import Path

lib = Path(os.path.abspath(__file__)).parents[1] / "lib"
simulator = json.loads((lib.parents[2] / "ios/harness/app.json").read_text(encoding="utf-8"))["simulator"]
program = """
import sys
sys.path.insert(0, sys.argv[1])
import harness_platform
import stage_gates
excluded = [arg for name in harness_platform.load('ios').COVERAGE_OPTIONAL_EXCLUDED_TARGETS
            for arg in ('--exclude-target-if-present', name)]
commands = stage_gates.gate_commands('ios', stage_gates.CODE_QUALITY)
assert commands[2][:2] == ['python3', 'harness/scripts/check-test-simulator.py'] and commands[2][2] == sys.argv[2]
assert commands[4][commands[4].index('-destination') + 1] == sys.argv[2]
assert [arg for arg in commands[5] if arg in excluded] == excluded, 'conditional exclusions come from app.json'
assert '-only-testing:NotesTakingAppiOSTests' in commands[4], 'coverage run must select the unit target only'
assert not any('UITests' in arg for arg in commands[4]), 'coverage run must not run the UI-test target'
"""
for destination in (None, "platform=iOS Simulator,id=portable-test-id"):
    env = dict(os.environ)
    env.pop("HARNESS_IOS_DESTINATION", None)
    if destination is not None:
        env["HARNESS_IOS_DESTINATION"] = destination
    expected = destination or f"platform=iOS Simulator,name={simulator}"
    subprocess.run([sys.executable, "-c", program, str(lib), expected], env=env, check=True)
print("PASS: default and overridden iOS destinations and conditional coverage target are wired to the gate, after the simulator size check")

adapter_program = """
import os, sys
sys.path.insert(0, sys.argv[1])
import harness_platform
adapter = harness_platform.load('ios')
entries = [{adapter.JOURNEY_SELECTOR_KEY: 'NotesTakingAppiOSUITests/A', 'test_method': 'testA'}]
command = adapter.journey_commands(entries)[0][0]
parallel = [arg for arg in command if 'parallel-testing' in arg]
expected = sys.argv[2:]
assert parallel == expected, (parallel, expected)
"""
base = dict(os.environ)
base.pop("HARNESS_IOS_PARALLEL_WORKERS", None)
subprocess.run([sys.executable, "-c", adapter_program, str(lib)], env=base, check=True)
workers = dict(base, HARNESS_IOS_PARALLEL_WORKERS="3")
subprocess.run([sys.executable, "-c", adapter_program, str(lib), "-parallel-testing-enabled",
                "-parallel-testing-worker-count"], env=workers, check=True)
print("PASS: iOS journey runs are serial by default and opt in to parallel simulators with HARNESS_IOS_PARALLEL_WORKERS")
