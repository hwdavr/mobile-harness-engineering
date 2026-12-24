#!/usr/bin/env bash
# Contract test for the iOS screen-frame review-capture rule in check-ui-contract.py. A Swiftshot
# #Preview capture must render a production screen at the device size (no fixed or size-that-fits
# layout). An XCUITest capture is only for keyboard-open states: it must launch the shipped app, wait for
# the keyboard, take a full-screen simulator screenshot, and keep it as an XCTAttachment. A placeholder
# capture file without the method or preview is left to the existence check.
set -euo pipefail

# Ported from the ios app: exercises the common gate with --platform ios.
COMMON_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../../.." && pwd)"
APP_ROOT="$COMMON_ROOT/ios"
export HARNESS_PLATFORM=ios
# iOS target names come from ios/harness/platform_adapter.py; this test never hardcodes them.
APP_TARGET="$(python3 "$COMMON_ROOT/harness/scripts/lib/harness_platform.py" ios get APP_TARGET)"
UNIT_TEST_TARGET="$(python3 "$COMMON_ROOT/harness/scripts/lib/harness_platform.py" ios get UNIT_TEST_TARGET)"
UI_TEST_TARGET="$(python3 "$COMMON_ROOT/harness/scripts/lib/harness_platform.py" ios get UI_TEST_TARGET)"
: "${APP_TARGET:?}" "${UNIT_TEST_TARGET:?}" "${UI_TEST_TARGET:?}"
export APP_TARGET UNIT_TEST_TARGET UI_TEST_TARGET
REPO_ROOT="$COMMON_ROOT"
FIXTURE="$(mktemp -d "${TMPDIR:-/tmp}/ui-screen-frame-capture.XXXXXX")"
trap 'rm -rf "$FIXTURE"' EXIT
mkdir -p "$FIXTURE/${UI_TEST_TARGET}" "$FIXTURE/${APP_TARGET}/ReviewPreviews" "$FIXTURE/${APP_TARGET}/Views"

python3 - "$REPO_ROOT/harness/scripts/check-ui-contract.py" "$FIXTURE" <<PY
import importlib.util
import sys
from pathlib import Path

