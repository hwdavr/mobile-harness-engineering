#!/usr/bin/env python3
"""Contract test for check-dependencies.py and the adapters' release_dependencies.

Invariant: a high, critical or unrated published vulnerability in a shipped package is never a pass unless the
user accepted it, and neither is a package list or a database answer that could not be read. OSV is replaced by
a stub, so the test needs no network.
"""

import contextlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(os.path.abspath(__file__)).parents[1]
sys.path.insert(0, str(SCRIPTS / "lib"))
import harness_platform  # noqa: E402

GRADLE = r"""releaseRuntimeClasspath - Resolved configuration for runtime for variant: release
+--- com.a:direct:1.0
|    +--- com.a:bumped:1.0 -> 1.2
|    \--- com.a:strict:{strictly 2.0} -> 2.0 (c)
+--- com.a:bom:2024.01
|    \--- com.a:managed -> 3.1 (*)
+--- com.old:name:1.0 -> com.new:name:2.0
\--- project :shared
"""
WANTED = [("com.a:bom", "2024.01"), ("com.a:bumped", "1.2"), ("com.a:direct", "1.0"), ("com.a:managed", "3.1"),
          ("com.a:strict", "2.0"), ("com.new:name", "2.0")]


def load():
    spec = importlib.util.spec_from_file_location("check_dependencies", SCRIPTS / "check-dependencies.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AdapterTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="dependencies-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def android(self, output, code=0):
        (self.root / "tree").write_text(output)
        gradle = self.root / "gradlew"
        gradle.write_text(f"#!/bin/sh\necho \"$*\" > calls\ncat tree\nexit {code}\n")
        gradle.chmod(0o755)
        return harness_platform.load("android").release_dependencies(self.root, dict(os.environ))

    def test_android_lists_the_resolved_release_packages(self):
        found = self.android(GRADLE)
        self.assertEqual([(p["name"], p["version"]) for p in found], WANTED)
        self.assertEqual({p["ecosystem"] for p in found}, {"Maven"})
        self.assertIn("releaseRuntimeClasspath", (self.root / "calls").read_text())

    def test_an_unreadable_android_list_fails(self):
        for output, code in ((GRADLE, 1), ("", 0), (GRADLE + "+--- com.a:gone:9.9 FAILED\n", 0),
                             (GRADLE + "+--- com.a:gone (n)\n", 0)):
            with self.subTest(output[-30:], code=code), self.assertRaises(ValueError):
                self.android(output, code)

    def ios(self, pins, project="XCRemoteSwiftPackageReference"):
        adapter = harness_platform.load("ios")
        path = self.root / adapter.XCODE_PROJECT
        resolved = path / "project.xcworkspace/xcshareddata/swiftpm/Package.resolved"
        resolved.parent.mkdir(parents=True, exist_ok=True)
        (path / "project.pbxproj").write_text(project)
        resolved.unlink(missing_ok=True)
        if pins is not None:
            resolved.write_text(json.dumps({"pins": pins}) if isinstance(pins, list) else pins)
        return adapter.release_dependencies(self.root, dict(os.environ))

    def test_ios_lists_the_pinned_packages(self):
        found = self.ios([{"location": "https://github.com/a/Lib.swift.git", "state": {"version": "1.2.0", "revision": "f" * 40}},
                          {"location": "https://github.com/a/raw", "state": {"revision": "e" * 40}}])
        self.assertEqual(found, [{"ecosystem": "SwiftURL", "name": "github.com/a/Lib.swift", "version": "1.2.0"},
                                 {"name": "github.com/a/raw", "commit": "e" * 40}])
        self.assertEqual(self.ios(None, project="no packages"), [])
        for pins in (None, "{", [{"location": "https://github.com/a/raw", "state": {}}]):
            with self.subTest(pins), self.assertRaises(ValueError):
                self.ios(pins)

    def test_dependency_files(self):
        cases = {"android": (("app/build.gradle.kts", "gradle/libs.versions.toml", "security-exceptions.json"), "app/src/main/a.kt"),
                 "ios": (("A.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved",
                          "A.xcodeproj/project.pbxproj", "security-exceptions.json"), "App/Main.swift")}
        for platform, (dependency, other) in cases.items():
            pattern = harness_platform.load(platform).DEPENDENCY_FILES
            for path in dependency:
                self.assertTrue(re.search(pattern, path), path)
            self.assertFalse(re.search(pattern, other), other)


class CheckTest(unittest.TestCase):
    PACKAGES = [{"ecosystem": "Maven", "name": "com.a:lib", "version": "1.0"}, {"name": "github.com/a/raw", "commit": "e" * 40}]

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="dependencies-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.module = load()
        self.sent = []
        self.packages = self.PACKAGES
        self.vulnerabilities = {}
        self.pages = [[], []]  # per package: vulnerability IDs, one per page

    def osv(self, path, body=None):
        if body is None:
            return {"id": path.rsplit("/", 1)[-1], **self.vulnerabilities[path.rsplit("/", 1)[-1]]}
        self.sent.append(body)
        results = []
        for query in body["queries"]:
            ids = self.pages[1 if "commit" in query else 0]
            page = int(query.get("page_token", 0))
            result = {"vulns": [{"id": ids[page]}]} if page < len(ids) else {}
            results.append({**result, **({"next_page_token": str(page + 1)} if page + 1 < len(ids) else {})})
        return {"results": results}

    def run_check(self, osv=None):
        adapter = harness_platform.load("android")
        out = io.StringIO()
        with patch.object(self.module, "osv", osv or self.osv), patch.dict(os.environ, HARNESS_PROJECT_ROOT=str(self.root)), \
                patch.object(adapter, "release_dependencies", lambda root, env: self.packages), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            return self.module.main(["--platform", "android"]), out.getvalue()

    def rated(self, severity, **more):
        return {"summary": "bad input", "database_specific": {"severity": severity}, **more}

    def test_no_known_vulnerability_passes_and_only_packages_are_sent(self):
        code, output = self.run_check()
        self.assertEqual(code, 0, output)
        self.assertIn("2 android packages", output)
        self.assertEqual(self.sent, [{"queries": [{"package": {"ecosystem": "Maven", "name": "com.a:lib"}, "version": "1.0"},
                                                  {"commit": "e" * 40}]}])

    def test_high_critical_and_unrated_block_and_lower_ones_are_listed(self):
        for severity, blocked in (("CRITICAL", 1), ("HIGH", 1), ("MODERATE", 0), ("LOW", 0)):
            with self.subTest(severity):
                self.pages, self.vulnerabilities = [["GHSA-1"], []], {"GHSA-1": self.rated(severity)}
                code, output = self.run_check()
                self.assertEqual(code, blocked, output)
                self.assertIn("com.a:lib 1.0", output)
        self.vulnerabilities = {"GHSA-1": {"summary": "no rating"}}
        self.assertEqual(self.run_check()[0], 1)

    def test_every_page_and_package_is_read(self):
        self.pages = [["GHSA-1", "GHSA-2"], ["GHSA-3"]]
        self.vulnerabilities = {"GHSA-1": self.rated("LOW"), "GHSA-2": self.rated("LOW"), "GHSA-3": self.rated("HIGH")}
        code, output = self.run_check()
        self.assertEqual(code, 1)
        for wanted in ("GHSA-1", "GHSA-2", "GHSA-3", "github.com/a/raw"):
            self.assertIn(wanted, output)

    def test_one_vulnerability_with_two_ids_uses_its_rating_and_withdrawn_ones_are_ignored(self):
        self.pages = [["CVE-1", "GHSA-1", "GHSA-2"], []]
        self.vulnerabilities = {"CVE-1": {"aliases": ["GHSA-1"]}, "GHSA-1": self.rated("LOW", aliases=["CVE-1"]),
                                "GHSA-2": self.rated("HIGH", withdrawn="2026-01-01T00:00:00Z")}
        code, output = self.run_check()
        self.assertEqual(code, 0, output)
        self.assertNotIn("GHSA-2", output)

    def test_an_accepted_vulnerability_passes_until_it_expires(self):
        self.pages, self.vulnerabilities = [["GHSA-1"], []], {"GHSA-1": self.rated("HIGH")}
        identifier = re.search(r"dependency:\S+", self.run_check()[1]).group()
        entry = {"id": identifier, "reason": "not reachable", "approved": "user, 2026-12-27", "until": "2999-01-01"}
        accepted = self.root / "security-exceptions.json"
        accepted.write_text(json.dumps({"accepted": [entry]}))
        self.assertEqual(self.run_check()[0], 0)
        accepted.write_text(json.dumps({"accepted": [{**entry, "until": "2026-01-01"}]}))
        code, output = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("expired on 2026-01-01", output)

    def test_an_unreachable_or_incomplete_database_is_not_a_pass(self):
        def offline(path, body=None):
            raise OSError("no network")
        for osv in (offline, lambda path, body=None: {"results": [{}]}, lambda path, body=None: {}):
            code, output = self.run_check(osv)
            self.assertEqual(code, 1, output)
            self.assertIn("not checked", output)


if __name__ == "__main__":
    unittest.main(verbosity=1)
