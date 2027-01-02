#!/usr/bin/env python3
"""Cross-platform UI verification tables must select and require the correct platform."""
import os
import importlib.util
import json
from pathlib import Path
import subprocess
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

    def test_component_usage_reads_changed_files_when_the_plan_lists_none(self):
        module.UI = module.ADAPTER = Adapter
        module.PLATFORM = 'ios'
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            workspace, app = root / '.scratch' / '2027-01-02-demo', root / 'ios'
            screens = app / Adapter.MAIN_SOURCE_DIR
            workspace.joinpath('evidence').mkdir(parents=True)
            screens.mkdir(parents=True)
            git = ['git', '-C', str(app), '-c', 'user.name=t', '-c', 'user.email=t@example.invalid']
            (screens / 'Old.swift').write_text('let old = SheetHeading("Old")')
            for args in (['init', '-q'], ['add', '-A'], ['commit', '-qm', 'base']):
                subprocess.run(git + args, check=True)
            base = subprocess.run(git + ['rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
            (workspace / 'evidence' / 'stage-receipts.jsonl').write_text(json.dumps(
                {'stage': 'Specify', 'status': 'complete', 'platform': 'ios', 'app_commit': base}) + '\n')

            # An unchanged file that calls the component does not count.
            (screens / 'New.swift').write_text('let new = Text("New")')
            with self.assertRaisesRegex(ValueError, 'no changed ios source file calls it'):
                module.validate_changed_component_usage(workspace, {'UI-01': {'SheetHeading'}}, app)
            (screens / 'New.swift').write_text('let new = SheetHeading("New")')
            module.validate_changed_component_usage(workspace, {'UI-01': {'SheetHeading'}}, app)

            # A registry display name stands for its symbol.
            module.validate_changed_component_usage(workspace, {'UI-01': {'Sheet heading'}}, app)
            # A call through an unchanged wrapper counts; another function in the wrapper's file does not.
            (screens / 'Row.swift').write_text(
                'struct ButtonRow: View { var body: some View { SheetCancelButton(x) } }\n'
                'struct Other: View { var body: some View { Text("x") } }\n')
            subprocess.run(git + ['add', '-A'], check=True)
            subprocess.run(git + ['commit', '-qm', 'row'], check=True)
            (workspace / 'evidence' / 'stage-receipts.jsonl').write_text(json.dumps(
                {'stage': 'Specify', 'status': 'complete', 'platform': 'ios', 'app_commit': subprocess.run(
                    git + ['rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()}) + '\n')
            (screens / 'New.swift').write_text('let new = Other()')
            with self.assertRaisesRegex(ValueError, 'no changed ios source file calls it'):
                module.validate_changed_component_usage(workspace, {'UI-01': {'Sheet cancel button'}}, app)
            (screens / 'New.swift').write_text('let new = ButtonRow()')
            module.validate_changed_component_usage(workspace, {'UI-01': {'Sheet cancel button'}}, app)

if __name__ == '__main__':
    unittest.main()
