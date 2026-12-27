#!/usr/bin/env python3
"""Cross-platform UI verification tables must select and require the correct platform."""
import os
import importlib.util
from pathlib import Path
import tempfile
import unittest

script = Path(os.path.abspath(__file__)).parents[1] / 'check-ui-contract.py'
spec = importlib.util.spec_from_file_location('ui_contract', script)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class Adapter:
    MAIN_SOURCE_DIR = 'NotesTakingAppiOS'

    @staticmethod
    def review_target_error(stage, review, command):
        return None if review.startswith(module.PLATFORM) else 'wrong review platform'
    structural_target_error = target_command_error = structural_runner_error = staticmethod(lambda *args: None)

class CrossPlatformTables(unittest.TestCase):
    def test_platform_selection_and_missing_table(self):
        module.UI = Adapter
        header = '| Stage ID | Review capture (test#method) | Structural check (test#method) | Command |\n|---|---|---|---|\n'
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'test-plan.md'
            android = '## UI State Verification — android\n\n' + header + '| UI-01 | android-review | android-structure | run |\n'
            ios = '## UI State Verification — ios\n\n' + header + '| UI-01 | ios-review | ios-structure | run |\n'
            path.write_text(android + '\n' + ios)
            for platform in ('android', 'ios'):
                module.PLATFORM = platform
                self.assertEqual(module.verification_targets(path, {'UI-01'}, path.parent)['UI-01']['review'], platform + '-review')
            path.write_text(android)
            module.PLATFORM = 'ios'
            with self.assertRaisesRegex(ValueError, 'missing ## UI State Verification — ios'):
                module.verification_targets(path, {'UI-01'}, path.parent)

    def test_component_usage_accepts_planned_ui_directory(self):
        module.UI = Adapter
        module.ADAPTER = Adapter
        module.PLATFORM = 'ios'
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            previews = root / 'NotesTakingAppiOS' / 'ReviewPreviews'
            previews.mkdir(parents=True)
            (previews / 'FolderReviewPreviews.swift').write_text('func preview() { SheetHeading("Folders") }')
            plan = root / 'implementation-plan.md'
            plan.write_text('''# Implementation Plan

### Project Structure

| Layer | Files affected | Change type |
|---|---|---|
| UI | `ios/NotesTakingAppiOS/ReviewPreviews/` | modify |
''')

            module.validate_component_usage(plan, {'UI-01': {'SheetHeading'}}, root)

    def test_component_usage_rejects_empty_planned_ui_directory(self):
        module.UI = Adapter
        module.ADAPTER = Adapter
        module.PLATFORM = 'ios'
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            previews = root / 'NotesTakingAppiOS' / 'ReviewPreviews'
            previews.mkdir(parents=True)
            (previews / 'README.md').write_text('No preview sources here.')
            plan = root / 'implementation-plan.md'
            plan.write_text('''# Implementation Plan

### Project Structure

| Layer | Files affected | Change type |
|---|---|---|
| UI | `ios/NotesTakingAppiOS/ReviewPreviews/` | modify |
''')

            with self.assertRaisesRegex(ValueError, 'contains no ios source files'):
                module.validate_component_usage(plan, {'UI-01': {'SheetHeading'}}, root)

if __name__ == '__main__':
    unittest.main()
