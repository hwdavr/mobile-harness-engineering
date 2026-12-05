"""Commit recording rejects missing commits and uncommitted edits, but permits later slices."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS / "lib"))
from slice_commits import git, validate
from stage_progress import append_receipt, ProgressError


class SliceCommitTest(unittest.TestCase):
    def test_commit_completion_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ws = root / ".scratch" / "2026-12-05-example"
            ws.mkdir(parents=True)
            receipts = []
            for name in ("common", "android", "ios"):
                repo = root if name == "common" else root / name
                repo.mkdir(exist_ok=True)
                if name == "common":
                    (repo / ".gitignore").write_text(".scratch/\n")
                git(repo, "init")
                git(repo, "config", "user.email", "test@example.invalid")
                git(repo, "config", "user.name", "Test")
                (repo / "owned.txt").write_text("before")
                git(repo, "add", "owned.txt")
                if name == "common":
                    git(repo, "add", ".gitignore")
                git(repo, "commit", "-m", "baseline")
                base = git(repo, "rev-parse", "HEAD")
                receipts.append({"stage": "Orient", "status": "complete", "scope": "US-1",
                                 "platform": "" if name == "common" else name,
                                 "commit": base, "app_commit": base})
            path = ws / "evidence" / "stage-receipts.jsonl"
            path.parent.mkdir()
            path.write_text("".join(json.dumps(r) + "\n" for r in receipts))
            workspace_record = ws / "evidence" / "workspace-record.md"
            workspace_record.write_text("approved slice record\n")
            with self.assertRaisesRegex(ValueError, "no commit record"):
                validate(ws, "US-1", receipts)
            for stage in ("Update State", "Clean Exit"):
                with self.assertRaises(ProgressError):
                    append_receipt(ws, stage, "complete", scope="US-1")
            for name in ("common", "android", "ios"):
                repo = root if name == "common" else root / name
                (repo / "owned.txt").write_text("after")
                (repo / "unrelated.txt").write_text("keep staged")
                git(repo, "add", "unrelated.txt")
                commit_path = (workspace_record.relative_to(root).as_posix()
                               if name == "common" else "owned.txt")
                if name == "common":
                    ignored = subprocess.run(["git", "-C", str(repo), "check-ignore", "-q", commit_path])
                    self.assertEqual(ignored.returncode, 0, "fixture must exercise an ignored workspace path")
                result = subprocess.run([sys.executable, str(SCRIPTS / "commit-slice.py"), str(ws),
                                         "--slice", "US-1", "--repository", name,
                                         "--message", "slice", "--path", commit_path], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(git(repo, "diff", "--cached", "--name-only"), "unrelated.txt")
                if name != "ios":
                    with self.assertRaisesRegex(ValueError, "missing its .* commit"):
                        validate(ws, "US-1", receipts)
            validate(ws, "US-1", receipts)
            append_receipt(ws, "Update State", "complete", scope="US-1")
            android = root / "android"
            (android / "owned.txt").write_text("later slice update")
            git(android, "add", "owned.txt")
            git(android, "commit", "-m", "later slice update")
            validate(ws, "US-1", receipts)
            (android / "owned.txt").write_text("uncommitted update")
            with self.assertRaisesRegex(ValueError, "changes after"):
                validate(ws, "US-1", receipts)


if __name__ == "__main__":
    unittest.main()
