#!/usr/bin/env python3
"""Regression fixtures for omitted IME designs and replaced production windows."""

import os
import struct
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path

# Ported from the ios app: exercises the common gates with --platform ios.
import os as _os  # noqa: E402
_os.environ['HARNESS_PLATFORM'] = 'ios'
APP_ROOT = Path(os.path.abspath(__file__)).parents[5].resolve() / 'ios'

# iOS target names come from ios/harness/platform_adapter.py; this test never hardcodes them.
sys.path.insert(0, str(Path(os.path.abspath(__file__)).parents[3] / "lib"))
import harness_platform  # noqa: E402
_IOS = harness_platform.load("ios")
APP_TARGET, UNIT_TEST_TARGET, UI_TEST_TARGET = _IOS.APP_TARGET, _IOS.UNIT_TEST_TARGET, _IOS.UI_TEST_TARGET


ROOT = Path(os.path.abspath(__file__)).parents[5].resolve()
CHECK = ROOT / "harness/scripts/check-ui-contract.py"
GATE = ROOT / "harness/scripts/check-stage-artifacts.sh"

STATE_HEADER = "| Screen | State ID | Design source | Design node ID | Design node role | Design image | Viewport | Required regions | State controls | Reused components | Runtime fixture | Plan stage |"
RULES = ("ARCH", "IMPL", "TEST", "SUI", "L10N", "NAV", "API", "OBS", "ANL", "SEC")
IME_HEADER = "| Screen | Input tag | Window viewport | Keyboard closed state | Keyboard open state | Dismissed state | Layout policy | Keyboard behavior | Required visible tags |"
BOUNDARY_HEADER = "| Screen | Input tag | Production activity | Open test | Dismiss test | Command | Result XML |"


def _common_root() -> Path:
    """The common harness (mobile-harness-engineering) sits two levels above this app."""
    override = os.environ.get("HARNESS_COMMON_ROOT")
    return Path(override) if override else Path(os.path.abspath(__file__)).parents[5].resolve()


sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent))
sys.path.insert(1, str(_common_root() / "harness/scripts/tests"))
from design_layout_fixture import write_layout  # noqa: E402


class ImeContractTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ime-state-contract-")
        self.root = Path(self.temp.name)
        self.workspace = self.root / ".scratch/2026-11-09-ime-fix"
        (self.workspace / "design").mkdir(parents=True)
        (self.workspace / "design/source.pen").write_text("Pen fixture")
        for name in ("closed", "open"):
            self.png(name, 860, 1864)
        self.contract = self.workspace / "UI_contract.md"
        self.plan = self.workspace / "test-plan.md"
        self.write_contract()
        self.write_runtime()

    def tearDown(self):
        self.temp.cleanup()

    def png(self, name, width, height):
        (self.workspace / f"design/mockup_{name}.png").write_bytes(
            b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", width, height)
        )
        write_layout(self.workspace / "design/source.pen", f"{name}-node", width // 2, height // 2,
                     self.workspace / f"design/mockup_{name}.layout.json")

    def write_contract(self, inventory=True, open_state=True, window="430x932", ime_region=True):
        rows = [STATE_HEADER, "|" + "---|" * 12]
        for index, name in enumerate(("closed", "open") if open_state else ("closed",), 1):
            regions = "primary-content; state-controls; persistent-controls"
            if name == "open" and ime_region:
                regions += "; system-ime"
            rows.append(
                f"| Search | {name} | design/source.pen | {name}-node | screen-frame | "
                f"design/mockup_{name}.png | 430x932 | {regions} | Search field; results; Done | "
                f"None — fixture screen | {name}-fixture | UI-0{index} |"
            )
        text = ("# UI contract\n\nProject design system: `UX/design-system/README.md`\n\n## Screen States\n\n"
                + "\n".join(rows) + "\n")
        if inventory:
            text += (
                "\n## IME State Coverage\n\n" + IME_HEADER + "\n|" + "---|" * 9 + "\n"
                f"| Search | search_input | {window} | closed | open | closed | resize | screen-no-toolbar | search_input; results |\n"
            )
        self.contract.write_text(text)

    def write_runtime(self, replacement=False):
        self.test_file = f"{UI_TEST_TARGET}/SearchImeTest.swift"
        test_path = self.root / self.test_file
        test_path.parent.mkdir(parents=True, exist_ok=True)
        replacement_call = 'app.launchArguments += ["-uiTestHost", "SearchContent"]' if replacement else ''
        test_path.write_text('''import XCTest

final class SearchImeTest: XCTestCase {
    func testOpensAboveIme() {
        let app = launch()
        openKeyboard(app)
        let results = app.otherElements["results"].frame
        XCTAssertTrue(results.maxY <= keyboardTop(app))
    }

    func testRestoresAfterDismissal() {
        let app = launch()
        let before = app.otherElements["results"].frame
        openKeyboard(app)
        app.keyboards.buttons["Return"].tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForNonExistence(timeout: 5))
        XCTAssertEqual(before, app.otherElements["results"].frame)
    }

    private func launch() -> XCUIApplication {
        let app = XCUIApplication()
        REPLACEMENT
        app.launch()
        return app
    }

    private func openKeyboard(_ app: XCUIApplication) {
        app.searchFields["search_input"].tap()
        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5))
    }

    private func keyboardTop(_ app: XCUIApplication) -> CGFloat {
        app.keyboards.firstMatch.frame.minY
    }
}
'''.replace("REPLACEMENT", replacement_call))
        xc = f"xcodebuild test -project {APP_TARGET}.xcodeproj -scheme {APP_TARGET}"
        self.plan.write_text(
            "# Test plan\n\n## IME Production Boundary\n\n" + BOUNDARY_HEADER + "\n|" + "---|" * 7 + "\n"
            f"| Search | search_input | {APP_TARGET}App | {self.test_file}#testOpensAboveIme | "
            f"{self.test_file}#testRestoresAfterDismissal | {xc} "
            f"-only-testing:{UI_TEST_TARGET}/SearchImeTest/testOpensAboveIme "
            f"-only-testing:{UI_TEST_TARGET}/SearchImeTest/testRestoresAfterDismissal | evidence/ios-ui-tests.xml |\n"
        )
        (self.workspace / "evidence").mkdir(exist_ok=True)
        (self.workspace / "evidence/ios-ui-tests.xml").write_text(
            '<testsuite tests="2" failures="0" errors="0" skipped="0">'
            f'<testcase classname="{UI_TEST_TARGET}.SearchImeTest" name="testOpensAboveIme" />'
            f'<testcase classname="{UI_TEST_TARGET}.SearchImeTest" name="testRestoresAfterDismissal" /></testsuite>'
        )

    def check(self, *args):
        return subprocess.run(["python3", str(CHECK), str(self.contract), *args], text=True, capture_output=True)

    def rejected(self, result, message):
        self.assertNotEqual(result.returncode, 0, f"unexpected PASS: {result.stdout}")
        self.assertIn(message, result.stdout + result.stderr)

    def test_missing_keyboard_inventory_rejected(self):
        self.write_contract(inventory=False, open_state=False)
        self.rejected(self.check(), "requires ## IME State Coverage")

    def test_input_state_mapping_passes(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_instrumented_only_open_and_dismissed_rejected(self):
        self.write_contract(open_state=False)
        text = self.contract.read_text().replace(
            "| closed | open | closed | resize |", "| closed | instrumented-only | instrumented-only | resize |")
        self.contract.write_text(text)
        self.rejected(self.check(), "keyboard-open state needs a design")

    def test_instrumented_only_dismissed_rejected(self):
        self.write_contract()
        text = self.contract.read_text().replace(
            "| closed | open | closed | resize |", "| closed | open | instrumented-only | resize |")
        self.contract.write_text(text)
        self.rejected(self.check(), "dismissed state needs a design")

    def test_instrumented_only_closed_rejected(self):
        self.write_contract(open_state=False)
        text = self.contract.read_text().replace(
            "| closed | open | closed | resize |", "| instrumented-only | instrumented-only | closed | resize |")
        self.contract.write_text(text)
        self.rejected(self.check(), "keyboard-closed state needs a design")

    def test_missing_open_design_rejected(self):
        self.write_contract(open_state=False)
        self.rejected(self.check(), "unknown keyboard-open state")

    def test_panel_crop_cannot_be_a_window_design(self):
        self.contract.write_text(self.contract.read_text().replace("| 430x932 | primary", "| 430x420 | primary"))
        for name in ("closed", "open"):
            self.png(name, 860, 840)
        self.rejected(self.check(), "must use the full window viewport")

    def test_search_button_is_not_an_editable_input(self):
        self.write_contract(inventory=False, open_state=False)
        self.contract.write_text(self.contract.read_text().replace("Search field", "Search button"))
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_focused_input_must_remain_visible(self):
        self.contract.write_text(self.contract.read_text().replace("screen-no-toolbar | search_input; results", "screen-no-toolbar | results"))
        self.rejected(self.check(), "must include the focused Input tag")

    def test_keyboard_must_be_in_open_design(self):
        self.write_contract(ime_region=False)
        self.rejected(self.check(), "must include system-ime")

    def test_real_activity_and_results_pass(self):
        result = self.check("--test-plan", str(self.plan), "--runtime", "--project-root", str(self.root))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_replaced_activity_content_rejected(self):
        self.write_runtime(replacement=True)
        self.rejected(self.check("--test-plan", str(self.plan), "--runtime", "--project-root", str(self.root)),
                      "must not replace production content with an isolated screen host")

    def test_skipped_runtime_cannot_pass(self):
        report = self.workspace / "evidence/ios-ui-tests.xml"
        report.write_text(report.read_text().replace('name="testOpensAboveIme" />', 'name="testOpensAboveIme"><skipped /></testcase>'))
        self.rejected(self.check("--test-plan", str(self.plan), "--runtime", "--project-root", str(self.root)), "did not pass")

    def test_missing_runtime_cannot_pass(self):
        (self.workspace / "evidence/ios-ui-tests.xml").unlink()
        self.rejected(self.check("--test-plan", str(self.plan), "--runtime", "--project-root", str(self.root)), "missing IME result")

    def test_wrong_selected_class_cannot_pass(self):
        self.plan.write_text(self.plan.read_text().replace(
            f"{UI_TEST_TARGET}/SearchImeTest/testOpensAboveIme", f"{UI_TEST_TARGET}/UnrelatedTest/testOpensAboveIme"
        ))
        self.rejected(self.check("--test-plan", str(self.plan), "--runtime", "--project-root", str(self.root)), "IME Command must run xcodebuild test -only-testing")

    def test_failed_runtime_cannot_pass(self):
        report = self.workspace / "evidence/ios-ui-tests.xml"
        report.write_text(report.read_text().replace('name="testOpensAboveIme" />', 'name="testOpensAboveIme"><failure /></testcase>'))
        self.rejected(self.check("--test-plan", str(self.plan), "--runtime", "--project-root", str(self.root)), "did not pass")

    def test_unlaunched_app_cannot_pass(self):
        source = self.root / self.test_file
        source.write_text(source.read_text().replace("        let app = XCUIApplication()\n", "        let app = hostedApp\n").replace("        app.launch()\n", ""))
        self.rejected(self.check("--test-plan", str(self.plan), "--runtime", "--project-root", str(self.root)), "must launch the shipped app")

    def move_launch_to_base_class(self, arguments="", called=True):
        """The launch helper moves to a base class in another file, as shared journey base classes do."""
        source = self.root / self.test_file
        text = source.read_text()
        start, end = text.index("    private func launch()"), text.index("    private func openKeyboard")
        text = text[:start] + text[end:]
        text = text.replace("SearchImeTest: XCTestCase", "SearchImeTest: SearchTestCase")
        if not called:
            text = text.replace("let app = launch()", "let app = runningApp")
        source.write_text(text)
        (source.parent / "SearchTestCase.swift").write_text(f'''import XCTest

class SearchTestCase: XCTestCase {{
    func launch() -> XCUIApplication {{
        let app = XCUIApplication()
        {arguments}
        app.launch()
        return app
    }}
}}
''')

    def test_launch_helper_in_a_base_class_file_passes(self):
        self.move_launch_to_base_class()
        result = self.check("--test-plan", str(self.plan), "--runtime", "--project-root", str(self.root))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_base_class_launch_the_test_never_calls_rejected(self):
        self.move_launch_to_base_class(called=False)
        self.rejected(self.check("--test-plan", str(self.plan), "--runtime", "--project-root", str(self.root)),
                      "must launch the shipped app")

    def test_isolated_host_in_a_base_class_rejected(self):
        self.move_launch_to_base_class(arguments='app.launchArguments += ["-uiTestHost", "SearchContent"]')
        self.rejected(self.check("--test-plan", str(self.plan), "--runtime", "--project-root", str(self.root)),
                      "must not replace production content with an isolated screen host")

    def test_skip_in_a_base_class_launch_rejected(self):
        self.move_launch_to_base_class(arguments='XCTSkip("no keyboard")')
        self.rejected(self.check("--test-plan", str(self.plan), "--runtime", "--project-root", str(self.root)),
                      "cannot skip the declared runtime")

    def test_unused_visibility_wait_cannot_supply_proof(self):
        source = self.root / self.test_file
        source.write_text(source.read_text().replace(
            "        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5))\n", ""))
        self.rejected(self.check("--test-plan", str(self.plan), "--runtime", "--project-root", str(self.root)), "must wait for keyboard visibility explicitly")

    def test_ime_words_in_comments_do_not_supply_proof(self):
        source = self.root / self.test_file
        source.write_text(source.read_text()
            .replace("        XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5))\n",
                     "        // XCTAssertTrue(app.keyboards.firstMatch.waitForExistence(timeout: 5))\n")
            .replace("        app.keyboards.firstMatch.frame.minY\n", "        // app.keyboards.firstMatch.frame.minY\n        300\n"))
        self.rejected(self.check("--test-plan", str(self.plan), "--runtime", "--project-root", str(self.root)), "must observe the real software keyboard")

    def write_workflow_artifacts(self):
        ws = self.workspace
        (self.root / "docs/product/requirements").mkdir(parents=True, exist_ok=True)
        (self.root / "docs/product/requirements/search.md").write_text(
            "# Search\n\n## Requirements\n\n### FR-001 — Results stay visible\n\n**Acceptance criteria**\n\n"
            "- **AC-001**: Given the keyboard is open, when results load, then they stay above the IME.\n")
        (self.root / "UX/design-system").mkdir(parents=True, exist_ok=True)
        (self.root / "UX/design-system/README.md").write_text("# Design System\n")
        (self.root / "UX/design-system/components.md").write_text(
            "# Design System\n\n### iOS Component Registry\n\n"
            "| Component | Pen component | SwiftUI view | Required accessibilityIdentifier | Wraps SwiftUI |\n|---|---|---|---|---|\n"
            f"| SearchField | comp/search | {APP_TARGET}/Views/Components/SearchField.swift | search_input | TextField |\n")
        (self.root / "docs/product/product.md").write_text(
            "<!-- HARNESS_TRACKER_START -->\n| ID | Feature | Workspace | Status | Updated | Notes |\n|---|---|---|---|---|---|\n"
            "| ime-fix | IME fix | [.scratch/2026-11-09-ime-fix/](../../.scratch/2026-11-09-ime-fix/) | Planning | 2026-11-09 | bug |\n"
            "<!-- HARNESS_TRACKER_END -->\n")
        mapping = (
            "\n## Rule Applicability Test Mapping\n\nCanonical: [`implementation-plan.md#rule-applicability`]"
            "(implementation-plan.md#rule-applicability)\n\n| Rule ID | Evidence |\n|---|---|\n"
            "| ARCH | boundary |\n| IMPL | boundary |\n| TEST | boundary |\n| SUI | boundary |\n"
        )
        plan = (
            "# Implementation Plan\n\n**Feature ID**: `ime-fix`\n**Lane**: single\n\n## Product Requirements\n\n"
            "| Capability file | Artifact | Requirement IDs | Approved SHA-256 | Approved by / date |\n|---|---|---|---|---|\n"
            "| `docs/product/requirements/search.md` | none — restores FR-001 | FR-001 | N/A | N/A |\n\n"
            "## Root Cause & Reproduction\n\n- **Root cause**: results are laid out under the IME.\n\n"
            "## Screen States\n\n| Screen | State ID | Requirement | Acceptance Criteria |\n|---|---|---|---|\n"
            "| Search | closed | FR-001 | AC-001 |\n| Search | open | FR-001 | AC-001 |\n\n"
            "## Rule Applicability\n\n| Rule ID | Decision | Evidence |\n|---|---|---|\n"
        )
        for rule in RULES:
            decision = "Required" if rule in ("ARCH", "IMPL", "TEST", "SUI") else "Not applicable — no boundary change"
            plan += f"| {rule} | {decision} | fixture |\n"
        plan += ("\n## Phase 1 — Design\n\n### UI State Stages\n\n"
                 "| Stage ID | Reused registered components | Implementation |\n|---|---|---|\n"
                 "| UI-01 | None — fixture screen | Render closed |\n| UI-02 | None — fixture screen | Render open |\n")
        (ws / "implementation-plan.md").write_text(plan)
        (ws / "summary.md").write_text("**Type**: bugfix\n\n| Bug Reproduction | Complete RED | fixture |\n")
        self.plan.write_text(self.plan.read_text() + mapping + (
            "\n## Reproduction Test\n\n- Reproducing the IME boundary: the Search results must stay visible while the keyboard is open.\n"
            f"- Test name: `testOpensAboveIme`\n- Production activity: `{APP_TARGET}App`\n"
            f"- File: `{self.test_file}`\n- Run result: RED (expected geometry failure)\n"
            "\n## Acceptance Test Cases\n\n| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | "
            "Setup and action | Required assertions | Exact command |\n|---|---|---|---|---|---|---|---|\n"
            f"| TC-01 | AC-001 | Instrumented UI | `{self.test_file}#testOpensAboveIme` | N/A — no API | Open IME | Results above IME | `xcodebuild test -project {APP_TARGET}.xcodeproj -scheme {APP_TARGET} -only-testing:{UI_TEST_TARGET}/SearchImeTest/testOpensAboveIme` |\n"
            "\n## UI State Verification\n\n| Stage ID | Review capture (test#method) | Structural check (test#method) | Command |\n|---|---|---|---|\n"
            # Keyboard-closed: a Swiftshot #Preview capture. Keyboard-open: an XCUITest simulator capture.
            f"| UI-01 | `{APP_TARGET}/ReviewPreviews/SearchReviewPreviews.swift#search-closed` | `{UNIT_TEST_TARGET}/SearchStructureTest.swift#closed` | "
            f"`swiftshot run --project {APP_TARGET}.xcodeproj --scheme {APP_TARGET} --devices \"iPhone 16e\" --previews \"search-closed\"` and "
            f"`xcodebuild test -project {APP_TARGET}.xcodeproj -scheme {APP_TARGET} -only-testing:{UNIT_TEST_TARGET}/SearchStructureTest` |\n"
            f"| UI-02 | `{UI_TEST_TARGET}/SearchReviewCaptureTest.swift#open` | `{UNIT_TEST_TARGET}/SearchStructureTest.swift#open` | "
            f"`xcodebuild test -project {APP_TARGET}.xcodeproj -scheme {APP_TARGET} -only-testing:{UNIT_TEST_TARGET}/SearchStructureTest -only-testing:{UI_TEST_TARGET}/SearchReviewCaptureTest` |\n"))

    def stage(self, stage):
        return subprocess.run(["bash", str(GATE), "bug-fixing", stage, str(self.workspace)],
                              env={**os.environ, "HARNESS_PROJECT_ROOT": str(self.root)}, text=True, capture_output=True)

    def test_bugfix_plan_gate_checks_ime_design(self):
        self.write_workflow_artifacts()
        self.write_contract(inventory=False)
        self.rejected(self.stage("implementation-plan"), "requires ## IME State Coverage")

    def test_bugfix_red_gate_rejects_content_fixture(self):
        self.write_runtime(replacement=True)
        self.write_workflow_artifacts()
        self.rejected(self.stage("bug-reproduction"), "must not replace production content with an isolated screen host")

    def test_bugfix_red_gate_accepts_production_boundary(self):
        self.write_workflow_artifacts()
        result = self.stage("bug-reproduction")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_bugfix_testing_gate_checks_ime_without_nav_change(self):
        self.write_runtime(replacement=True)
        self.write_workflow_artifacts()
        self.rejected(self.stage("testing"), "must not replace production content with an isolated screen host")

    def test_bugfix_testing_gate_accepts_production_boundary(self):
        self.write_workflow_artifacts()
        result = self.stage("testing")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_toolbarless_text_screen_requires_keyboard_mockup(self):
        self.write_contract(inventory=False, open_state=False)
        result = subprocess.run(["bash", str(ROOT / "harness/scripts/check-keyboard-mockup-contract.sh"), str(self.workspace)],
                                text=True, capture_output=True)
        self.rejected(result, "requires ## IME State Coverage")

    def test_inventory_accepts_pending_visuals_with_complete_ime_behavior(self):
        text = self.contract.read_text()
        for name in ("closed", "open"):
            text = text.replace(f"design/source.pen | {name}-node | screen-frame | design/mockup_{name}.png",
                                "Pending | Pending | Pending | Pending")
        self.contract.write_text(text)
        for asset in (self.workspace / "design").iterdir():
            asset.unlink()
        result = self.check("--inventory")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.rejected(self.check(), "pending design references")

    def test_inventory_rejects_missing_ime_states_before_pen(self):
        self.write_contract(inventory=False)
        self.rejected(self.check("--inventory"), "requires ## IME State Coverage")

    def test_sheet_requires_stays_open_policy(self):
        self.contract.write_text(self.contract.read_text().replace("Search field", "Bottom sheet search field"))
        self.rejected(self.check(), "bottom-sheet input must declare sheet-stays-open")
        self.contract.write_text(self.contract.read_text().replace("screen-no-toolbar", "sheet-stays-open"))
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_screen_toolbar_requires_dismissal_policy(self):
        self.contract.write_text(self.contract.read_text().replace("Search field", "Search field; bottom toolbar"))
        self.rejected(self.check(), "must declare screen-toolbar-dismissed")
        self.contract.write_text(self.contract.read_text().replace("screen-no-toolbar", "screen-toolbar-dismissed"))
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_unknown_keyboard_behavior_rejected(self):
        self.contract.write_text(self.contract.read_text().replace("screen-no-toolbar", "Pending"))
        self.rejected(self.check(), "IME Keyboard behavior must be")

    REASON = "- Toolbar stays visible (search_input): app bottom navigation stays above the keyboard to match existing app behavior\n"

    def stays_visible(self, toolbar=True, reason=True):
        text = self.contract.read_text()
        if toolbar:
            text = text.replace("Search field", "Search field; bottom toolbar")
        text = text.replace("screen-no-toolbar", "screen-toolbar-stays-visible")
        if reason:
            text += "\n" + self.REASON
        self.contract.write_text(text)

    def test_screen_toolbar_may_stay_visible_with_documented_reason(self):
        self.stays_visible()
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.check("--inventory").returncode, 0)

    def test_toolbar_stays_visible_requires_documented_reason(self):
        self.stays_visible(reason=False)
        self.rejected(self.check(), "needs a documented reason line")

    def test_toolbar_stays_visible_rejects_placeholder_reason(self):
        self.stays_visible(reason=False)
        self.contract.write_text(self.contract.read_text() + "\n- Toolbar stays visible (search_input): tbd\n")
        self.rejected(self.check(), "needs a documented reason line")

    def test_toolbar_stays_visible_reason_must_name_the_input(self):
        self.stays_visible(reason=False)
        self.contract.write_text(self.contract.read_text() + "\n- Toolbar stays visible (other_input): matches existing app behavior\n")
        self.rejected(self.check(), "needs a documented reason line")

    def test_toolbar_stays_visible_requires_a_bottom_toolbar(self):
        self.stays_visible(toolbar=False)
        self.rejected(self.check(), "requires a screen bottom toolbar")

    def test_sheet_input_cannot_declare_toolbar_stays_visible(self):
        self.stays_visible(toolbar=False)
        self.contract.write_text(self.contract.read_text().replace("Search field", "Bottom sheet search field"))
        self.rejected(self.check(), "bottom-sheet input must declare sheet-stays-open")

    def test_toolbar_still_rejects_screen_no_toolbar(self):
        self.contract.write_text(self.contract.read_text().replace("Search field", "Search field; bottom toolbar"))
        self.rejected(self.check(), "must declare screen-toolbar-dismissed or screen-toolbar-stays-visible")

    def test_unknown_toolbar_variant_still_rejected(self):
        self.contract.write_text(self.contract.read_text().replace("screen-no-toolbar", "screen-toolbar-overlaps"))
        self.rejected(self.check(), "IME Keyboard behavior must be")


if __name__ == "__main__":
    unittest.main()
