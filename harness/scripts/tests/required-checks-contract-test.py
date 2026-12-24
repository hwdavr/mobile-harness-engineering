#!/usr/bin/env python3
"""required-checks.py: a diff that touches a trigger's construct makes its rule Required, on both apps.

Invariant: a triggered rule recorded as Not applicable is reported, a check that does not exist is reported
as missing (not run), and a rule without a trigger is undecided, never Not applicable.
The fixtures use the real registry and the real app adapters on throwaway git repos.
"""

import os
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

COMMON = Path(os.path.abspath(__file__)).parents[3].resolve()
SCRIPT = COMMON / "harness/scripts/required-checks.py"
KT = "app/src/main/java/com/example/notesapp/"
SW = "NotesTakingAppiOS/"
MANIFEST = "app/src/main/AndroidManifest.xml"
PLIST = SW + "Info.plist"

# (platform, trigger, path, before, after)
CASES = [
    ("android", "ui_view_change", KT + "ui/home/HomeScreen.kt", "val a = 1", "val a = 2"),
    ("android", "string_resource_change", "app/src/main/res/values/strings.xml", "<a/>", "<b/>"),
    ("android", "route_change", KT + "ui/Host.kt", "fun Host() {}", "fun Host() { MoveScreen(x) }"),
    ("android", "network_layer_change", KT + "data/Api.kt", "interface A", 'interface A { @GET("v1/x") fun x() }'),
    ("android", "dto_change", KT + "data/Api.kt", "class ItemDto(val a: Int)", "class ItemDto(val a: Int, val b: Int)"),
    ("android", "persistence_change", KT + "data/S.kt", "", 'val p = c.getSharedPreferences("a", 0)'),
    ("android", "logging_change", KT + "data/R.kt", "", 'fun f() { Log.w(TAG, "failed") }'),
    ("android", "analytics_change", KT + "ui/V.kt", "", 'fun f() { analytics.track("a") }'),
    ("android", "authentication_change", KT + "domain/auth/Session.kt", "val a = 1", "val a = 2"),
    ("android", "credential_storage_change", KT + "data/X.kt", "", 'val k = KeyStore.getInstance("AndroidKeyStore")'),
    ("android", "webview_change", KT + "ui/W.kt", "", "val w = WebView(c)"),
    ("android", "permission_change", MANIFEST, "<manifest/>", '<uses-permission android:name="android.permission.CAMERA" />'),
    ("android", "exported_component_change", MANIFEST, "<manifest/>", '<service android:name=".S" android:exported="true" />'),
    ("android", "transport_security_change", MANIFEST, 'android:usesCleartextTraffic="false"', 'android:usesCleartextTraffic="true"'),
    ("android", "ai_model_change", KT + "data/M.kt", "", "import com.google.mlkit.genai.summarization.Summarizer"),
    ("ios", "ui_view_change", SW + "Views/Home.swift", "let a = 1", "let a = 2"),
    ("ios", "string_resource_change", SW + "Localizable.xcstrings", "{}", '{"a": 1}'),
    ("ios", "route_change", SW + "Views/Host.swift", "let a = 1", "MoveScreen(x)"),
    ("ios", "network_layer_change", SW + "Data/S.swift", "", 'let r = makeRequest(path: "/v1/items", method: "GET")'),
    ("ios", "dto_change", SW + "Data/S.swift", "struct ItemDTO {\n    let a: Int\n}", "struct ItemDTO {\n    let a: Int\n    let b: Int?\n}"),
    ("ios", "persistence_change", SW + "Data/S.swift", "", "let d = UserDefaults.standard"),
    ("ios", "logging_change", SW + "Data/S.swift", "", 'Logger.network.error("failed")'),
    ("ios", "analytics_change", SW + "Views/V.swift", "", 'Analytics.track("a")'),
    ("ios", "authentication_change", SW + "Data/Auth/Gateway.swift", "let a = 1", "let a = 2"),
    ("ios", "credential_storage_change", SW + "Data/S.swift", "", "SecItemAdd(query, nil)"),
    ("ios", "webview_change", SW + "Views/W.swift", "", "let w = WKWebView()"),
    ("ios", "permission_change", PLIST, "<plist/>", "<key>NSCameraUsageDescription</key><string>x</string>"),
    ("ios", "exported_component_change", SW + "ContentView.swift", "", "view.onOpenURL { _ in }"),
    ("ios", "transport_security_change", PLIST, "<plist/>", "<key>NSAllowsArbitraryLoads</key><true/>"),
    ("ios", "ai_model_change", SW + "Data/M.swift", "", "import FoundationModels"),
]


def git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


