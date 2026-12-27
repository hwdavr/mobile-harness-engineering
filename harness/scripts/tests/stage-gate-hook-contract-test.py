#!/usr/bin/env python3
"""Contract test for the harness-run stage gates (lib/stage_gates.py, run-stage-gate.py, and the
post-shell hook in claude_hooks.py).

Invariant: Code Quality Fix and Verify Baseline are recorded complete only after every gate command
exits 0 on the current app source, or — for Verify Baseline — when the app source is byte-identical
to the source a complete Test and Code Quality Fix already proved. A gate runs only when the stage
before it is recorded, never twice on unchanged source, and a failing or missing command is never a
pass. In the sliced lane, Implement stays complete only when the build, lint, source rules, and
new-clone check passed, so those findings are fixed before any device test. A change to a release file
since the slice's baseline adds the release settings check to both exit gates. Code Quality Fix always scans for
secrets, and checks the shipped packages when a dependency file changed.

The fixture app is a git checkout with stub `gradlew`, `check-full-source-rules.sh`, and
`check-coverage.sh` scripts that
log their arguments, so the test needs no JDK, Gradle, or Xcode.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(os.path.abspath(__file__)).parents[1]
sys.path.insert(0, str(SCRIPTS / "lib"))
import stage_gates  # noqa: E402

HOOK = SCRIPTS / "claude_hooks.py"
RECORD = SCRIPTS / "record-stage.py"
GATE = SCRIPTS / "run-stage-gate.py"
WS = ".scratch/2026-12-03-demo"
CODE_QUALITY_CALLS = ["gradlew ktlintCheck detekt lintDebug", "check-full-source-rules.sh ",
                      "gradlew koverLog :app:koverXmlReportDebug",
                      "check-coverage.sh app/build/reports/kover/reportDebug.xml", "check-secrets.py "]

IMPLEMENT_CALLS = ["gradlew ktlintCheck detekt lintDebug", "check-full-source-rules.sh ", "gradlew assembleDebug"]

STUB = r'''#!/bin/sh
echo "$(basename "$0") $*" >> "$STUB_LOG"
for arg in "$(basename "$0")" "$@"; do
  case " $STUB_FAIL " in *" $arg "*) echo "e: $arg failed: Unused import at Foo.kt:3"; exit 1;; esac
done
echo "BUILD SUCCESSFUL"
'''


class StageGateEnvironmentTest(unittest.TestCase):
    def test_app_gate_process_receives_common_harness_root(self):
        common_root = Path(tempfile.mkdtemp(prefix="stage-gate-common-root-")).resolve()
        try:
            with patch.dict(os.environ, {"HARNESS_COMMON_ROOT": ""}):
                for platform in ("android", "ios"):
                    with self.subTest(platform=platform):
                        self.assertEqual(stage_gates.gate_env(platform, common_root)["HARNESS_COMMON_ROOT"],
                                         str(common_root))
        finally:
            common_root.rmdir()


class StageGateHookTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="stage-gate-")
        self.root = Path(self.temp.name).resolve()
        self.log = self.root / "stub.log"
        app = self.root / "android"
        (app / "harness/scripts").mkdir(parents=True)
        for stub in (app / "gradlew", app / "harness/scripts/check-full-source-rules.sh",
                     app / "harness/scripts/check-coverage.sh"):
            stub.write_text(STUB)
            stub.chmod(0o755)
        (app / "Main.kt").write_text("fun main() = Unit\n")
        self.python_stub("check-secrets.py")
        subprocess.run(["git", "init", "-q", str(app)], check=True)
        self.ws = self.root / WS
        self.ws.mkdir(parents=True)
        self.slices(["US-1", "US-2"])
        self.env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "STUB_LOG": str(self.log), "STUB_FAIL": ""}
        self.env.pop("JAVA_HOME", None)

    def tearDown(self):
        self.temp.cleanup()

    def python_stub(self, name):
        """A common check that logs its call and fails when STUB_FAIL names it."""
        stub = self.root / "harness/scripts" / name
        stub.parent.mkdir(parents=True, exist_ok=True)
        stub.write_text("import os, sys\n"
                        f"open(os.environ['STUB_LOG'], 'a').write('{name} ' + ' '.join(sys.argv[1:]) + '\\n')\n"
                        f"sys.exit('{name}' in os.environ['STUB_FAIL'].split())\n")

    def slices(self, ids):
        (self.ws / "feature_list.json").write_text(json.dumps({"features": [{"id": i, "status": "failing"} for i in ids]}))

    def record(self, stage, scope="US-1", **env):
        cmd = [sys.executable, str(RECORD), WS, "--stage", stage, "--platform", "android"]
        cmd += ["--slice", scope] if scope else []
        subprocess.run(cmd + ["--", "true"], cwd=self.root, check=True, capture_output=True)
        return self.hook(" ".join(cmd[1:]) + " -- true", **env)

    def hook(self, command, **env):
        event = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.root)}
        r = subprocess.run([sys.executable, str(HOOK), "post-shell"], input=json.dumps(event), text=True,
                           capture_output=True, env={**self.env, **env})
        return r.returncode, r.stdout + r.stderr

    def calls(self):
        calls = self.log.read_text().splitlines() if self.log.is_file() else []
        self.log.unlink(missing_ok=True)
        return calls

    def receipts(self, stage):
        lines = (self.ws / "evidence/stage-receipts.jsonl").read_text().splitlines()
        return [r for r in map(json.loads, lines) if r["stage"] == stage]

    def test_code_quality_runs_once_after_test_and_again_only_when_source_changes(self):
        code, out = self.record("Test")
        self.assertEqual(code, 0, out)
        self.assertIn("Code Quality Fix [US-1] (android): PASS", out)
        self.assertEqual(self.calls(), CODE_QUALITY_CALLS)
        receipt = self.receipts("Code Quality Fix")[-1]
        self.assertEqual((receipt["status"], receipt["scope"], receipt["platform"]), ("complete", "US-1", "android"))
        self.assertEqual(receipt["source_sha256"], self.receipts("Test")[-1]["source_sha256"])

        code, out = self.record("Test")  # re-recorded, same source: already proven
        self.assertEqual((code, self.calls()), (0, []), out)

        (self.root / "android/Main.kt").write_text("fun main() = println()\n")
        code, out = self.record("Test")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.calls(), CODE_QUALITY_CALLS, "a source change after the last pass must rerun the gate")

    def test_coverage_below_threshold_fails_code_quality(self):
        code, out = self.record("Test", STUB_FAIL="check-coverage.sh")
        self.assertEqual(code, 2, out)
        self.assertIn("Code Quality Fix [US-1] (android): FAIL, not recorded", out)
        self.assertIn("check-coverage.sh app/build/reports/kover/reportDebug.xml → exit 1", out)
        self.assertEqual(self.receipts("Code Quality Fix"), [], "lint passing alone must not record the stage")

    def test_failing_code_quality_feeds_findings_back_and_records_nothing(self):
        code, out = self.record("Test", STUB_FAIL="lintDebug")
        self.assertEqual(code, 2, out)
        self.assertIn("Code Quality Fix [US-1] (android): FAIL, not recorded", out)
        self.assertIn("Unused import at Foo.kt:3", out)
        self.assertIn("run-stage-gate.py", out)
        self.assertEqual(self.receipts("Code Quality Fix"), [])
        self.calls()
        code, out = subprocess.run([sys.executable, str(GATE), WS, "--stage", "Code Quality Fix", "--platform",
                                    "android", "--slice", "US-1"], cwd=self.root, env=self.env, text=True,
                                   capture_output=True).returncode, ""
        self.assertEqual(code, 0, "the one-call rerun records the stage once the findings are fixed")
        self.assertEqual(self.receipts("Code Quality Fix")[-1]["status"], "complete")

    def test_missing_command_is_not_a_pass(self):
        (self.root / "android/gradlew").unlink()
        code, out = self.record("Test")
        self.assertEqual(code, 2, out)
        self.assertIn("exit 127", out)
        self.assertEqual(self.receipts("Code Quality Fix"), [])

    def test_other_stages_and_commands_trigger_nothing(self):
        code, out = self.record("Orient")
        self.assertEqual((code, self.calls()), (0, []), out)
        self.assertEqual(self.hook(f"ls {WS}"), (0, ""))

    def test_read_only_command_naming_a_gate_script_runs_no_gates(self):
        # A Code Quality gate is due: the source changed after the last green run, so a triggered hook would run it.
        self.record("Test")
        self.calls()
        recorded = len(self.receipts("Code Quality Fix"))
        (self.root / "android/Main.kt").write_text("fun main() = println()\n")
        for command in ("grep -n 'check-stage-artifacts.sh' harness/scripts/x.sh",
                        "sed -n 1,5p harness/scripts/check-stage-artifacts.sh",
                        "cat record-stage.py | head -3"):
            self.assertEqual(self.hook(command), (0, ""), command)
        self.assertEqual(self.calls(), [], "read-only commands must not run stage gates")
        self.assertEqual(len(self.receipts("Code Quality Fix")), recorded, "no gate receipt may be written")

    def test_baseline_is_reused_when_source_matches_the_last_green_run(self):
        self.record("Test")
        self.calls()
        code, out = self.record("Setup", scope="US-2")
        self.assertEqual(code, 0, out)
        self.assertIn("Verify Baseline [US-2] (android): PASS, reused: source unchanged since", out)
        self.assertEqual(self.calls(), [], "reuse must not rebuild")
        self.assertEqual(self.receipts("Verify Baseline")[-1]["evidence"], "evidence/stage-receipts.jsonl")

    def test_baseline_runs_when_source_changed_and_blocks_on_failure(self):
        self.record("Test")
        self.calls()
        (self.root / "android/Other.kt").write_text("val x = 1\n")  # untracked files count too
        code, out = self.record("Setup", scope="US-2", STUB_FAIL="testDebugUnitTest")
        self.assertEqual(code, 2, out)
        self.assertEqual(self.calls(), ["check-full-source-rules.sh ", "gradlew assembleDebug testDebugUnitTest"])
        self.assertIn("Verify Baseline [US-2] (android): BLOCKED", out)
        self.assertEqual(self.receipts("Verify Baseline")[-1]["status"], "blocked")
        code, out = self.record("Setup", scope="US-2")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.receipts("Verify Baseline")[-1]["status"], "complete")

    def test_first_slice_baseline_runs_the_suite(self):
        code, out = self.record("Setup")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.calls(), ["check-full-source-rules.sh ", "gradlew assembleDebug testDebugUnitTest"])

    def test_bug_fix_runs_code_quality_after_testing_not_ui_verification(self):
        (self.ws / "feature_list.json").unlink()
        (self.ws / "summary.md").write_text("# Change Summary\n\n**Type**: bugfix\n")
        code, out = self.record("UI Verification", scope=None)
        self.assertEqual((code, self.calls()), (0, []), out)
        code, out = self.record("Testing", scope=None)
        self.assertEqual(code, 0, out)
        self.assertIn("Code Quality Fix (android): PASS", out)
        self.assertEqual(self.calls(), CODE_QUALITY_CALLS)

    # --- Implement: quality checks before device tests ---

    def implement_fixture(self):
        """An app commit for the clone baseline, a stub clone check, and a stub jscpd on PATH."""
        app = self.root / "android"
        git = ["git", "-C", str(app), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-qm", "base"], check=True)
        base = subprocess.run([*git, "rev-parse", "--short", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        clones = self.root / "harness/scripts/lib/duplication.py"
        clones.parent.mkdir(parents=True, exist_ok=True)
        clones.write_text("import os, sys\n"
                          "open(os.environ['STUB_LOG'], 'a').write('duplication.py ' + ' '.join(sys.argv[1:]) + '\\n')\n"
                          "sys.exit(1 if 'clones' in os.environ['STUB_FAIL'] else 0)\n")
        tools = self.root / "bin"
        tools.mkdir()
        (tools / "jscpd").write_text("#!/bin/sh\n")
        (tools / "jscpd").chmod(0o755)
        self.env["PATH"] = f"{tools}{os.pathsep}{self.env['PATH']}"
        self.record("Setup")  # Verify Baseline records the base app commit
        self.calls()
        return f"duplication.py --platform android --new-since {base}"

    def implement(self, *args, **env):
        r = subprocess.run([sys.executable, str(GATE), WS, "--stage", "Implement", "--platform", "android",
                            "--slice", "US-1", *args], cwd=self.root, env={**self.env, **env}, text=True, capture_output=True)
        return r.returncode, r.stdout + r.stderr

    def test_implement_gate_checks_quality_and_clones_then_records(self):
        clone_call = self.implement_fixture()
        code, out = self.implement()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.calls(), [*IMPLEMENT_CALLS, clone_call])
        self.assertEqual(self.receipts("Implement")[-1]["status"], "complete")

    def test_implement_gate_blocks_on_lint_or_new_clones(self):
        self.implement_fixture()
        for failure in ("lintDebug", "clones"):
            with self.subTest(failure):
                code, out = self.implement(STUB_FAIL=failure)
                self.assertEqual(code, 1, out)
                self.assertIn("Implement [US-1] (android): BLOCKED", out)
                self.assertEqual(self.receipts("Implement")[-1]["status"], "blocked")

    def test_implement_recorded_with_only_a_build_still_runs_the_gate(self):
        clone_call = self.implement_fixture()
        code, out = self.record("Implement", STUB_FAIL="clones")
        self.assertEqual(code, 2, out)
        self.assertEqual(self.receipts("Implement")[-1]["status"], "blocked", "the hand-made receipt must not stand")
        self.calls()
        code, out = self.record("Implement")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.calls(), [*IMPLEMENT_CALLS, clone_call])
        self.assertTrue(self.receipts("Implement")[-1]["note"].startswith("run by harness"))
        code, out = self.record("Implement")  # same source, already proven by the harness
        self.assertEqual((code, self.calls()), (0, []), out)

    def test_implement_check_without_receipt_for_new_test_code(self):
        self.implement_fixture()
        before = (self.ws / "evidence/stage-receipts.jsonl").read_text()
        self.assertEqual(self.implement("--no-record")[0], 0)
        code, out = self.implement("--no-record", STUB_FAIL="ktlintCheck")
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL, not recorded", out)
        self.assertEqual((self.ws / "evidence/stage-receipts.jsonl").read_text(), before)

    def test_release_settings_are_checked_only_when_a_release_file_changed(self):
        clone_call = self.implement_fixture()
        self.python_stub("check-release-config.py")
        release_call = "check-release-config.py --platform android"
        app = self.root / "android"
        (app / "Main.kt").write_text("fun main() = println()\n")
        self.assertEqual(self.implement()[0], 0)
        self.assertEqual(self.calls(), [*IMPLEMENT_CALLS, clone_call])

        manifest = app / "app/src/main/AndroidManifest.xml"
        manifest.parent.mkdir(parents=True)
        manifest.write_text("<manifest />")  # new and untracked
        code, out = self.implement(STUB_FAIL="check-release-config.py")
        self.assertEqual(code, 1, out)
        self.assertEqual(self.receipts("Implement")[-1]["status"], "blocked", "a changed setting blocks before device tests")
        self.calls()
        subprocess.run(["git", "-C", str(app), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(app), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                        "-c", "commit.gpgsign=false", "commit", "-qm", "slice"], check=True)
        self.assertEqual(self.implement()[0], 0)
        self.assertEqual(self.calls(), [*IMPLEMENT_CALLS, clone_call, release_call], "a committed change still counts")
        self.assertEqual(self.record("Test")[0], 0)
        self.assertEqual(self.calls(), [*CODE_QUALITY_CALLS, release_call])

    def test_shipped_packages_are_checked_only_when_a_dependency_file_changed(self):
        self.implement_fixture()
        for name in ("check-release-config.py", "check-dependencies.py"):
            self.python_stub(name)
        call = "check-dependencies.py --platform android"
        app = self.root / "android"
        manifest = app / "app/src/main/AndroidManifest.xml"
        manifest.parent.mkdir(parents=True)
        manifest.write_text("<manifest />")  # a release file, not a dependency file
        self.assertEqual(self.record("Test")[0], 0)
        self.assertNotIn(call, self.calls())
        (app / "app/build.gradle.kts").write_text("dependencies { }\n")
        code, out = self.record("Test", STUB_FAIL="check-dependencies.py")
        self.assertEqual(code, 2, out)
        self.assertIn(call, self.calls())

    def test_a_secret_fails_code_quality(self):
        code, out = self.record("Test", STUB_FAIL="check-secrets.py")
        self.assertEqual(code, 2, out)
        self.assertEqual(self.receipts("Code Quality Fix"), [])

    def test_implement_passes_approved_clone_exceptions(self):
        clone_call = self.implement_fixture()
        code, out = self.implement("--jscpd-exceptions", f"{WS}/evidence/exceptions.json")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.calls()[-1], f"{clone_call} --exceptions ../{WS}/evidence/exceptions.json")

    def test_implement_without_jscpd_records_the_check_as_missing(self):
        self.implement_fixture()
        with patch.object(stage_gates.shutil, "which", return_value=None), patch.dict(os.environ, self.env):
            result = stage_gates.run_gate(self.ws, "Implement", "US-1", "android")
        self.assertEqual(result.status, "complete")
        self.assertIn("jscpd gate: missing (not run)", result.line())
        self.assertIn("jscpd gate: missing (not run)", self.receipts("Implement")[-1]["note"])

    def test_implement_without_a_baseline_commit_fails(self):
        self.implement_fixture()
        (self.ws / "evidence/stage-receipts.jsonl").unlink()
        code, out = self.implement()
        self.assertEqual(code, 1, out)
        self.assertIn("needs a Verify Baseline receipt", out)


class InvokesStageGateTest(unittest.TestCase):
    """Parser cases for the post-shell trigger: only a command that runs a gate script triggers it."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("claude_hooks", HOOK)
        cls.hooks = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.hooks)

    def test_commands_that_run_a_gate_script_trigger(self):
        for command in ("python3 harness/scripts/record-stage.py .scratch/x --stage Test",
                        f"{RECORD} {WS} --stage Test -- true",
                        'bash harness/scripts/check-stage-artifacts.sh --platform ios bug-fixing testing "$FEATURE_DIR"',
                        "cd harness/scripts && python3 record-stage.py .scratch/x",
                        "timeout 600 bash check-stage-artifacts.sh --platform android bug-fixing analyze"):
            self.assertTrue(self.hooks.invokes_stage_gate(command), command)

    def test_commands_that_only_name_a_gate_script_do_not_trigger(self):
        for command in ("grep -n 'check-stage-artifacts.sh' x.sh", "sed -n 1,5p record-stage.py",
                        "cat x | grep record-stage.py", "echo record-stage.py", "git log --grep=record-stage.py",
                        "python3 harness/scripts/run-stage-gate.py .scratch/x --stage Test",
                        "python3 harness/scripts/record-stage.py --help",
                        "bash harness/scripts/check-stage-artifacts.sh -h",
                        "python3 harness/scripts/record-stage.py .scratch/x --status",
                        "python3 harness/scripts/record-stage.py .scratch/x --render",
                        "python3 harness/scripts/record-stage.py .scratch/x --check --require-complete"):
            self.assertFalse(self.hooks.invokes_stage_gate(command), command)


if __name__ == "__main__":
    unittest.main(verbosity=1)
