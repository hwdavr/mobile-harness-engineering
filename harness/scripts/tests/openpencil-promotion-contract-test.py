#!/usr/bin/env python3
"""Exercise hash guards, canonical evidence refresh and UX gate ordering."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
RUNNER = SCRIPTS / "design_adapters/promote_openpencil.py"

OPENPENCIL = '''#!/usr/bin/env python3
import json, os, re, sys
from pathlib import Path

action, source = sys.argv[1:3]
assert source == "UX/App.fig"
assert Path(source).read_bytes() == b"reviewed candidate"
print(f"openpencil {action}: full diagnostic", file=sys.stderr)
if action == "export":
    if os.environ.get("PROMOTION_FAILURE") == "export":
        sys.exit(17)
    Path(sys.argv[sys.argv.index("-o") + 1]).write_bytes(b"fresh rendered image")
elif action == "eval":
    if os.environ.get("PROMOTION_FAILURE") == "layout":
        sys.exit(18)
    script = sys.stdin.read()
    node = re.search(r'getNodeById\\("([^\"]+)"\\)', script).group(1)
    frame = {"id": node, "name": "Frame", "type": "FRAME", "path": "Frame",
             "x": 0, "y": 0, "width": 390, "height": 844}
    print(json.dumps(json.dumps({"parentType": "PAGE", "nodes": [frame]})))
'''

GATE = '''#!/usr/bin/env bash
set -eu
test "$1" = --platform
test "$3 $4" = "harness-planning ux-design"
test -f "$5/design/mockup_edit.layout.json"
test -f "$5/design/mockup_view.layout.json"
grep -q 'UX/App.fig' "$5/UI_contract.md"
printf '%s\\n' "$2" >> gate-order.txt
echo "$2 gate: full diagnostic"
if [ "${PROMOTION_FAILURE:-}" = "gate-$2" ]; then exit 19; fi
'''

CONTRACT = '''# UI Contract

**Reference status**: Approved — user, 2027-01-01

## Screen States

| Platform | Screen | State ID | Design source | Design node ID | Design node role | Design image |
|---|---|---|---|---|---|---|
| android | Editor | edit | `UX/App.candidate.fig` | 1:2 | screen-frame | design/mockup_edit.png |

| ios | Editor | view | UX/App.fig | 1:3 | screen-frame | design/mockup_view.png |

## Research Decisions

The review copy is UX/App.candidate.fig.
'''


class PromotionTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="openpencil-promotion-test-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.workspace = self.root / ".scratch/2027-01-01-promote"
        (self.workspace / "design").mkdir(parents=True)
        self.contract = self.workspace / "UI_contract.md"
        self.contract.write_text(CONTRACT)
        self.source = self.root / "UX/App.fig"
        self.source.parent.mkdir()
        self.source.write_bytes(b"original source")
        self.source.chmod(0o640)
        self.candidate = self.root / "UX/App.candidate.fig"
        self.candidate.write_bytes(b"reviewed candidate")
        self.source_hash = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.candidate_hash = hashlib.sha256(self.candidate.read_bytes()).hexdigest()
        (self.root / "UX/design-tool.json").write_text(json.dumps({"tool": "openpencil", "source": "UX/App.fig"}))
        adapter_dir = self.root / "harness/scripts/design_adapters"
        adapter_dir.mkdir(parents=True)
        (adapter_dir / "openpencil_layout.py").symlink_to(SCRIPTS / "design_adapters/openpencil_layout.py")
        (adapter_dir.parent / "check-stage-artifacts.sh").write_text(GATE)
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        fake_cli = bin_dir / "openpencil"
        fake_cli.write_text(OPENPENCIL)
        fake_cli.chmod(0o755)
        self.env = dict(os.environ, PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
        self.logs = self.workspace / "evidence/openpencil-promotion"

    def invoke(self, failure="", platforms=("android", "ios")):
        command = [sys.executable, str(RUNNER), str(self.workspace), "--source", "UX/App.fig",
                   "--source-sha256", self.source_hash, "--candidate", "UX/App.candidate.fig",
                   "--candidate-sha256", self.candidate_hash]
        for platform in platforms:
            command.extend(["--platform", platform])
        return subprocess.run(command, cwd=self.root, env=dict(self.env, PROMOTION_FAILURE=failure),
                              capture_output=True, text=True, check=False)

    def assert_failed(self, result, message):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(message, result.stderr)

    def test_changed_candidate_leaves_canonical_intact(self):
        self.candidate.write_bytes(b"changed candidate")
        self.assert_failed(self.invoke(), "candidate SHA-256 differs")
        self.assertEqual(self.source.read_bytes(), b"original source")
        self.assertFalse(self.logs.exists())

    def test_changed_canonical_leaves_both_files_intact(self):
        self.source.write_bytes(b"changed canonical")
        self.assert_failed(self.invoke(), "canonical SHA-256 differs")
        self.assertEqual(self.source.read_bytes(), b"changed canonical")
        self.assertEqual(self.candidate.read_bytes(), b"reviewed candidate")

    def test_unapproved_contract_or_missing_platform_blocks_promotion(self):
        self.contract.write_text(CONTRACT.replace("Approved — user, 2027-01-01", "Awaiting approval"))
        self.assert_failed(self.invoke(), "record explicit design approval")
        self.contract.write_text(CONTRACT)
        self.assert_failed(self.invoke(platforms=("android",)), "pass each platform")
        self.assertEqual(self.source.read_bytes(), b"original source")

    def test_export_and_layout_failures_keep_candidate_and_allow_resume(self):
        self.assert_failed(self.invoke("export"), "Export mockup_edit.png exited 17")
        self.assert_failed(self.invoke("layout"), "Extract layout for mockup_edit.png exited 1")
        self.assertIn("openpencil eval: full diagnostic", (self.logs / "exports.log").read_text())
        self.assertEqual(self.contract.read_text(), CONTRACT)
        self.assertFalse((self.root / "gate-order.txt").exists())
        self.assertEqual(self.candidate.read_bytes(), b"reviewed candidate")
        resumed = self.invoke()
        self.assertEqual(resumed.returncode, 0, resumed.stdout + resumed.stderr)

    def test_gate_failure_is_visible_and_keeps_candidate(self):
        (self.workspace / "design/mockup_edit.png").write_bytes(b"approved review image")
        self.assert_failed(self.invoke("gate-ios"), "ios UX gate exited 19")
        self.assertEqual((self.root / "gate-order.txt").read_text(), "android\nios\n")
        self.assertIn("ios gate: full diagnostic", (self.logs / "ux-ios.log").read_text())
        self.assertTrue(self.candidate.is_file())
        resumed = self.invoke()
        self.assertEqual(resumed.returncode, 0, resumed.stdout + resumed.stderr)
        self.assertIn("0 PNG byte matches", resumed.stdout)

    def test_success_updates_only_state_source_refs_and_refreshes_every_layout(self):
        (self.workspace / "design/mockup_edit.png").write_bytes(b"fresh rendered image")
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.source.read_bytes(), self.candidate.read_bytes())
        self.assertEqual(self.source.stat().st_mode & 0o777, 0o640)
        self.assertEqual(self.contract.read_text(), CONTRACT.replace("`UX/App.candidate.fig`", "UX/App.fig"))
        for state, node in (("edit", "1:2"), ("view", "1:3")):
            image = self.workspace / f"design/mockup_{state}.png"
            self.assertEqual(image.read_bytes(), b"fresh rendered image")
            layout = json.loads(image.with_suffix(".layout.json").read_text())
            self.assertEqual(layout["frame"]["id"], node)
            self.assertEqual(layout["source"], "UX/App.fig")
            self.assertEqual(layout["source_sha256"], self.candidate_hash)
        self.assertEqual((self.root / "gate-order.txt").read_text(), "android\nios\n")
        self.assertIn("2 canonical exports and layouts", result.stdout)
        self.assertIn("1 PNG byte matches", result.stdout)
        self.assertNotIn("full diagnostic", result.stdout)
        self.assertIn("openpencil export: full diagnostic", (self.logs / "exports.log").read_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
