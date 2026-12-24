#!/usr/bin/env python3
"""Contract-first UX: the UI state inventory precedes Pen design, completed references and
registered components precede planning, and UX never edits the approved intent, design, or spec deltas."""
import os
from pathlib import Path

# Ported from the ios app: exercises the common gates with --platform ios.
import os as _os  # noqa: E402
_os.environ['HARNESS_PLATFORM'] = 'ios'
APP_ROOT = Path(os.path.abspath(__file__)).parents[5].resolve() / 'ios'

import sys  # noqa: E402
# iOS target names come from ios/harness/platform_adapter.py; this test never hardcodes them.
sys.path.insert(0, str(Path(os.path.abspath(__file__)).parents[3] / "lib"))
import harness_platform  # noqa: E402
_IOS = harness_platform.load("ios")
APP_TARGET, UNIT_TEST_TARGET, UI_TEST_TARGET = _IOS.APP_TARGET, _IOS.UNIT_TEST_TARGET, _IOS.UI_TEST_TARGET
import struct
import subprocess
import tempfile
import sys
import zlib

def _common_root() -> Path:
    """The common harness (mobile-harness-engineering) sits two levels above this app."""
    override = os.environ.get("HARNESS_COMMON_ROOT")
    return Path(override) if override else Path(os.path.abspath(__file__)).parents[5].resolve()


sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent))
sys.path.insert(1, str(_common_root() / "harness/scripts/tests"))
from design_layout_fixture import write_layout  # noqa: E402

ROOT = Path(os.path.abspath(__file__)).parents[5].resolve()
GATE = ROOT / "harness/scripts/check-stage-artifacts.sh"
RULES = ("ARCH", "IMPL", "TEST", "SUI", "L10N", "NAV", "API", "OBS", "ANL", "SEC")


def run_gate(project, stage, workspace, expected=None):
    result = subprocess.run(["bash", str(GATE), "harness-planning", stage, str(workspace)], cwd=project,
                            env={**os.environ, "HARNESS_PROJECT_ROOT": str(project)}, text=True, capture_output=True)
    output = result.stdout + result.stderr
    if expected is None:
        assert result.returncode == 0, output
    else:
        assert result.returncode != 0, f"unexpected pass: {stage}\n{output}"
        assert expected in output, output
    return output


def png(path, width, height):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + b"\xff\xff\xff" * width for _ in range(height))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


INTENT = "# editor-save — Save from the editor\n\n**Status**: Approved — user, 2026-11-09\n\n## Problem\n\nNo save.\n"
DELTA = """## ADDED Requirements

### Requirement: FR-001 Save button
The app SHALL let users save from the editor.

#### Scenario: AC-001 Save an edited note
- **GIVEN** an edited note
- **WHEN** Save is tapped
- **THEN** the note is persisted
"""
UI_SCOPE = "\n**UI scope**: Yes — Editor\n"
HEADER = ("| Screen | State ID | Design source | Design node ID | Design node role | Design image | Viewport | "
          "Required regions | State controls | Reused components | Runtime fixture | Plan stage |\n|" + "---|" * 12 + "\n")


def contract(design, components="`SaveButton`", state="ready"):
    return ("# UI Contract\n\nProject design system: `UX/design-system/README.md`\n\n## Screen States\n\n" + HEADER +
            f"| Editor | {state} | {design} | 430x932 | primary-content; state-controls; persistent-controls | "
            f"Save button enabled | {components} | ready-fixture | UI-01 |\n")


