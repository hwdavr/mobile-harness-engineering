#!/usr/bin/env python3
"""The harness stays independent of the example app, and init-project.py creates a usable blank project."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]  # the shared harness, also when run through a project's link
INIT = ROOT / "harness/scripts/init-project.py"
ANDROID = json.loads((ROOT / "platforms/android/harness/app.json").read_text(encoding="utf-8"))
IOS = json.loads((ROOT / "platforms/ios/harness/app.json").read_text(encoding="utf-8"))
NAMES = (ANDROID["app_package"], ANDROID["app_package"].replace(".", "\\."), ANDROID["app_package"].replace(".", "/"),
         IOS["app_target"])


def run(output, package="com.acme.tasks", target="AcmeTasks"):
    return subprocess.run([sys.executable, str(INIT), "--output", str(output), "--name", "Acme Tasks",
                           "--android-package", package, "--ios-target", target,
                           "--harness-url", "https://example.com/harness.git"], capture_output=True, text=True)


def harness_files(repo):
    listed = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--cached", "--others", "--exclude-standard",
                             "--", "harness", ".agents", "platforms/*/harness/*", "platforms/*/.agents/*"], check=True, capture_output=True, text=True).stdout
    return [name for name in listed.split("\0") if name and (repo / name).is_file()]


class ProjectSetup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="project-setup-")
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name).resolve() / "acme"

    def test_harness_code_reads_app_names_from_app_json(self):
        # Tests, their fixtures and eval records may use the example app; app.json is where its names belong.
        exempt = ("harness/scripts/tests/", "harness/scripts/fixtures/", "harness/ast-checker/Tests/", "harness/evals/",
                  "harness/app.json")
        found = [f"{name}: {app}" for name in harness_files(ROOT)
                 if not name.split("/", 2)[-1 if name.startswith("platforms/") else 0].startswith(exempt)
                 and not name.startswith(exempt)
                 for app in NAMES if app in (ROOT / name).read_bytes().decode("utf-8", "ignore")]
        self.assertEqual(found, [])

    def test_new_project_uses_its_own_names_and_starts_empty(self):
        result = run(self.output)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads((self.output / "android/harness/app.json").read_text())["app_package"], "com.acme.tasks")
        self.assertIn("AcmeTasks.xcodeproj", (self.output / "ios/AGENTS.md").read_text())
        self.assertEqual([p.name for p in (self.output / "docs/product/requirements").iterdir()], ["README.md"])
        for example in ("docs/changes", "UX/claude-design", "sharedContracts/test-scenarios"):
            self.assertFalse((self.output / example).exists(), example)
        self.assertNotIn("{{PRODUCT}}", (self.output / "UX/design-system/README.md").read_text())

    def test_starter_api_contract_asks_for_the_first_endpoint(self):
        self.assertEqual(run(self.output).returncode, 0)
        read = ("import sys; sys.path.insert(0, 'harness/scripts/lib'); import openapi_contract as oc; "
                "from pathlib import Path; oc.Contract(Path('sharedContracts/openapi.yaml'))")
        result = subprocess.run([sys.executable, "-c", read], cwd=self.output, capture_output=True, text=True)
        self.assertIn("defines no paths", result.stderr)

    def test_new_project_waits_for_an_approved_product(self):
        self.assertEqual(run(self.output).returncode, 0)
        gate = ["bash", "harness/scripts/check-feature-lifecycle.sh"]
        blocked = subprocess.run(gate, cwd=self.output, capture_output=True, text=True)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("requires a recorded approval", blocked.stdout + blocked.stderr)
        product = self.output / "docs/product/product.md"
        header = "|---|---|---|---|---|---|---|\n"
        text = product.read_text().replace("<approver>, <YYYY-MM-DD>", "test, 2026-01-01")
        text = text.replace("<User problem and intended product outcome>", "Plan tasks.")
        text = text.replace("<First release outcomes and required capabilities>", "Create tasks.")
        text = text.replace(header, header + "| tasks | Tasks | P1 | Both | None | M1 | Users create tasks |\n", 1)
        product.write_text(text)
        ready = subprocess.run(gate, cwd=self.output, capture_output=True, text=True)
        self.assertEqual(ready.returncode, 0, ready.stdout + ready.stderr)

    def test_a_name_that_contains_the_example_name_is_replaced_once(self):
        result = run(self.output, package=ANDROID["app_package"] + "2", target=IOS["app_target"] + "Two")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f"{IOS['app_target']}Two.xcodeproj", (self.output / "ios/AGENTS.md").read_text())

    def test_existing_files_and_this_repository_are_never_written(self):
        self.output.mkdir()
        (self.output / "keep.txt").write_text("mine")
        self.assertEqual(run(self.output).returncode, 2)
        self.assertEqual([p.name for p in self.output.iterdir()], ["keep.txt"])
        inside = ROOT / "new-project-must-not-exist"
        self.assertEqual(run(inside).returncode, 2)
        self.assertFalse(inside.exists())


    def test_new_project_uses_the_shared_harness_through_links(self):
        self.assertEqual(run(self.output).returncode, 0)
        for name in ("harness", ".agents", "android/harness/scripts", "ios/harness/platform_adapter.py"):
            self.assertTrue((self.output / name).is_symlink() and (self.output / name).exists(), name)
        index = subprocess.run(["git", "ls-files", "-s", "harness-core"], cwd=self.output, capture_output=True, text=True)
        self.assertTrue(index.stdout.startswith("160000 "), index.stdout)
        root = "import harness_platform as h; print(h.COMMON_ROOT); print(h.load('ios').APP_TARGET)"
        found = subprocess.run([sys.executable, "-B", "-c", f"import sys; sys.path.insert(0, 'harness/scripts/lib'); {root}"],
                               cwd=self.output, capture_output=True, text=True)
        self.assertEqual(found.stdout.split(), [str(self.output), "AcmeTasks"], found.stderr)

    def test_linking_never_replaces_real_files(self):
        self.assertEqual(run(self.output).returncode, 0)
        (self.output / "harness").unlink()
        (self.output / "harness").mkdir()
        (self.output / "harness/mine.txt").write_text("mine")
        (self.output / ".agents").unlink()
        script = self.output / "harness-core/harness/scripts/link-project.py"
        result = subprocess.run([sys.executable, str(script), "--project", str(self.output)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("harness is a real folder", result.stderr)
        self.assertEqual((self.output / "harness/mine.txt").read_text(), "mine")
        self.assertFalse((self.output / ".agents").exists())


if __name__ == "__main__":
    unittest.main()
