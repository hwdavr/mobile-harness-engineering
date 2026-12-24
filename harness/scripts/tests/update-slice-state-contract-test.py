"""update-slice-state.py checks off a slice's tasks with commit hashes and moves the tracker row, and
refuses to run without the slice's commit record or complete exit-gate receipts."""
import os
import importlib.machinery
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(os.path.abspath(__file__)).parents[1] / "update-slice-state.py"
loader = importlib.machinery.SourceFileLoader("update_slice_state", str(SCRIPT))
spec = importlib.util.spec_from_loader("update_slice_state", loader)
uss = importlib.util.module_from_spec(spec)
loader.exec_module(uss)

TASKS = """# Tasks

## US-1 — First

- [x] T001 done — android aaaaaaa
- [ ] T002 open
  - sub detail

## US-2 — Second

- [ ] T003 open
"""

PRODUCT = """# Product

<!-- HARNESS_TRACKER_START -->
| ID | Name | Workspace | Status | Updated | Notes |
|---|---|---|---|---|---|
| feat | Feature | [w](w) | In Progress | 2026-01-01 | note |
| other | Other | [w](w) | Complete | 2026-01-01 | note |
<!-- HARNESS_TRACKER_END -->
"""


class UpdateSliceStateTest(unittest.TestCase):
    def test_ticks_only_the_slice_and_appends_hashes_once(self):
        suffix = " — android 1234567, ios 89abcde"
        once = uss.tick_tasks(TASKS, "US-1", suffix)
        self.assertIn("- [x] T002 open — android 1234567, ios 89abcde\n", once)
        self.assertIn("- [x] T001 done — android aaaaaaa\n", once)  # already checked: untouched
        self.assertIn("- [ ] T003 open\n", once)
        self.assertEqual(once, uss.tick_tasks(once, "US-1", suffix))

    def test_commit_suffix_lists_app_commits_only(self):
        records = {"common": {"commit": "c" * 40}, "android": {"commit": "a" * 40}, "ios": {"commit": "b" * 40}}
        self.assertEqual(uss.commit_suffix(records), " — android aaaaaaa, ios bbbbbbb")
        self.assertEqual(uss.commit_suffix({"common": {"commit": "c" * 40}}), "")

    def test_target_status_waits_for_the_other_slices(self):
        self.assertEqual(uss.target_status({"US-1": "passing", "US-2": "not_started"}, "US-1"), "In Progress")
        self.assertEqual(uss.target_status({"US-1": "passing", "US-2": "passing"}, "US-2"), "To be reviewed")
        self.assertEqual(uss.target_status({"US-1": "not_started"}, "US-1"), "To be reviewed")

    def test_tracker_row_changes_only_when_in_flight(self):
        text, changed = uss.set_tracker(PRODUCT, "feat", "To be reviewed", "2026-12-20")
        self.assertTrue(changed)
        self.assertIn("| feat | Feature | [w](w) | To be reviewed | 2026-12-20 | note |", text)
        self.assertIn("| other | Other | [w](w) | Complete | 2026-01-01 | note |", text)
        self.assertEqual((text, False), uss.set_tracker(text, "feat", "To be reviewed", "2026-12-21"))
        with self.assertRaises(ValueError):
            uss.set_tracker(PRODUCT, "other", "To be reviewed", "2026-12-20")
        with self.assertRaises(ValueError):
            uss.set_tracker(PRODUCT, "missing", "In Progress", "2026-12-20")

    def test_never_sets_human_review(self):
        for statuses in ({"US-1": "passing"}, {"US-1": "passing", "US-2": "passing"}, {"US-1": "blocked", "US-2": "passing"}):
            self.assertNotEqual(uss.target_status(statuses, "US-1"), "To be human reviewed")

    def test_cli_refuses_without_commit_record(self):
        with tempfile.TemporaryDirectory() as directory:
            ws = Path(directory) / ".scratch" / "2026-12-20-feat"
            ws.mkdir(parents=True)
            (ws / "tasks.md").write_text(TASKS)
            result = subprocess.run([sys.executable, str(SCRIPT), str(ws), "--slice", "US-1"],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("has no commit record", result.stderr)
            self.assertEqual((ws / "tasks.md").read_text(), TASKS)


if __name__ == "__main__":
    unittest.main()