with tempfile.TemporaryDirectory(prefix="ux-design-stage-") as temporary:
    project = Path(temporary)
    workspace = project / ".scratch/2026-11-09-editor-save"
    (workspace / "design").mkdir(parents=True)
    (project / "docs/product/requirements").mkdir(parents=True)
    requirement = project / "docs/product/requirements/editor.md"
    requirement.write_text("# Editor\n\n## Requirements\n\nNone yet.\n")
    (workspace / "specs").mkdir()
    (workspace / "intent.md").write_text(INTENT)
    (workspace / "specs/editor.md").write_text(DELTA)
    (workspace / "intent.md").write_text(INTENT + UI_SCOPE)
    approved = [workspace / "intent.md", workspace / "specs/editor.md"]
    (project / "UX/design-system").mkdir(parents=True)
    (project / "UX/design-system/README.md").write_text("# Design System\n")
    (project / "UX/design-system/components.md").write_text(
        "# Design System\n\n### iOS Component Registry\n\n"
        "| Component | Pen component | SwiftUI view | Required accessibilityIdentifier | Wraps SwiftUI |\n|---|---|---|---|---|\n"
        f"| SaveButton | comp/save | {APP_TARGET}/Views/Components/SaveButton.swift | save_button | Button |\n")
    (project / "docs/product/product.md").write_text(
        "<!-- HARNESS_TRACKER_START -->\n| ID | Feature | Workspace | Status | Updated | Notes |\n|---|---|---|---|---|---|\n"
        "| editor-save | Save | [.scratch/2026-11-09-editor-save/](../../.scratch/2026-11-09-editor-save/) | Planning | 2026-11-09 | ui |\n"
        "<!-- HARNESS_TRACKER_END -->\n")
    (workspace / "summary.md").write_text("# Summary\n")
    run_gate(project, "specify", workspace)
    approved_block = [path.read_text() for path in approved]

    # Inventory before Pen: references may be Pending, components may be Pending.
    pending = "Pending | Pending | Pending | Pending"
    (workspace / "UI_contract.md").write_text(contract(pending, components="Pending"))
    run_gate(project, "ui-contract", workspace)
    run_gate(project, "ux-design", workspace, "has unresolved state inventory: Reused components")
    (workspace / "UI_contract.md").write_text(contract(pending))
    run_gate(project, "ux-design", workspace, "has pending design references")
    # UI_contract.md is the only state inventory: a state the intent never listed is accepted.
    (workspace / "UI_contract.md").write_text(contract(pending, components="Pending", state="saved"))
    run_gate(project, "ui-contract", workspace)

    # A completed design may use no registered common component, but claimed reuse must be registered.
    (workspace / "design/editor.pen").write_text("Pen fixture")
    png(workspace / "design/editor-ready.png", 430, 932)
    write_layout(workspace / "design/editor.pen", "ready-frame", 430, 932, workspace / "design/editor-ready.layout.json")
    complete = "design/editor.pen | ready-frame | screen-frame | design/editor-ready.png"
    (workspace / "UI_contract.md").write_text(contract(complete, components="None — screen-specific content only"))
    run_gate(project, "ux-design", workspace)
    (workspace / "UI_contract.md").write_text(contract(complete, components="`FancyButton`"))
    run_gate(project, "ux-design", workspace, "reuses unregistered components ['FancyButton']")
    (workspace / "UI_contract.md").write_text(contract(complete))
    run_gate(project, "ux-design", workspace)
    (workspace / "design/editor-ready.png").unlink()
    run_gate(project, "ux-design", workspace, "missing or empty design PNG")
    png(workspace / "design/editor-ready.png", 430, 932)

    # Records approved before the design system moved cite its former path and stay valid; no citation does not.
    cited = contract(complete)
    (workspace / "UI_contract.md").write_text(
        cited.replace("UX/design-system/README.md", "docs/product/design_system.md"))
    run_gate(project, "ux-design", workspace)
    (workspace / "UI_contract.md").write_text(cited.replace("UX/design-system/README.md", "design.md"))
    run_gate(project, "ux-design", workspace, "must reference UX/design-system/README.md")
    (workspace / "UI_contract.md").write_text(cited)
    registry = project / "UX/design-system/components.md"
    registry_text = registry.read_text()
    registry.unlink()
    run_gate(project, "ux-design", workspace, "UX/design-system/components.md is required for UX design")
    registry.write_text(registry_text)

    # UX never rewrites the approved change artifacts.
    assert [path.read_text() for path in approved] == approved_block

    # Logic-only scope: UX stages are N/A.
    (workspace / "intent.md").write_text(INTENT)
    (workspace / "UI_contract.md").unlink()
    assert "N/A" in run_gate(project, "ui-contract", workspace)
    assert "N/A" in run_gate(project, "ux-design", workspace)

    # A UI refactor reuses the existing frame, export, layout and components without a product delta.
    (workspace / "specs/editor.md").unlink()
    refactor = "# Editor refactor\n\n**Mode**: rigorous\n**Kind**: refactor\n**UI scope**: Yes — Editor\n"
    (workspace / "intent.md").write_text(refactor)
    run_gate(project, "ux-design", workspace, "no 'UI_contract.md'")
    (workspace / "UI_contract.md").write_text(contract(complete, components="Pending"))
    run_gate(project, "ux-design", workspace, "has unresolved state inventory: Reused components")
    (workspace / "UI_contract.md").write_text(contract(complete))
    run_gate(project, "ux-design", workspace)

    # A historic layout must still match the referenced design source.
    (workspace / "design/editor.pen").write_text("Updated Pen fixture")
    run_gate(project, "ux-design", workspace, "was extracted from an older")

print("PASS: UX stages gate the inventory, completed Pen references, and registered components.")