class RequiredChecks(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="required-checks."))
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / ".agents").mkdir()
        shutil.copy(COMMON / ".agents/project-rules.yml", self.root / ".agents/project-rules.yml")
        for platform in ("android", "ios"):
            (self.root / platform / "harness").mkdir(parents=True)
            for name in ("platform_adapter.py", "app.json"):
                shutil.copy(COMMON / platform / "harness" / name, self.root / platform / "harness")
        for repo in ("android", "ios", "."):
            git(self.root / repo, "init", "-q", "-b", "main")
        (self.root / ".gitignore").write_text("android/\nios/\n")

    def write(self, platform, files):
        for name, text in files.items():
            path = self.root / platform / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink() if text is None else path.write_text(text)

    def commit(self, platform, files):
        self.write(platform, files)
        for repo in (platform, "."):
            git(self.root / repo, "add", "-A")
            git(self.root / repo, "commit", "-q", "--allow-empty", "-m", "base")

    def run_script(self, platform, *args):
        return subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.root), "--platform", platform, *args],
                              capture_output=True, text=True)

    def report(self, platform, before, after):
        """Report for a working-tree change from `before` to `after` (a None value deletes the file)."""
        self.commit(platform, before)
        self.write(platform, after)
        result = self.run_script(platform, "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def fired(self, report):
        return {name for row in report["rules"] for name in row["triggers"]}

    def test_every_registered_trigger_has_a_case(self):
        lines = (COMMON / ".agents/project-rules.yml").read_text().splitlines()
        registered = {name.strip() for line in lines if line.startswith("    triggers: [")
                      for name in line.split("[")[1].rstrip("]").split(",")}
        for platform in ("android", "ios"):
            covered = {case[1] for case in CASES if case[0] == platform}
            self.assertEqual(registered - {"openapi_change"}, covered, platform)

    def test_each_trigger_fires_on_its_construct(self):
        for platform, trigger, path, before, after in CASES:
            with self.subTest(platform=platform, trigger=trigger):
                self.assertIn(trigger, self.fired(self.report(platform, {path: before}, {path: after})))

    def test_reformatting_and_moving_code_fire_nothing(self):
        screen = KT + "ui/home/HomeScreen.kt"
        before = {KT + "data/Old.kt": 'import a.b\n\nclass ItemDto(val a: Int, val b: Int)\nfun f() { Log.w(TAG, "failed") }\n',
                  screen: "import a\nfun a(b: Int, c: Int) = 1\n"}
        after = {KT + "data/Old.kt": None,
                 KT + "data/New.kt": '// why\nclass ItemDto(\n    val a: Int,\n    val b: Int,\n)\n\nfun f() {\n    Log.w(TAG, "failed")\n}\n',
                 screen: "fun a(\n    b: Int,\n    c: Int,\n) = 1\n"}
        report = self.report("android", before, after)
        self.assertEqual(report["changed_files"], 3)
        self.assertEqual(self.fired(report), set())

    def test_ios_dto_ignores_what_is_not_wire_shape(self):
        path = SW + "Data/S.swift"
        before = "struct ItemDTO: Decodable {\n    var a: String? = nil\n}\n"
        after = 'struct ItemDTO: Decodable {\n    static let role = "full"\n    var a: String?\n}\n'
        self.assertEqual(self.fired(self.report("ios", {path: before}, {path: after})), set())

    def test_untriggered_rules_stay_undecided(self):
        report = self.report("android", {"README.md": "a"}, {"README.md": "b"})
        states = {row["rule"]: row["state"] for row in report["rules"]}
        self.assertEqual(states, {**dict.fromkeys(("ARCH", "IMPL", "TEST"), "always"),
                                  **dict.fromkeys(("SUI", "L10N", "NAV", "API", "OBS", "ANL", "SEC"), "undecided")})

    def test_openapi_is_diffed_in_the_common_repo_or_reported_as_not_evaluated(self):
        contract = self.root / "sharedContracts/openapi.yaml"
        contract.parent.mkdir()
        contract.write_text("a: 1\n")
        self.commit("ios", {"README.md": "a"})
        contract.write_text("a: 2\n")
        self.assertIn("openapi_change", self.fired(json.loads(self.run_script("ios", "--json").stdout)))
        replay = self.run_script("ios", "--base", "HEAD")
        self.assertIn("Not evaluated (pass --common-base): openapi_change", replay.stdout)

    def test_record_conflicts_are_listed_without_failing_the_run(self):
        path, record = KT + "data/Api.kt", self.root / "intent.md"
        self.commit("android", {path: "class ItemDto(val a: Int)"})
        self.write("android", {path: "class ItemDto(val b: Int)"})
        for decision, conflict in (("Not applicable — contract unchanged", True), ("Required", False),
                                   ("Exception — approved by user, 2026-12-13", False)):
            with self.subTest(decision=decision):
                record.write_text("## Rule Applicability\n| Rule ID | Decision | Trigger |\n|---|---|---|\n"
                                  f"| API | {decision} | x |\n")
                result = self.run_script("android", "--record", str(record))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(result.stdout.startswith("REPORT ONLY"))
                self.assertEqual("CONFLICT API: triggered by dto_change" in result.stdout, conflict)
                self.assertRegex(result.stdout, r"contract-validation — .* \[command: check-api-contract.py\]")

    def test_a_check_that_does_not_exist_is_reported_as_missing(self):
        registry = self.root / ".agents/project-rules.yml"
        script = "    script: check-api-contract.py\n"
        self.assertEqual(registry.read_text().count(script), 1)
        registry.write_text(registry.read_text().replace(script, "    status: missing\n"))
        self.commit("android", {KT + "data/Api.kt": "class ItemDto(val a: Int)"})
        self.write("android", {KT + "data/Api.kt": "class ItemDto(val b: Int)"})
        self.assertRegex(self.run_script("android").stdout, r"contract-validation — .* \[missing \(not run\)\]")

    def test_unreadable_input_fails_loudly(self):
        self.commit("android", {"README.md": "a"})
        record = self.root / "intent.md"
        record.write_text("# no table\n")
        for args, message in ((("--base", "no-such-ref"), "no-such-ref"),
                              (("--record", str(record)), "no '## Rule Applicability' section")):
            with self.subTest(args=args):
                result = self.run_script("android", *args)
                self.assertEqual(result.returncode, 2)
                self.assertIn(message, result.stderr)


if __name__ == "__main__":
    unittest.main()
