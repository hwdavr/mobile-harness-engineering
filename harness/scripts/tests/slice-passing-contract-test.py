#!/usr/bin/env python3
"""Contract test for check-slice-passing.py (the sliced-lane Strict Verification Gate).

Invariant: a slice may be set to `passing` only when its Implement, Test and Code Quality Fix exit
gates were all recorded on the app's current source and every evidence checker it owns exits 0. The
slice is built in any order, so a stale or missing exit-gate receipt, or any failing checker, is never a
pass, and every check runs so the output lists every failure. The evidence of slices that already
passed on the platform is checked again, because a later slice can add or move their tests.

The three evidence checkers are stubs that log their arguments, so the test needs no app or device.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(os.path.abspath(__file__)).parents[1]
WS = ".scratch/2026-12-04-demo"
CHECKERS = ("check-acceptance-test-traceability.sh", "check-platform-evidence.sh",
            "check-visual-evidence-contract.sh")
STUB = r'''#!/bin/sh
echo "$(basename "$0") $*" >> "$STUB_LOG"
case " $STUB_FAIL " in *" $(basename "$0") "*) for i in $(seq ${STUB_ROWS:-1}); do
  echo "FAIL: TC-US-1-0$i has no successful evidence"; done; exit 1;; esac
echo "PASS"
'''


class SlicePassingTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="slice-passing-")
        self.root = Path(self.temp.name).resolve()
        scripts = self.root / "harness/scripts"
        shutil.copytree(SCRIPTS / "lib", scripts / "lib")
        shutil.copytree(SCRIPTS.parent / "templates/summary-profiles", self.root / "harness/templates/summary-profiles")
        for name in ("check-slice-passing.py", "record-stage.py", "spec_change.py"):
            shutil.copy(SCRIPTS / name, scripts / name)
        for name in CHECKERS:
            (scripts / name).write_text(STUB)
        self.gate = scripts / "check-slice-passing.py"
        self.record_script = scripts / "record-stage.py"
        app = self.root / "android"
        app.mkdir()
        (app / "Main.kt").write_text("fun main() = Unit\n")
        subprocess.run(["git", "init", "-q", str(app)], check=True)
        self.ws = self.root / WS
        self.ws.mkdir(parents=True)
        self.features([False, True])
        self.log = self.root / "stub.log"
        self.env = {**os.environ, "STUB_LOG": str(self.log), "STUB_FAIL": ""}

    def tearDown(self):
        self.temp.cleanup()

    def features(self, visual, passing=()):
        rows = [{"id": f"US-{i + 1}", "status": "passing" if f"US-{i + 1}" in passing else "failing",
                 "requires_visual_verification": v} for i, v in enumerate(visual)]
        (self.ws / "feature_list.json").write_text(json.dumps({"features": rows}))

    def record(self, stage, slice_id="US-1"):
        r = subprocess.run([sys.executable, str(self.record_script), WS, "--stage", stage, "--platform", "android",
                        "--slice", slice_id, "--", "true"], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def record_test(self, slice_id="US-1"):
        """Record every exit gate (Implement, Test, Code Quality Fix) on the current source."""
        for stage in ("Implement", "Test", "Code Quality Fix"):
            self.record(stage, slice_id)

    def record_aggregate_test(self, slice_id="US-1"):
        path = self.ws / "evidence/stage-receipts.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as receipts:
            receipts.write(json.dumps({
                "time": "2099-01-01T00:00:00+00:00",
                "stage": "Test",
                "scope": slice_id,
                "platform": "",
                "status": "complete",
                "source": "record",
                "command": "",
                "evidence": "aggregate-test-results.md",
                "note": "aggregate receipt after platform runs",
                "commit": "",
            }) + "\n")

    def check(self, slice_id="US-1", **env):
        r = subprocess.run([sys.executable, str(self.gate), "--platform", "android", WS, slice_id],
                           cwd=self.root, text=True, capture_output=True, env={**self.env, **env})
        calls = self.log.read_text().splitlines() if self.log.is_file() else []
        self.log.unlink(missing_ok=True)
        self.traceability = next((c for c in calls if c.startswith(CHECKERS[0])), "")
        return r.returncode, r.stdout + r.stderr, [c.split()[0] for c in calls]

    def test_fresh_test_and_passing_checkers_pass(self):
        self.record_test()
        code, out, calls = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("PASS: US-1 (android) may be set to passing", out)
        self.assertEqual(calls, list(CHECKERS[:2]), "visual review runs only for its owner slice")

    def test_later_aggregate_receipt_does_not_replace_platform_test(self):
        self.record_test()
        self.record_aggregate_test()
        code, out, calls = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("PASS: US-1 (android) may be set to passing", out)
        self.assertEqual(calls, list(CHECKERS[:2]))

    def test_visual_owner_runs_the_conformance_check(self):
        self.record_test("US-2")
        code, out, calls = self.check("US-2")
        self.assertEqual(code, 0, out)
        self.assertEqual(calls, list(CHECKERS))

    def test_source_change_after_test_is_not_a_pass(self):
        self.record_test()
        (self.root / "android/Main.kt").write_text("fun main() = println()\n")
        code, out, calls = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("android source changed since Test was recorded", out)
        self.assertEqual(calls, list(CHECKERS[:2]), "the other checks still run and report")

    def test_source_change_after_code_quality_is_not_a_pass(self):
        self.record_test()
        (self.root / "android/Main.kt").write_text("fun main() = println()\n")
        self.record("Implement")
        self.record("Test")
        code, out, _ = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("android source changed since Code Quality Fix was recorded", out)
        self.assertNotIn("since Test was recorded", out)

    def test_tests_first_then_gates_in_order_passes(self):
        # Build order is free: a Test receipt recorded before any code change is stale, and the
        # final exit gates re-recorded on the finished source pass.
        self.record("Test")
        (self.root / "android/Main.kt").write_text("fun main() = println()\n")
        self.record_test()
        code, out, _ = self.check()
        self.assertEqual(code, 0, out)

    def test_missing_implement_gate_is_not_a_pass(self):
        self.record("Test")
        self.record("Code Quality Fix")
        code, out, _ = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("no complete Implement receipt for US-1 (android)", out)

    def test_missing_test_receipt_is_not_a_pass(self):
        self.record_aggregate_test()  # a platformless Test does not satisfy Android
        code, out, _ = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("no complete Test receipt for US-1 (android)", out)

    def test_failing_checker_is_reported_and_blocks(self):
        self.record_test()
        code, out, _ = self.check(STUB_FAIL="check-acceptance-test-traceability.sh check-platform-evidence.sh")
        self.assertEqual(code, 1, out)
        self.assertIn("check-acceptance-test-traceability.sh --platform android", out)
        self.assertIn("check-platform-evidence.sh --platform android", out)
        self.assertIn("TC-US-1-01 has no successful evidence", out)
        self.assertEqual(out.count("→ exit 1"), 2, "every failing checker is listed")
        _, out, _ = self.check(STUB_FAIL=CHECKERS[0], STUB_ROWS="40")
        self.assertEqual(out.count("has no successful evidence"), 40, "every missing row is listed")

    def test_slices_that_already_passed_are_checked_again(self):
        self.features([False, False, True], passing=("US-1", "US-2"))
        for slice_id in ("US-1", "US-2", "US-3"):
            self.record_test(slice_id)
        code, out, calls = self.check("US-3")
        self.assertEqual((code, calls), (0, list(CHECKERS)), out)
        self.assertTrue(self.traceability.endswith("--evaluate US-3 US-1 US-2"), self.traceability)
        code, out, _ = self.check("US-3", STUB_FAIL=CHECKERS[0])
        self.assertEqual(code, 1, "missing evidence of an earlier slice blocks the later one")

    def test_only_slices_that_passed_on_this_platform_are_checked_again(self):
        # US-1 is still open and US-2 has no tests on this platform.
        self.features([False, False, True], passing=("US-2",))
        self.record_test("US-1")
        self.record_test("US-3")
        code, out, _ = self.check("US-3")
        self.assertEqual(code, 0, out)
        self.assertTrue(self.traceability.endswith("--evaluate US-3"), self.traceability)

    def test_unknown_slice_is_a_usage_error(self):
        code, out, calls = self.check("US-9")
        self.assertEqual((code, calls), (2, []), out)
        self.assertIn("no slice US-9", out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
