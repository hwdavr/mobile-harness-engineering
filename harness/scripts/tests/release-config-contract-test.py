#!/usr/bin/env python3
"""Contract test for check-release-config.py.

Invariant: a release setting that differs from the list the user approved is never a pass. The list is
an app's harness/release-config.json. A missing or unapproved list, a build that fails, and settings that
cannot be read are failures too, and no value from the app's private configuration is stored or printed.

The Android fixture's `gradlew` is a stub that writes the merged manifest; the iOS fixture is a small Xcode
project. The adapters under test are the real ones, so the test needs both app checkouts and macOS `plutil`.
"""

import json
import os
import plistlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(os.path.abspath(__file__)).parents[1]
sys.path.insert(0, str(SCRIPTS / "lib"))
import harness_platform  # noqa: E402

CHECK = SCRIPTS / "check-release-config.py"
PRIVATE = "tenant-s3cr3t.example.auth0.com"
MANIFEST = f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.example.app">
  <uses-permission android:name="android.permission.INTERNET" />
  <application android:allowBackup="true" android:fullBackupContent="@xml/backup_rules"
      android:usesCleartextTraffic="false">
    <activity android:name="com.example.app.MainActivity" android:exported="true">
      <intent-filter><action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" /></intent-filter>
    </activity>
    <activity android:name="com.example.app.Redirect" android:exported="true">
      <intent-filter><action android:name="android.intent.action.VIEW" />
        <data android:scheme="s3cr3tscheme" android:host="{PRIVATE}" android:pathPrefix="/callback" /></intent-filter>
    </activity>
    <service android:name="com.example.app.Internal" android:exported="false" />
  </application>