checker_path, root = Path(sys.argv[1]), Path(sys.argv[2])
spec = importlib.util.spec_from_file_location("check_ui_contract", checker_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
target = "${UI_TEST_TARGET}/EditorReviewCaptureTests.swift#testEditorEmpty"
source = root / "${UI_TEST_TARGET}/EditorReviewCaptureTests.swift"

VALID = '''import XCTest

final class EditorReviewCaptureTests: XCTestCase {
    func testEditorEmpty() {
        let app = XCUIApplication()
        app.launchArguments += ["-fixture", "editor-empty"]
        app.launch()
        XCTAssertTrue(app.otherElements["editor_root"].waitForExistence(timeout: 5))
        app.textViews["editor_body"].tap()
        XCTAssertTrue(app.keyboards.element.waitForExistence(timeout: 5))
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
'''


def expect(text, message):
    source.write_text(text)
    try:
        module.validate_screen_frame_capture(root, target, "editor-empty", "Empty editor; toolbar")
    except ValueError as error:
        if message is None or message not in str(error):
            sys.exit(f"FAIL: unexpected rejection: {error}")
        return
    if message is not None:
        sys.exit(f"FAIL: capture without {message!r} was accepted")


expect(VALID, None)
expect(VALID.replace("        XCTAssertTrue(app.keyboards.element.waitForExistence(timeout: 5))\\n", ""),
       "never waits for the keyboard")
expect(VALID.replace("        app.launch()\\n", "").replace("let app = XCUIApplication()", "let app = hostApp"),
       "does not launch the shipped app")
expect(VALID.replace("XCUIScreen.main.screenshot()", "app.otherElements[\\"editor_root\\"].label"),
       "must take a full-screen simulator screenshot")
expect(VALID.replace("XCTAttachment(screenshot: ", "String(describing: ").replace("add(attachment)", "print(attachment)"),
       "must keep the screenshot as an XCTAttachment")
# A capture file that does not declare the method yet is left to the test-source existence check.
source.write_text("import XCTest\\n\\nfinal class EditorReviewCaptureTests: XCTestCase {}\\n")
module.validate_screen_frame_capture(root, target, "editor-empty", "Empty editor")

# Swiftshot #Preview captures.
(root / "${APP_TARGET}/Views/EditorScreen.swift").write_text(
    "import SwiftUI\n\nstruct EditorScreen: View {\n    var body: some View { Text(\"x\") }\n}\n\n"
    "struct EditorToolbar: View {\n    var body: some View { Text(\"y\") }\n}\n")
preview_target = "${APP_TARGET}/ReviewPreviews/EditorReviewPreviews.swift#editor-empty"
preview_source = root / "${APP_TARGET}/ReviewPreviews/EditorReviewPreviews.swift"
PREVIEW = '''import SwiftUI

#if DEBUG
#Preview("editor-empty") {
    EditorScreen()
        .environment(EditorFixtures.empty)
}
#endif
'''


def expect_preview(text, message):
    preview_source.write_text(text)
    try:
        module.validate_screen_frame_capture(root, preview_target, "editor-empty", "Empty editor; toolbar")
    except ValueError as error:
        if message is None or message not in str(error):
            sys.exit(f"FAIL: unexpected preview rejection: {error}")
        return
    if message is not None:
        sys.exit(f"FAIL: preview without {message!r} was accepted")


expect_preview(PREVIEW, None)
expect_preview(PREVIEW.replace("EditorScreen()", "EditorToolbar()"), "renders no production screen")
expect_preview(PREVIEW.replace('#Preview("editor-empty")', '#Preview("editor-empty", traits: .fixedLayout(width: 390, height: 844))'),
               "uses a fixed or size-that-fits layout")
expect_preview(PREVIEW.replace('#Preview("editor-empty")', '#Preview("editor-empty", traits: .sizeThatFitsLayout)'),
               "uses a fixed or size-that-fits layout")
# Deterministic review fixtures may wrap the production screen in a helper; trace the helper call
# rather than rejecting the valid preview because its body does not spell EditorScreen directly.
HELPER_PREVIEW = '''import SwiftUI

private func editorReviewContent() -> some View {
    EditorScreen().environment(EditorFixtures.empty)
}

#Preview("editor-empty") {
    editorReviewContent()
}
'''
expect_preview(HELPER_PREVIEW, None)
expect_preview(HELPER_PREVIEW.replace("EditorScreen()", "EditorToolbar()"), "renders no production screen")
TYPE_HELPER_PREVIEW = '''import SwiftUI

private struct EditorReviewScene {}

private extension EditorReviewScene {
    var content: some View { EditorScreen().environment(EditorFixtures.empty) }
}

#Preview("editor-empty") {
    let scene = EditorReviewScene()
    scene.content
}
'''
expect_preview(TYPE_HELPER_PREVIEW, None)
expect_preview(TYPE_HELPER_PREVIEW.replace("EditorScreen()", "EditorToolbar()"), "renders no production screen")
# Shared preview fixtures may live in another file under ReviewPreviews. Follow only helpers reached
# from the named preview, while resolving those helpers across the preview source directory.
shared_source = root / "${APP_TARGET}/ReviewPreviews/SharedEditorReviewFixtures.swift"
shared_source.write_text('''import SwiftUI

private func sharedEditorReviewContent() -> some View {
    EditorScreen().environment(EditorFixtures.empty)
}
''')
expect_preview(PREVIEW.replace("EditorScreen()", "sharedEditorReviewContent()"), None)
shared_source.write_text(shared_source.read_text().replace("EditorScreen()", "EditorToolbar()"))
expect_preview(PREVIEW.replace("EditorScreen()", "sharedEditorReviewContent()"), "renders no production screen")
# Trace the helper's actual body, not a default closure in its parameter list.
DEFAULT_CLOSURE_HELPER = '''import SwiftUI

private func sharedEditorReviewContent(completion: (() -> Void)? = {}) -> some View {
    EditorScreen().environment(EditorFixtures.empty)
}
'''
shared_source.write_text(DEFAULT_CLOSURE_HELPER)
expect_preview(PREVIEW.replace("EditorScreen()", "sharedEditorReviewContent()"), None)
shared_source.write_text(DEFAULT_CLOSURE_HELPER.replace("EditorScreen()", "EditorToolbar()"))
expect_preview(PREVIEW.replace("EditorScreen()", "sharedEditorReviewContent()"), "renders no production screen")
# A preview file that does not declare the named preview yet is left to the test-source existence check.
expect_preview("import SwiftUI\n", None)
print("PASS: iOS screen-frame captures render a production screen through Swiftshot, or are keyboard-open XCUITest captures.")
PY
