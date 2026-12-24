#!/usr/bin/env python3
"""Contract tests for optional providers, without network or installed Graphify."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch


SCRIPTS = Path(os.path.abspath(__file__)).parents[1]
sys.path.insert(0, str(SCRIPTS / "lib"))
import duplication

class OptionalToolsTests(unittest.TestCase):
    def _stage_gate(self):
        spec = importlib.util.spec_from_file_location("run_stage_gate", SCRIPTS / "run-stage-gate.py")
        gate = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gate)
        return gate

    def test_quality_stage_only_scans_duplicates_when_requested(self):
        gate = self._stage_gate()
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), \
                patch.object(gate.sg, "run_gate", return_value=SimpleNamespace(status="passed", line=lambda: "PASS")), \
                patch.object(duplication, "report", return_value=2) as report:
            ws = Path(tmp) / ".scratch" / "feature"
            ws.mkdir(parents=True)
            args = [str(ws), "--stage", "Code Quality Fix", "--platform", "ios"]
            self.assertEqual(gate.main(args), 0)
            report.assert_not_called()
            self.assertEqual(gate.main([*args, "--jscpd-report"]), 2)
            report.assert_called_once_with("ios")

    def test_quality_stage_gate_compares_with_the_verify_baseline_app_commit(self):
        gate = self._stage_gate()
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()), \
                patch.object(gate.sg, "run_gate", return_value=SimpleNamespace(status="passed", line=lambda: "PASS")), \
                patch.object(duplication, "new_clones", return_value=1) as new_clones:
            ws = Path(tmp) / ".scratch" / "feature"
            (ws / "evidence").mkdir(parents=True)
            args = [str(ws), "--stage", "Code Quality Fix", "--platform", "android", "--slice", "US-1"]
            # No Verify Baseline receipt and no --jscpd-base: the gate fails loudly instead of skipping.
            self.assertEqual(gate.main([*args, "--jscpd-gate"]), 1)
            new_clones.assert_not_called()
            (ws / "evidence" / "stage-receipts.jsonl").write_text("\n".join(json.dumps(r) for r in (
                {"stage": "Verify Baseline", "scope": "US-1", "platform": "android", "app_commit": "old1"},
                {"stage": "Verify Baseline", "scope": "US-1", "platform": "ios", "app_commit": "ios1"},
                {"stage": "Verify Baseline", "scope": "US-1", "platform": "android", "app_commit": "base2"},
            )) + "\n")
            self.assertEqual(gate.main([*args, "--jscpd-gate"]), 1)
            new_clones.assert_called_with("android", "base2")
            self.assertEqual(gate.main([*args, "--jscpd-gate", "--jscpd-base", "abc"]), 1)
            new_clones.assert_called_with("android", "abc")
            new_clones.return_value = 0
            self.assertEqual(gate.main([*args, "--jscpd-gate"]), 0)

    def test_jscpd_failure_does_not_record_code_quality_as_complete(self):
        gate = self._stage_gate()
        quality_result = SimpleNamespace(status="complete", line=lambda: "PASS", command="quality checks")
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()), \
                patch.object(gate.sg, "run_gate", return_value=quality_result) as run_gate, \
                patch.object(gate.sg, "record_gate_success") as record_success, \
                patch.object(duplication, "new_clones", return_value=1):
            ws = Path(tmp) / ".scratch" / "feature"
            (ws / "evidence").mkdir(parents=True)
            args = [str(ws), "--stage", "Code Quality Fix", "--platform", "ios", "--slice", "US-2",
                    "--jscpd-gate", "--jscpd-base", "base1"]

            self.assertEqual(gate.main(args), 1)
            run_gate.assert_called_once_with(ws.resolve(), "Code Quality Fix", "US-2", "ios", record=False)
            record_success.assert_not_called()

            run_gate.reset_mock()
            record_success.reset_mock()
            with patch.object(duplication, "new_clones", return_value=0):
                self.assertEqual(gate.main(args), 0)
            run_gate.assert_called_once_with(ws.resolve(), "Code Quality Fix", "US-2", "ios", record=False)
            record_success.assert_called_once_with(ws.resolve(), quality_result)

    def test_graph_refresh_scope_and_stale_fallback(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            module = root / "ios"
            module.mkdir()
            source = module / "Example.swift"
            source.write_text("struct Example {}\n")
            (root / "Outside.swift").write_text("struct Example {}\n")
            script = root / "harness" / "scripts" / "code-intelligence.py"
            script.parent.mkdir(parents=True)
            shutil.copyfile(SCRIPTS / script.name, script)
            registry = root / "harness" / "tools" / "registry.yaml"
            registry.parent.mkdir()
            registry.write_text("tools:\n  graphify:\n    enabled: true\n    html_node_limit: 12345\n")
            (root / ".gitignore").write_text(".scratch/\n")
            cli = root / "graphify"
            cli.write_text(f"""#!{sys.executable}