</manifest>
"""
GRADLE = """android {
    signingConfigs { getByName("debug") { storePassword = "hunter2-s3cr3t" } }
    buildTypes {
        debug { isMinifyEnabled = true }
        release {
            // isMinifyEnabled = true
            isMinifyEnabled = false
        }
    }
}
"""
GRADLEW = """#!/bin/sh
echo "$*" > gradlew.calls
[ ! -f gradlew.broken ] || { echo "What went wrong: broken build"; exit 1; }
out=app/build/intermediates/merged_manifests/release/processReleaseManifest
mkdir -p "$out" && cp merged.xml "$out/AndroidManifest.xml"
"""


class ReleaseConfigTest:
    platform = ""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="release-config-")
        self.root = Path(self.temp.name).resolve()
        (self.root / "harness").mkdir()
        self.approved = self.root / "harness/release-config.json"
        self.build()

    def tearDown(self):
        self.temp.cleanup()

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def run_check(self, *args):
        done = subprocess.run([sys.executable, str(CHECK), "--platform", self.platform, *args], capture_output=True,
                              text=True, env={**os.environ, "HARNESS_PROJECT_ROOT": str(self.root)})
        output = done.stdout + done.stderr
        self.assertNotIn("Traceback", output)
        self.assertNotIn("s3cr3t", output, "a private value was printed")
        return done.returncode, output

    def approve(self):
        code, output = self.run_check("--draft", str(self.approved))
        self.assertEqual(code, 0, output)
        self.assertNotIn("s3cr3t", self.approved.read_text(), "a private value was stored")
        data = json.loads(self.approved.read_text())
        data["approved"] = "user, 2026-12-28"
        self.approved.write_text(json.dumps(data))
        return data["settings"]

    def expect_difference(self, *wanted):
        code, output = self.run_check()
        self.assertEqual(code, 1, output)
        for text in wanted:
            self.assertIn(text, output)

    def test_only_an_approved_matching_list_passes(self):
        self.expect_difference("no approved list")
        self.run_check("--draft", str(self.approved))
        self.expect_difference("is not approved")
        self.approve()
        code, output = self.run_check()
        self.assertEqual(code, 0, output)
        self.assertIn("approved by user, 2026-12-28", output)
        self.approved.write_text("{")
        self.expect_difference("cannot read")


class AndroidReleaseConfigTest(ReleaseConfigTest, unittest.TestCase):
    platform = "android"

    def build(self):
        self.write("gradlew", GRADLEW).chmod(0o755)
        self.write("merged.xml", MANIFEST)
        self.write("app/build.gradle.kts", GRADLE)
        self.write("app/src/main/res/xml/backup_rules.xml",
                   '<full-backup-content><exclude domain="file" path="voice" /></full-backup-content>')

    def test_the_merged_release_manifest_is_rebuilt_and_summarized(self):
        settings = self.approve()
        self.assertIn(":app:processReleaseManifest", (self.root / "gradlew.calls").read_text())
        self.assertEqual(settings["permissions"], ["android.permission.INTERNET"])
        self.assertEqual(len(settings["exported_components"]), 2, "only exported components are listed")
        self.assertEqual(settings["backup"], ["allowed", "backup_rules: exclude domain=file path=voice"])
        self.assertEqual((settings["code_shrinking"], settings["signing"]), ("off", "not set"))

    def test_every_kind_of_change_blocks(self):
        self.approve()
        changes = {
            "+ permissions: android.permission.CAMERA":
                ('<application ', '<uses-permission android:name="android.permission.CAMERA" /><application '),
            "- permissions: android.permission.INTERNET":
                ('<uses-permission android:name="android.permission.INTERNET" />', ""),
            "+ exported_components: service com.example.app.Internal":
                ('Internal" android:exported="false"', 'Internal" android:exported="true"'),
            "+ network: cleartext allowed": ('usesCleartextTraffic="false"', 'usesCleartextTraffic="true"'),
            "debuggable: no → yes": ('android:allowBackup', 'android:debuggable="true" android:allowBackup'),
        }
        for wanted, (old, new) in changes.items():
            with self.subTest(wanted):
                self.assertEqual(MANIFEST.count(old), 1)
                self.write("merged.xml", MANIFEST.replace(old, new))
                self.expect_difference(wanted)
        self.write("merged.xml", MANIFEST)
        self.write("app/build.gradle.kts", GRADLE.replace("            isMinifyEnabled = false", "            isMinifyEnabled = true\n"
                                                          '            signingConfig = signingConfigs.getByName("debug")'))
        self.expect_difference("code_shrinking: off → on", "signing: not set → debug")
        self.write("app/build.gradle.kts", GRADLE)
        self.write("app/src/main/res/xml/backup_rules.xml", "<full-backup-content />")
        self.expect_difference("- backup: backup_rules: exclude domain=file path=voice")

    def test_a_failed_build_is_not_a_pass_on_an_old_manifest(self):
        self.approve()
        self.assertEqual(self.run_check()[0], 0)
        self.write("gradlew.broken", "")
        self.expect_difference("cannot build the merged release manifest")


class IosReleaseConfigTest(ReleaseConfigTest, unittest.TestCase):
    platform = "ios"

    def build(self):
        self.app = harness_platform.load("ios").APP_TARGET
        self.info = {"CFBundleURLTypes": [{"CFBundleURLSchemes": ["$(AUTH0_SCHEME)"]}], "AUTH0_DOMAIN": "$(AUTH0_DOMAIN)"}
        self.settings = {"INFOPLIST_FILE": f"{self.app}/Info.plist", "CODE_SIGN_STYLE": "Automatic",
                         "DEVELOPMENT_TEAM": "TEAM-s3cr3t"}
        self.extension = False
        self.write("Config/App.xcconfig", '#include? "Secrets.xcconfig"\nENABLE_TESTABILITY = NO\n')
        self.write("Config/Secrets.xcconfig", f"AUTH0_DOMAIN = {PRIVATE}\nCODE_SIGN_STYLE = s3cr3t\n")
        self.save()

    def save(self):
        objects = {"P": {"isa": "PBXProject", "targets": ["T", "U"], "buildConfigurationList": "PL", "mainGroup": "G"},
                   "G": {"isa": "PBXGroup", "children": ["GC"], "sourceTree": "<group>"},
                   "GC": {"isa": "PBXGroup", "children": ["X"], "path": "Config", "sourceTree": "<group>"},
                   "X": {"isa": "PBXFileReference", "path": "App.xcconfig", "sourceTree": "<group>"},
                   "PL": {"buildConfigurations": ["PR"]}, "PR": {"name": "Release", "buildSettings": {}},
                   "T": {"isa": "PBXNativeTarget", "name": self.app, "buildConfigurationList": "TL",
                         "productType": "com.apple.product-type.application"},
                   "TL": {"buildConfigurations": ["TD", "TR"]},
                   "TD": {"name": "Debug", "buildSettings": {"ENABLE_TESTABILITY": "YES"}},
                   "TR": {"name": "Release", "buildSettings": self.settings, "baseConfigurationReference": "X"},
                   "U": {"isa": "PBXNativeTarget", "name": "Tests", "buildConfigurationList": "PL",
                         "productType": "com.apple.product-type.bundle.unit-test"}}
        if self.extension:
            objects["P"]["targets"].append("E")
            objects["E"] = {"isa": "PBXNativeTarget", "name": "Share", "buildConfigurationList": "PL",
                            "productType": "com.apple.product-type.app-extension"}
        project = self.root / f"{self.app}.xcodeproj/project.pbxproj"
        project.parent.mkdir(exist_ok=True)
        project.write_bytes(plistlib.dumps({"objects": objects, "rootObject": "P"}))
        info = self.root / self.app / "Info.plist"
        info.parent.mkdir(exist_ok=True)
        info.write_bytes(plistlib.dumps(self.info))

    def test_tracked_release_settings_are_summarized(self):
        settings = self.approve()
        self.assertEqual(settings["url_schemes"], ["$(AUTH0_SCHEME)"])
        self.assertEqual((settings["entitlements"], settings["network_exceptions"], settings["privacy_permissions"]), ([], [], []))
        self.assertEqual((settings["signing"], settings["testability"]), (["style: Automatic", "team: set"], "off"))
        self.assertEqual(settings["shipped_targets"], [self.app], "test targets do not ship")

    def test_every_kind_of_change_blocks(self):
        self.approve()
        plain_info, plain_settings = dict(self.info), dict(self.settings)
        self.write("App.entitlements", plistlib.dumps({"com.apple.developer.associated-domains": ["applinks:x.test"]}).decode())
        changes = {
            "+ network_exceptions: NSAllowsArbitraryLoads=true": ({"NSAppTransportSecurity": {"NSAllowsArbitraryLoads": True}}, {}),
            "+ privacy_permissions: NSCameraUsageDescription": ({"NSCameraUsageDescription": "x"}, {}),
            "+ privacy_permissions: NSMicrophoneUsageDescription": ({}, {"INFOPLIST_KEY_NSMicrophoneUsageDescription": "x"}),
            "+ background_modes: audio": ({"UIBackgroundModes": ["audio"]}, {}),
            "+ entitlements: com.apple.developer.associated-domains=applinks:x.test": ({}, {"CODE_SIGN_ENTITLEMENTS": "$(SRCROOT)/App.entitlements"}),
            "+ entitlements: com.apple.developer.associated-domains=applinks:x.test ": ({}, {"CODE_SIGN_ENTITLEMENTS[sdk=iphoneos*]": "App.entitlements"}),
            "testability: off → on": ({}, {"ENABLE_TESTABILITY": "YES"}),
        }
        for wanted, (info, settings) in changes.items():
            with self.subTest(wanted):
                self.info, self.settings = {**plain_info, **info}, {**plain_settings, **settings}
                self.save()
                self.expect_difference(wanted.strip())
        self.info, self.settings = plain_info, plain_settings
        self.save()
        self.write("Config/App.xcconfig", "ENABLE_TESTABILITY = NO // release\nCODE_SIGN_ENTITLEMENTS = Config/App.entitlements\n")
        self.write("Config/App.entitlements", plistlib.dumps({"get-task-allow": True}).decode())
        self.expect_difference("+ entitlements: get-task-allow=true")
        self.info, self.settings, self.extension = plain_info, plain_settings, True
        self.save()
        self.expect_difference("+ shipped_targets: Share")

    def test_an_unreadable_project_or_entitlements_file_is_not_a_pass(self):
        self.approve()
        self.settings["CODE_SIGN_ENTITLEMENTS"] = "Missing.entitlements"
        self.save()
        self.expect_difference("cannot read", "Missing.entitlements")
        (self.root / f"{self.app}.xcodeproj/project.pbxproj").write_text("not a project")
        self.expect_difference("cannot read")


class ReleaseFilesTest(unittest.TestCase):
    """The files whose change makes the stage gates run the check."""

    def test_release_files(self):
        cases = {"android": (("app/src/main/AndroidManifest.xml", "app/build.gradle.kts", "gradle/libs.versions.toml",
                              "app/src/main/res/xml/backup_rules.xml", "harness/release-config.json"),
                             ("app/src/main/java/a/Main.kt", "app/src/main/res/values/strings.xml")),
                 "ios": (("App.xcodeproj/project.pbxproj", "App/Info.plist", "App/App.entitlements", "Config/App.xcconfig",
                          "harness/release-config.json"), ("App/Main.swift", "App/Localizable.xcstrings"))}
        for platform, (release, other) in cases.items():
            pattern = harness_platform.load(platform).RELEASE_FILES
            for path in release:
                self.assertTrue(re.search(pattern, path), path)
            for path in other:
                self.assertFalse(re.search(pattern, path), path)


if __name__ == "__main__":
    unittest.main(verbosity=1)
