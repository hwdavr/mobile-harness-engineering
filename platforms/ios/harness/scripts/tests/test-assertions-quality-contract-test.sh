#!/usr/bin/env bash
# Contract test for check-test-assertions-quality.sh
# Verifies the validator rejects envelope-only test assertions and
# accepts tests that have semantic content assertions.

set -e

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
VALIDATOR="$REPO_ROOT/harness/scripts/check-test-assertions-quality.sh"
fixture_root=$(mktemp -d "${TMPDIR:-/tmp}/test-assertions-test.XXXXXX")
trap 'rm -rf "$fixture_root"' EXIT

expect_failure() {
  local expected="$1"
  shift
  local output
  if output=$("$@" 2>&1); then
    echo "FAIL: validator unexpectedly accepted fixture" >&2
    exit 1
  fi
  printf '%s\n' "$output" | grep -Fq "$expected" || {
    echo "FAIL: validator did not report '$expected'." >&2
    printf '%s\n' "$output" >&2
    exit 1
  }
}

# --- Positive case: test with semantic assertions → PASS ---
good_test="$fixture_root/good"
mkdir -p "$good_test"
cat > "$good_test/MermaidRendererTest.swift" << 'TESTEOF'
@Test
fun givenFlowchart_whenRendering_thenContainsNodeLabels() {
    val result = MermaidRenderer.renderSvg(code, isDarkTheme = false)
    val svg = (result as RenderResult.Success).svg
    assertTrue(svg.contains("<svg"))
    assertTrue(svg.contains("</svg>"))
    assertTrue(svg.contains(">Client Mobile</text>"))
    assertTrue(svg.contains(">API Gateway</text>"))
    assertTrue(svg.contains("<rect"))
    assertTrue(svg.contains("<line"))
}
TESTEOF
(cd "$REPO_ROOT" && bash "$VALIDATOR" "$good_test")

# --- Positive case: test without any SVG/HTML assertions → PASS (not relevant) ---
unrelated_test="$fixture_root/unrelated"
mkdir -p "$unrelated_test"
cat > "$unrelated_test/SomeViewModelTest.swift" << 'TESTEOF'
@Test
fun givenNote_whenSaving_thenEmitsSuccess() {
    viewModel.saveNote(note)
    assertEquals(EditorUiState.Success, viewModel.uiState.value)
}
TESTEOF
(cd "$REPO_ROOT" && bash "$VALIDATOR" "$unrelated_test")

# --- Negative case: envelope-only assertions → FAIL ---
bad_test="$fixture_root/bad"
mkdir -p "$bad_test"
cat > "$bad_test/DummyRendererTest.swift" << 'TESTEOF'
@Test
fun givenCode_whenRendering_thenReturnsSvg() {
    val svg = renderer.render(code)
    assertTrue(svg.contains("<svg"))
    assertTrue(svg.contains("</svg>"))
}
TESTEOF
expect_failure "envelope-only assertions" \
  bash "$VALIDATOR" "$bad_test"

practices="$fixture_root/practices"
mkdir -p "$practices"
cat > "$practices/BadSuite.swift" <<'TESTEOF'
import Testing
import XCTest
struct BadSuite {
    @Test func empty() { /* TODO */ }
    @Test(.disabled("reason"))
    func bad() {
        Thread.sleep(forTimeInterval: 0.1)
        #expect(true)
        XCTAssertFalse(false, "message")
    }
}
class BadXCTest: XCTestCase {
    func testBad() { XCTAssertTrue(true) }
}
TESTEOF
for expected in 'unconditionally disabled test' 'test suite name must end in Tests' \
    'test class name must end in Tests' 'blocking sleep in unit test' 'constant passing assertion' 'empty test body'; do
    expect_failure "$expected" bash "$VALIDATOR" "$practices"
done
cat > "$practices/BadSuite.swift" <<'TESTEOF'
import Testing
struct GoodTests {
    @Test(.disabled(if: isUnavailable))
    func valid() {
        // #expect(true); Thread.sleep(forTimeInterval: 0.1)
        let message = "XCTAssertTrue(true)"
        #expect(!message.isEmpty)
    }
    @Test(.enabled(if: mode != .disabled))
    func validNestedCondition() { #expect(mode == .enabled) }
}
TESTEOF
bash "$VALIDATOR" "$practices"
echo "PASS: test assertion and authoring practices contracts."
