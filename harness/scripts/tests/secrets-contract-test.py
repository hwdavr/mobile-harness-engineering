#!/usr/bin/env python3
"""Contract test for check-secrets.py. Needs git and gitleaks.

Invariant: a secret in a new commit, an uncommitted file or, with --history, any commit of the project or its
submodules is never a pass unless the user accepted it, and no output contains it. Files that git ignores are
never read. A missing tool, an incomplete history and an invalid exception fail.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(os.path.abspath(__file__)).parents[1]
CHECK = SCRIPTS / "check-secrets.py"
# Joined here so that this file holds no key of its own.
KEY = "ghp" + "_" + "x7Kq2MvR9tLw4ZbN8cYd3HfJ6sPg1AeU5iTo"
OTHER = "ghp" + "_" + "Q8nB3xVt6RmZ1kLw9DyH4cJf7GsP2aEu5TiO"


class SecretsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="secrets-")
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name).resolve()
        self.root = base / "project"
        self.repo(self.root)
        self.app = self.root / "android"
        self.repo(self.app)
        self.git(self.root, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.git(self.app, "update-ref", "refs/remotes/origin/main", "HEAD")

    def git(self, repo, *args):
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                               "-c", "commit.gpgsign=false", *args], check=True, capture_output=True, text=True).stdout

    def repo(self, path):
        path.mkdir(parents=True)
        self.git(path, "init", "-q")
        (path / ".gitignore").write_text("local.properties\nandroid/\n")
        self.commit(path)

    def commit(self, repo):
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-qm", "change")

    def check(self, *args, **env):
        done = subprocess.run([sys.executable, str(CHECK), *args], capture_output=True, text=True,
                              env={**os.environ, "HARNESS_PROJECT_ROOT": str(self.root), **env})
        output = done.stdout + done.stderr
        self.assertNotIn("Traceback", output)
        for key in (KEY, OTHER):
            self.assertNotIn(key[4:20], output, "a secret was printed")
        return done.returncode, output

    def passes(self, *args):
        code, output = self.check(*args)
        self.assertEqual(code, 0, output)
        return output

    def fails(self, wanted, *args, **env):
        code, output = self.check(*args, **env)
        self.assertEqual(code, 1, output)
        self.assertIn(wanted, output)
        return output

    def secret(self, repo, name="Config.kt", key=KEY):
        (repo / name).write_text(f'val token = "{key}"\n')

    def test_clean_repositories_pass_and_ignored_files_are_not_read(self):
        self.secret(self.app, "local.properties")
        output = self.passes()
        self.assertIn("android", output)
        self.passes("--history")

    def test_secrets_are_found_wherever_a_push_could_publish_them(self):
        self.secret(self.app)
        self.fails("android/Config.kt")  # untracked
        self.git(self.app, "add", "-A")
        self.fails("android/Config.kt")  # staged
        self.commit(self.app)
        self.fails("android/Config.kt")  # committed, not pushed
        (self.app / "Config.kt").write_text("val token = BuildConfig.TOKEN\n")
        self.commit(self.app)
        self.fails("android/Config.kt")  # deleted later, still in an unpushed commit
        self.git(self.app, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.passes()
        self.fails("android/Config.kt", "--history")

    def test_suppressions_in_the_repository_do_not_count(self):
        (self.app / "Config.kt").write_text(f'val token = "{KEY}" // gitleaks:allow\n')
        (self.app / ".gitleaks.toml").write_text('[allowlist]\npaths = [".*"]\n')
        self.commit(self.app)
        commit = self.git(self.app, "rev-parse", "HEAD").strip()
        for name in (self.app, self.root):
            (name / ".gitleaksignore").write_text(f"{commit}:Config.kt:github-pat:1\n")
        self.fails("android/Config.kt")

    def accept(self, identifier, **changes):
        entry = {"id": identifier, "reason": "test key", "approved": "user, 2026-12-27", "until": "2999-01-01", **changes}
        (self.app / "security-exceptions.json").write_text(json.dumps({"accepted": [entry]}))

    def test_only_an_exact_unexpired_exception_is_accepted(self):
        self.secret(self.app)
        identifier = re.search(r"secret:\S+", self.fails("android/Config.kt")).group()
        self.accept(identifier)
        self.assertIn("1 accepted", self.passes())
        self.commit(self.app)
        self.assertIn("accepted", self.passes())
        self.accept(identifier, until="2026-01-01")
        self.fails("expired on 2026-01-01")
        for field in ("reason", "approved", "until"):
            self.accept(identifier, **{field: ""})
            self.fails("security-exceptions.json")
        self.accept(identifier)
        self.secret(self.app, key=OTHER)
        self.fails("android/Config.kt")  # another secret in the same file is not covered
        (self.app / "security-exceptions.json").write_text("{")
        self.fails("security-exceptions.json")

    def test_a_check_that_cannot_run_is_not_a_pass(self):
        tools = Path(self.temp.name) / "bin"
        tools.mkdir()
        git = subprocess.run(["which", "git"], capture_output=True, text=True, check=True).stdout.strip()
        (tools / "git").symlink_to(git)
        self.fails("gitleaks is not installed", PATH=str(tools))
        (tools / "gitleaks").write_text("#!/bin/sh\nexit 3\n")
        (tools / "gitleaks").chmod(0o755)
        self.fails("gitleaks could not scan", PATH=f"{tools}:/bin:/usr/bin")
        head = self.git(self.app, "rev-parse", "HEAD")
        (self.app / ".git/shallow").write_text(head)
        self.fails("incomplete history", "--history")


if __name__ == "__main__":
    unittest.main(verbosity=1)