import os
from pathlib import Path
import sys
args = sys.argv[1:]
assert os.environ["GRAPHIFY_BACKEND"] == "none"
if args == ["--version"]:
    print("graphify test")
elif args[:3] == ["extract", ".", "--code-only"]:
    output = Path(args[args.index("--out") + 1]) / "graphify-out"
    output.mkdir(exist_ok=True)
    (output / "graph.json").write_text("{{}}")
elif args[:2] == ["export", "html"]:
    graph = Path(args[args.index("--graph") + 1])
    assert graph.is_file()
    assert args[args.index("--node-limit") + 1] == "12345"
    html = Path(args[args.index("--output") + 1])
    assert html == graph.with_name("graph.html")
    html.write_text("<html>Example</html>")
elif args[:2] == ["callers", "Example"]:
    assert Path.cwd().name == "ios"
    assert Path(args[args.index("--graph") + 1]).is_file()
    print("Example.swift:1")
else:
    sys.exit(2)
""")
            cli.chmod(0o755)
            env = {**os.environ, "PATH": f"{root}{os.pathsep}{os.environ['PATH']}"}

            def invoke(*args):
                return subprocess.run([sys.executable, str(script), "--scope", "ios", *args],
                                      env=env, capture_output=True, text=True)

            refresh = invoke("--refresh")
            self.assertEqual(refresh.returncode, 0, refresh.stderr)
            exported = invoke("--export-html")
            self.assertEqual(exported.returncode, 0, exported.stderr)
            html = root / exported.stdout.split("Graphify HTML: ")[1].strip()
            self.assertEqual(html.read_text(), "<html>Example</html>")
            self.assertIn("Graphify AST leads", invoke("--mode", "callers", "Example").stdout)
            source.write_text("struct Example { let changed = true }\n")
            fallback = invoke("Example")
            self.assertEqual(fallback.returncode, 0)
            self.assertIn("changed", fallback.stdout)
            self.assertNotIn("Outside.swift", fallback.stdout)
            self.assertIn("stale", fallback.stderr)
            stale_export = invoke("--export-html")
            self.assertEqual(stale_export.returncode, 2)
            self.assertIn("stale", stale_export.stderr)
            self.assertEqual(invoke("--refresh", "--export-html").returncode, 0)
            registry.write_text("tools:\n  graphify:\n    enabled: false\n")
            disabled = invoke("Example")
            self.assertIn("disabled", disabled.stderr)
            self.assertIn("changed", disabled.stdout)

    def test_duplication_report_scopes_sources_and_rejects_stale_output(self):
        for platform, source, language in (
            ("android", "android/app/src/main", "kotlin"),
            ("ios", "ios/NotesTakingAppiOS", "swift"),
        ):
            with self.subTest(platform=platform), TemporaryDirectory() as tmp, \
                    redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                root = Path(tmp)
                output = root / ".scratch" / "jscpd" / platform
                seen = []

                def scanner(command, **kwargs):
                    self.assertEqual(kwargs["cwd"], root)
                    self.assertEqual(command[-1], source)
                    self.assertEqual(command[command.index("--format") + 1], language)
                    name = command[command.index("--report-name") + 1] if "--report-name" in command else (
                        "jscpd-complexity" if "--complexity" in command else "jscpd-report")
                    receipt = output / f"{name}.json"
                    self.assertFalse(receipt.exists())
                    seen.append(name)
                    receipt.parent.mkdir(parents=True, exist_ok=True)
                    receipt.write_text('{"duplicates": []}')

                with patch.object(duplication, "ROOT", root), \
                        patch.object(duplication.subprocess, "run", side_effect=scanner):
                    self.assertEqual(duplication.report(platform), 0)
                self.assertEqual(seen, ["jscpd-report", "jscpd-similar", "jscpd-complexity"])
                with patch.object(duplication, "ROOT", root), \
                        patch.object(duplication.subprocess, "run"):
                    self.assertEqual(duplication.report(platform), 2)
                    self.assertFalse((output / "jscpd-report.json").exists())

    def test_new_clone_gate_fails_only_on_added_code_clones(self):
        def clone(first, second, fragment, is_new):
            return {"kind": "renamed", "lines": 6, "isNew": is_new, "fragment": fragment,
                    "firstFile": {"name": first, "start": 1, "end": 6},
                    "secondFile": {"name": second, "start": 10, "end": 15}}

        imports = "import a.B\nimport a.C\n"
        code = "fun a() {\n  val x = 1\n}\n"
        opening = imports + "\n@Composable\ninternal fun Sheet("
        signature = "@Composable\ninternal fun Sheet("
        cases = (
            ("old clones only", [clone("A.kt", "B.kt", code, False)], 0),
            ("new import block only", [clone("A.kt", "B.kt", imports, True)], 0),
            ("imports running into a declaration's opening line", [clone("A.kt", "B.kt", opening, True)], 0),
            ("a declaration opening without imports", [clone("A.kt", "B.kt", signature, True)], 1),
            ("imports running into parameters", [clone("A.kt", "B.kt", opening + "\n  a: Int,", True)], 1),
            ("imports running into an annotated statement",
             [clone("A.kt", "B.kt", imports + "@Suppress(1) val x = read(2)", True)], 1),
            ("imports running into two declaration openings",
             [clone("A.kt", "B.kt", opening + "\n@Composable\nfun Row(", True)], 1),
            ("imports running into a body", [clone("A.kt", "B.kt", imports + code, True)], 1),
            ("new code clone", [clone("A.kt", "B.kt", code, True), clone("C.kt", "D.kt", imports, True)], 1),
        )
        for label, clones, expected in cases:
            with self.subTest(label), TemporaryDirectory() as tmp, \
                    redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()):
                root = Path(tmp)
                receipt = root / ".scratch" / "jscpd" / "android" / "jscpd-new.json"

                def run(command, **kwargs):
                    if command[0] == "git":
                        self.assertEqual(kwargs["cwd"], root / "android")
                        self.assertEqual(command[-1], "base1^{commit}")
                        return SimpleNamespace(returncode=0)
                    self.assertEqual(kwargs["cwd"], root / "android")
                    self.assertEqual(command[-1], "app/src/main")
                    for flag in ("--ignore-identifiers", "--ignore-literals", "--ignore-annotations"):
                        self.assertIn(flag, command)
                    self.assertEqual(command[command.index("--baseline-from-ref") + 1], "base1")
                    receipt.parent.mkdir(parents=True, exist_ok=True)
                    receipt.write_text(json.dumps({"duplicates": clones}))

                with patch.object(duplication, "ROOT", root), \
                        patch.object(duplication.subprocess, "run", side_effect=run):
                    self.assertEqual(duplication.new_clones("android", "base1"), expected)
                if expected:
                    self.assertIn("android/app/src/main/A.kt:1-6", out.getvalue())
                    self.assertNotIn("C.kt", out.getvalue())

        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            missing_ref = subprocess.CalledProcessError(1, ["git"])
            with patch.object(duplication, "ROOT", Path(tmp)), \
                    patch.object(duplication.subprocess, "run", side_effect=missing_ref):
                self.assertEqual(duplication.new_clones("ios", "nope"), 2)

    def test_new_clone_gate_accepts_only_exact_report_bound_exceptions(self):
        commit = "a" * 40

        def clone(first, second, start, fragment):
            lines = len(fragment.splitlines())
            return {"kind": "renamed", "lines": lines, "isNew": True, "fragment": fragment,
                    "firstFile": {"name": first, "start": start, "end": start + lines - 1},
                    "secondFile": {"name": second, "start": start + 10, "end": start + 9 + lines}}

        approved_clone = clone("A.swift", "B.swift", 1, "#Preview { view(.ready) }\n")
        added_clone = clone("C.swift", "D.swift", 20, "#Preview { view(.loading) }\n")
        base_report = {"duplicates": [approved_clone], "statistics": {"detectionDate": "first"}}
        exception_path_rel = ".scratch/feature/evidence/jscpd-exceptions-ios.json"

        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            root = Path(tmp)
            app = root / "ios"
            app.mkdir()
            receipt = root / ".scratch" / "jscpd" / "ios" / "jscpd-new.json"
            manifest_path = root / exception_path_rel
            manifest_path.parent.mkdir(parents=True)
            manifest = {
                "version": 1,
                "platform": "ios",
                "base_commit": commit,
                "report_content_sha256": duplication._report_content_sha256(base_report),
                "approved_by": "user (hwdavr)",
                "approved_on": "2026-12-12",
                "approval_reason": "Mandatory named review previews share declaration structure.",
                "exceptions": [{
                    "fingerprint": duplication._clone_fingerprint(approved_clone),
                    "reason": "The named preview declarations are required SwiftUI capture targets.",
                }],
            }
            manifest_path.write_text(json.dumps(manifest))
            current_report = dict(base_report)

            def run(command, **kwargs):
                if command[0] == "git":
                    return SimpleNamespace(returncode=0, stdout=f"{commit}\n")
                receipt.parent.mkdir(parents=True, exist_ok=True)
                receipt.write_text(json.dumps(current_report))
                return SimpleNamespace(returncode=0)

            with patch.object(duplication, "ROOT", root), \
                    patch.object(duplication.subprocess, "run", side_effect=run):
                self.assertEqual(duplication.new_clones("ios", "base1"), 1)
                self.assertIn("FAIL jscpd gate (ios)", out.getvalue())
                err.seek(0)
                err.truncate(0)

                self.assertEqual(duplication.new_clones("ios", "base1", manifest_path), 0)
                self.assertIn("exactly match approved exceptions", out.getvalue())

                current_report = {"duplicates": [approved_clone, added_clone],
                                  "statistics": {"detectionDate": "second"}}
                self.assertEqual(duplication.new_clones("ios", "base1", manifest_path), 1)
                self.assertIn("report_content_sha256 does not match", err.getvalue())

                err.seek(0)
                err.truncate(0)
                current_report = base_report
                manifest["base_commit"] = "b" * 40
                manifest_path.write_text(json.dumps(manifest))
                self.assertEqual(duplication.new_clones("ios", "base1", manifest_path), 1)
                self.assertIn("base_commit does not match", err.getvalue())

    def test_compare_pairs_android_and_ios_sources_and_fails_loudly(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()) as err:
            root = Path(tmp)
            for path in ("android/app/src/main", "ios/NotesTakingAppiOS"):
                (root / path).mkdir(parents=True)
            receipt = root / ".scratch" / "jscpd" / "compare" / "jscpd-compare.json"

            def scanner(command, **kwargs):
                self.assertEqual(command[:4], ["jscpd", "--compare", "android/app/src/main", "ios/NotesTakingAppiOS"])
                receipt.parent.mkdir(parents=True, exist_ok=True)
                receipt.write_text("{}")

            with patch.object(duplication, "ROOT", root), \
                    patch.object(duplication.subprocess, "run", side_effect=scanner):
                self.assertEqual(duplication.compare(), 0)
            no_model = subprocess.CalledProcessError(1, ["jscpd"])
            with patch.object(duplication, "ROOT", root), \
                    patch.object(duplication.subprocess, "run", side_effect=no_model):
                self.assertEqual(duplication.compare(), 2)
            self.assertIn("--semantic-download", err.getvalue())
            with patch.object(duplication, "ROOT", root):
                self.assertEqual(duplication.compare("android/missing", None), 2)

if __name__ == "__main__":
    unittest.main()
