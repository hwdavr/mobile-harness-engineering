#!/usr/bin/env python3
"""iOS evidence commands must name the test as xcodebuild knows it, from the source.

A Swift Testing method without "()" runs nothing and exits 0 (a false pass), and a suite is the type
that declares the method, which for an `extension` in another file is not the file name.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parents[3] / "lib"))
import harness_platform  # noqa: E402
import test_tags  # noqa: E402

IOS = harness_platform.load("ios")
UNIT, UI = IOS.UNIT_TEST_TARGET, IOS.UI_TEST_TARGET
EXTENSION = f"{UI}/FormulaStructureTests.swift"
PINS = f"{UNIT}/PinChecks.swift"

SOURCES = {
    EXTENSION: '''import XCTest
private struct Controls {}
extension ReviewTests {
    // notes#AC-001
    func testFormula() { let brace = "}" }
}
''',
    f"{UI}/ReviewTests.swift": "import XCTest\nfinal class ReviewTests: XCTestCase {}\n",
    PINS: '''import Testing
struct PinTests {
    // notes#AC-002
    @Test("pins // {")
    func pin() {}

    // notes#AC-003
    @Test(arguments: zip([1], ["a"]))
    func order(_ index: Int, named name: String,
               by sort: @Sendable (Int, Int) -> Bool = { $0 < $1 }) {}
}
''',
}


def command(selector):
    return f"xcodebuild test -scheme App '-only-testing:{selector}'"


class EvidenceCommandTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name, text in SOURCES.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text, encoding="utf-8")

    def errors(self, file, method, selector):
        """Every gate that reads an -only-testing command gives the same verdict."""
        text = command(selector)
        verdicts = [
            IOS.acceptance_command_error("TC-01", file, method, text, self.root),
            IOS.single_lane_command_error("TC-01", file, method, text, self.root),
            IOS.single_lane_evidence_scoped("TC-01", file, method, text, self.root),
            IOS.UI_CONTRACT.target_command_error("UI-01", f"{file}#{method}", text, self.root),
        ]
        verdicts.append(None if IOS.acceptance_evidence_matches(file, method, text, self.root) else "unmatched")
        self.assertEqual(len({verdict is None for verdict in verdicts}), 1, verdicts)
        return verdicts[0]

    def test_swift_testing_needs_the_parentheses_and_labels(self):
        self.assertIsNone(self.errors(PINS, "pin", f"{UNIT}/PinTests/pin()"))
        self.assertIsNone(self.errors(PINS, "pin", f"{UNIT}/PinTests"))
        self.assertIsNone(self.errors(PINS, "order", f"{UNIT}/PinTests/order(_:named:by:)"))
        self.assertIn("PinTests/pin()", self.errors(PINS, "pin", f"{UNIT}/PinTests/pin"))
        self.assertIsNotNone(self.errors(PINS, "order", f"{UNIT}/PinTests/order"))
        self.assertIsNotNone(self.errors(PINS, "order", f"{UNIT}/PinTests/order()"))

    def test_the_suite_is_the_declaring_type_not_the_file(self):
        self.assertIsNone(self.errors(EXTENSION, "testFormula", f"{UI}/ReviewTests/testFormula"))
        for wrong in ("FormulaStructureTests", "Controls", "OtherTests"):
            self.assertIsNotNone(self.errors(EXTENSION, "testFormula", f"{UI}/{wrong}/testFormula"), wrong)
        self.assertIsNotNone(self.errors(EXTENSION, "testFormula", f"{UI}/ReviewTests/testMissing"))
        self.assertIsNotNone(self.errors(EXTENSION, "testFormula", f"{UNIT}/ReviewTests/testFormula"))
        # Planned, not yet written: the file only extends ReviewTests.
        self.assertIsNone(self.errors(EXTENSION, "testNew", f"{UI}/ReviewTests/testNew"))
        self.assertIsNotNone(self.errors(EXTENSION, "testNew", f"{UI}/FormulaStructureTests/testNew"))

    def test_results_are_read_under_the_declaring_suite(self):
        report = self.root / "report.xml"
        for suite, method, name, file, passes in (
                ("ReviewTests", "testFormula", "testFormula", EXTENSION, True),
                ("FormulaStructureTests", "testFormula", "testFormula", EXTENSION, False),
                ("PinTests", "order", "order(_:named:by:)", PINS, True)):
            report.write_text(f'<testsuite><testcase classname="T.{suite}" name="{name}"/></testsuite>')
            error = IOS.single_lane_result_error(self.root, "TC-01", file, method, {"junit_xml": "report.xml"})
            self.assertEqual(error is None, passes, error)

    def test_rendered_commands_are_accepted_and_quoted(self):
        rendered = {test.method: IOS.TEST_TAGS.command(test) for test in test_tags.scan(IOS, self.root)}
        self.assertTrue(rendered["pin"].endswith(f" '-only-testing:{UNIT}/PinTests/pin()'"), rendered["pin"])
        self.assertTrue(rendered["order"].endswith("/PinTests/order(_:named:by:)'"), rendered["order"])
        self.assertTrue(rendered["testFormula"].endswith(f" -only-testing:{UI}/ReviewTests/testFormula"))

    def test_targeted_ui_runner_counts_as_evidence_for_what_it_selects(self):
        file = f"{UI}/ReviewTests.swift"

        def matches(selected, test_file=file):
            return IOS.acceptance_evidence_matches(
                test_file, "testFormula", f"run-ios-ui-tests.sh --test {selected}", self.root)

        self.assertTrue(matches("ReviewTests"))
        self.assertTrue(matches("ReviewTests/testFormula"))
        for selected in ("ReviewTests/testFormulaMore", "ReviewTests/testOther", "ReviewTestsMore"):
            self.assertFalse(matches(selected), selected)
        self.assertFalse(matches("PinChecks", PINS))


if __name__ == "__main__":
    unittest.main()
