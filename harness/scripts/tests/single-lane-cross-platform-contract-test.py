#!/usr/bin/env python3
"""Shared acceptance plans select the target platform without dropping coverage."""
import os
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

script = Path(os.path.abspath(__file__)).parents[1] / 'check-single-lane-traceability.py'
spec = importlib.util.spec_from_file_location('single_lane', script)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class Adapter:
    def __init__(self, platform): self.platform = platform
    def single_lane_target(self, test_id, filename, method):
        return None if filename == self.platform else 'wrong platform target'
    def single_lane_command_error(self, *args): return None

class CrossPlatform(unittest.TestCase):
    def test_platform_sections_and_missing_section(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            header = module.HEADER + '\n|---|---|---|---|---|---|---|---|\n'
            def section(platform):
                return f'## Acceptance Test Cases — {platform}\n\n' + header + f'| TC-01 | AC-001 | UI | {platform}#test | N/A — no API | launch | visible | run |\n'
            plan = root / 'test-plan.md'
            plan.write_text(section('android') + '\n' + section('ios'))
            for platform in ('android', 'ios'):
                with patch.object(module.harness_platform, 'pop_platform', return_value=(platform, [folder, '--planning', folder])), patch.object(module.harness_platform, 'load', return_value=Adapter(platform)):
                    module.main([])
            plan.write_text(section('android'))
            with patch.object(module.harness_platform, 'pop_platform', return_value=('ios', [folder, '--planning', folder])), patch.object(module.harness_platform, 'load', return_value=Adapter('ios')):
                with self.assertRaises(SystemExit): module.main([])

    def test_bug_fix_reads_summary_tests(self):
        """Without test-plan.md a bug fix's acceptance rows are summary.md '## Tests[ — platform]'."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            header = module.HEADER + '\n|---|---|---|---|---|---|---|---|\n'
            def section(platform):
                return f'## Tests — {platform}\n\n' + header + f'| TC-01 | AC-001 | UI | {platform}#test | N/A — no API | launch | visible | run |\n'
            summary = root / 'summary.md'
            summary.write_text('# Summary\n\n' + section('android') + '\n' + section('ios') + '\n## Test Evidence — android\n')
            for platform in ('android', 'ios'):
                with patch.object(module.harness_platform, 'pop_platform', return_value=(platform, [folder, '--planning', folder])), patch.object(module.harness_platform, 'load', return_value=Adapter(platform)):
                    module.main([])
            summary.write_text('# Summary\n')
            with patch.object(module.harness_platform, 'pop_platform', return_value=('ios', [folder, '--planning', folder])), patch.object(module.harness_platform, 'load', return_value=Adapter('ios')):
                with self.assertRaises(SystemExit) as raised: module.main([])
            self.assertIn("summary.md is missing the '## Tests' acceptance table", str(raised.exception))

if __name__ == '__main__': unittest.main()
