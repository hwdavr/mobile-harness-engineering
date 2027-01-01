#!/usr/bin/env python3
"""Exercise changed-file selection through the real journey gate and both adapters."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(os.path.abspath(__file__)).parents[3].resolve()
RUNNER = Path("harness/scripts/check-journey-registry.sh")
REGISTRY = Path("docs/product/journey-registry.yaml")
EDITOR = {
    "android": "app/src/main/java/com/example/notesapp/ui/editor/ChangedEditor.kt",
    "ios": "NotesTakingAppiOS/Views/Editor/ChangedEditor.swift",
}
FOLDERS = {
    "android": "app/src/main/java/com/example/notesapp/ui/folders/screen/FoldersTree.kt",
    "ios": "NotesTakingAppiOS/Views/Tabs/FoldersTree.swift",
}
SELECTOR = {
    "android": "--class com.example.notesapp.NoteEditorJourneyTest#homeDraftPersistsAcrossEditorReturnAndReopen",
    "ios": "-only-testing:NotesTakingAppiOSUITests/EditorDraftJourneyTests/testHomeDraftPersistsAcrossRestartWithSystemKeyboard",
}


def git(root, *args):
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True,
    ).stdout.strip()


def baseline(root):
    git(root, "init", "--quiet")
    git(root, "add", ".")
    git(root, "-c", "user.name=Journey Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "fixture baseline")
    return git(root, "rev-parse", "HEAD")


def write(root, filename, content="fixture\n"):
    path = root / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class JourneyImpactContract(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="journey-impact-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        tools = [RUNNER, REGISTRY]
        tools += [Path("harness/scripts/lib") / name for name in (
            "platform.sh", "harness_platform.py", "journey_impact.py", "stage_progress.py",
        )]
        for name in tools:
            write(self.root, name, (ROOT / name).read_text(encoding="utf-8"))
        write(self.root, ".gitignore", "/android/\n/ios/\n/.scratch/\n**/__pycache__/\n")
        self.common_base = baseline(self.root)
        self.app_bases = {}
        content = (ROOT / REGISTRY).read_text(encoding="utf-8")
        entries = re.split(r"(?m)^  - id:", content)[1:]
        for platform in EDITOR:
            source = ROOT / platform
            app = self.root / platform
            adapter = Path("harness/platform_adapter.py")
            for name in (adapter, adapter.with_name("app.json")):
                write(app, name, (source / name).read_text(encoding="utf-8"))
            write(app, ".gitignore", "**/__pycache__/\n")
            for entry in entries:
                if f"\n    platform: {platform}\n" in entry:
                    name = re.search(r"(?m)^    test_file: (.+)$", entry)[1]
                    write(app, name, (source / name).read_text(encoding="utf-8"))
            write(app, FOLDERS[platform])
            self.app_bases[platform] = baseline(app)

    def selection(self, platform, *options):
        env = {**os.environ, "HARNESS_PROJECT_ROOT": str(self.root / platform)}
        output = subprocess.run(
            ["bash", str(self.root / RUNNER), "--platform", platform,
             "--run-affected", "--dry-run", *options],
            cwd=self.root, env=env, text=True, capture_output=True,
        )
        self.assertEqual(output.returncode, 0, output.stdout + output.stderr)
        # Validation prints the full registry. Only inspect the actual execution section.
        return output.stdout.split("Journey selection from changed files:", 1)[1]

    def explicit_selection(self, platform):
        return self.selection(platform, "--app-base", self.app_bases[platform],
                              "--common-base", self.common_base)

    def test_untracked_editor_change_selects_only_editor_journeys(self):
        for platform in EDITOR:
            with self.subTest(platform=platform):
                write(self.root / platform, EDITOR[platform])
                result = self.explicit_selection(platform)
                self.assertIn(EDITOR[platform], result)
                self.assertIn(SELECTOR[platform], result)
                self.assertNotIn("J-SAMPLE-TABS-", result)
                self.assertNotIn("J-FOLDERS-SEARCH-MOVE-", result)

    def test_slice_receipts_supply_each_platform_baseline(self):
        workspace = self.root / ".scratch" / "fixture"
        receipts = []
        for platform, app_base in self.app_bases.items():
            receipts.append(json.dumps({
                "stage": "Verify Baseline", "status": "complete", "scope": "US-2",
                "platform": platform, "app_commit": app_base, "commit": self.common_base,
            }))
            write(self.root / platform, EDITOR[platform])
        write(workspace, "evidence/stage-receipts.jsonl", "\n".join(receipts))
        for platform in EDITOR:
            with self.subTest(platform=platform):
                result = self.selection(platform, "--feature-dir", str(workspace), "--slice", "US-2")
                self.assertIn(SELECTOR[platform], result)
                self.assertNotIn("Full journey suite", result)
                missing = self.selection(platform, "--feature-dir", str(workspace), "--slice", "US-3")
                self.assertIn("Full journey suite", missing)

    def test_journeys_do_not_start_before_implement_passes(self):
        workspace = self.root / ".scratch" / "fixture"
        write(workspace, "evidence/stage-receipts.jsonl", "")
        for platform in EDITOR:
            with self.subTest(platform=platform):
                result = subprocess.run(
                    ["bash", str(self.root / RUNNER), "--platform", platform, "--run-affected",
                     "--feature-dir", str(workspace), "--slice", "US-2"],
                    cwd=self.root, text=True, capture_output=True,
                    env={**os.environ, "HARNESS_PROJECT_ROOT": str(self.root / platform),
                         "HARNESS_IOS_DESTINATION": "platform=macOS"},
                )
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("no complete Implement receipt", result.stderr)

    def test_staged_rename_covers_both_mapped_areas(self):
        for platform in EDITOR:
            with self.subTest(platform=platform):
                app = self.root / platform
                (app / EDITOR[platform]).parent.mkdir(parents=True, exist_ok=True)
                git(app, "mv", FOLDERS[platform], EDITOR[platform])
                result = self.explicit_selection(platform)
                self.assertIn("J-FOLDERS-SEARCH-MOVE-", result)
                self.assertIn(SELECTOR[platform], result)
                self.assertIn("J-SAMPLE-TABS-", result)
                self.assertNotIn("J-AUTH-ENTRY-", result)

    def test_unmapped_path_and_shared_contract_trigger_full_suite(self):
        for platform in EDITOR:
            with self.subTest(platform=platform):
                app = self.root / platform
                write(app, EDITOR[platform])
                write(app, "SharedBuildConfig")
                result = self.explicit_selection(platform)
                self.assertIn("unmapped app change 'SharedBuildConfig'", result)
                self.assertIn("J-SAMPLE-TABS-", result)
                (app / "SharedBuildConfig").unlink()
        write(self.root, "sharedContracts/test-scenarios/new.json")
        for platform in EDITOR:
            with self.subTest(platform=platform):
                result = self.explicit_selection(platform)
                self.assertIn("shared inputs changed", result)
                self.assertIn("J-SAMPLE-TABS-", result)

    def test_invalid_baseline_and_empty_diff_trigger_full_suite(self):
        for platform in EDITOR:
            with self.subTest(platform=platform):
                empty = self.explicit_selection(platform)
                self.assertIn("no app changes found", empty)
                invalid = self.selection(platform, "--app-base", "missing-commit",
                                         "--common-base", self.common_base)
                self.assertIn("cannot establish the change set", invalid)
                self.assertIn("J-SAMPLE-TABS-", invalid)


if __name__ == "__main__":
    unittest.main()
