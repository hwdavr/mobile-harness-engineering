#!/usr/bin/env python3
"""Contract test of tagged workspaces (lib/test_tags.py): tests are found by the tag in their comment.

Covers, for Android and iOS: tag scanning, ran-and-passed results, the quick-change record (no test
names in plans; every AC has a tagged, passing test), the UI conformance review (state tags, approval
tied to the image), bug-fix rows, sliced-lane rows, the source a finished feature is checked against, and
that older workspaces keep their tables.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

SCRIPTS = Path(os.path.abspath(__file__)).parents[1]
sys.path.insert(0, str(SCRIPTS / "lib"))
import harness_platform  # noqa: E402
import test_tags  # noqa: E402

KOTLIN = """package a

class PinTest {
    // notes#AC-010
    @Test
    fun pin() = Unit

    /** notes.md#AC-011: order. state:notes-list */
    @Test
    @Config(sdk = [34])
    fun `keeps the order`() = Unit

    // notes#AC-099
    fun helperNotATest() = Unit

    // AC-012 has no capability, so it tags nothing
    @Test
    fun bare() = assertEquals("notes#AC-013", "state:not-a-tag")
}
"""
SWIFT = """import XCTest

final class PinTests: XCTestCase {
    /// notes#AC-010
    func testPin() throws {}

    /// notes#AC-011 state:notes-list
    func testOrder() {}
}
"""
CAPTURE = """package a.roborazzi

class PinReviewCaptureTest {
    // state:notes-list
    @Test
    fun notesList() = Unit
}
"""


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def png(path: Path, shade: int) -> Path:
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 390, 844, 8, 0, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress((b"\0" + bytes([shade]) * 390) * 844)) + chunk(b"IEND", b""))
    return path


def junit(path: Path, cases: list[tuple[str, str, bool]]) -> None:
    body = "".join(f'<testcase classname="{cls}" name="{name}">{"" if ok else "<failure/>"}</testcase>'
                   for cls, name, ok in cases)
    write(path, f"<testsuite>{body}</testsuite>")


def app_roots(base: Path) -> dict[str, Path]:
    android, ios = base / "android", base / "ios"
    write(android / "app/src/test/java/a/PinTest.kt", KOTLIN)
    write(ios / "NotesTakingAppiOSTests/PinTests.swift", SWIFT)
    return {"android": android, "ios": ios}


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def expect_failure(call, wanted: str) -> None:
    try:
        error = call()
    except (Exception, SystemExit) as exc:  # noqa: B014 - gate errors are of several types
        error = str(exc)
    expect(bool(error) and wanted in str(error), f"expected a failure containing {wanted!r}, got {error!r}")


def test_scan_and_results(base: Path, roots: dict) -> None:
    for platform, root in roots.items():
        adapter = harness_platform.load(platform)
        tests = test_tags.scan(adapter, root)
        tags = sorted(tag for test in tests for tag in test.tags)
        expect(tags == ["notes#AC-010", "notes#AC-011", "state:notes-list"], f"{platform} tags: {tags}")

        workspace = base / f"{platform}-ws" / ".scratch" / "2026-12-10-pins"
        tagged = test_tags.find(tests, "notes#AC-010")
        error = lambda: test_tags.result_error(adapter, workspace, platform, tagged)  # noqa: E731
        expect_failure(error, "no test results")
        report = test_tags.results_dir(workspace, platform) / "run.xml"
        junit(report, [("a.PinTest" if platform == "android" else "PinTests", "somethingElse", True)])
        expect_failure(error, "did not run")
        cls, name = ("a.PinTest", "pin") if platform == "android" else ("PinTests", "testPin()")
        junit(report, [(cls, name, False)])
        expect_failure(error, "did not pass")
        junit(report, [(cls, name, True)])
        expect(error() is None, f"{platform}: a passing result was rejected: {error()}")
        if platform == "ios":  # A test with arguments is reported with their labels.
            junit(report, [(cls, "testPin(_:named:)", True)])
            expect(error() is None, f"a test with arguments was not matched: {error()}")
            junit(report, [(cls, "testPin(_:named:)", False)])
            expect_failure(error, "did not pass")
    expect(test_tags.tagged_mode(base / "2026-12-10-x") and not test_tags.tagged_mode(base / "2026-12-09-x"),
           "the cut-off date is wrong")


INTENT = """# std — pins

**Mode**: standard
**Status**: {status}
**Platforms**: android
**Input**: "pin notes"

## Intent

Pin notes.

## Mode Reason

New behavior.

## Scope

- In: pin

## Impact

- **Anchors**: notes list
- **Code**: {code}
- **Related requirements (must not regress)**: none — new capability
- **Contracts**: none — local
- **Existing tests**: none — new
- **Platform differences**: none
- **Knowledge**: none found

## Acceptance Criteria

- `specs/notes.md` — ADDED FR-010 (AC-010, AC-011)

## Rule Applicability

| Rule ID | Decision | Reason |
|---|---|---|
| ARCH | Required | layers |
| IMPL | Required | branches |
| TEST | Required | unit |
| SUI | Not applicable — no UI | |
| L10N | Not applicable — no copy | |
| NAV | Not applicable — no route | |
| API | Not applicable — local | |
| OBS | Not applicable — none | |
| ANL | Not applicable — none | |
| SEC | Not applicable — none | |

## Decisions

- None.

## Verification

| AC / Rule | What is checked | Level |
|---|---|---|
| AC-010 | {check} | unit |
| AC-011 | pinned notes stay first | unit |

- Runtime evidence: none — no runtime change

## Open Questions

None.

## Result

exit 0, 2 tests
- Review: self-review — 0 blocking
- Self-check: pass
"""
SPEC = """# Notes — delta

## ADDED Requirements

### Requirement: FR-010 Pin
The app SHALL pin notes.

#### Scenario: AC-010 pin
- **WHEN** a
- **THEN** b

#### Scenario: AC-011 order
- **WHEN** c
- **THEN** d
"""


def test_quick_change(base: Path, roots: dict) -> None:
    repo = base / "record"
    write(repo / "docs/product/requirements/notes.md", SPEC)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    workspace = repo / ".scratch" / "2026-12-10-pins"
    write(workspace / "specs/notes.md", SPEC)

    def run(status="Approved — user", code="notes list screen and its view model", check="a note can be pinned",
            complete=False):
        write(workspace / "intent.md", INTENT.format(status=status, code=code, check=check))
        done = subprocess.run(["bash", str(SCRIPTS / "check-quick-change.sh"), "--platform", "android",
                               str(workspace), *(["--complete"] if complete else [])],
                              capture_output=True, text=True,
                              env={**os.environ, "HARNESS_PROJECT_ROOT": str(roots["android"])})
        return "" if done.returncode == 0 else done.stdout + done.stderr

    expect(run() == "", f"a record without test names was rejected: {run()}")
    expect_failure(lambda: run(code="app/src/main/java/a/NotesViewModel.kt"), "not source files")
    expect_failure(lambda: run(check="`PinTest.pin`"), "names a test file or function")
    expect_failure(lambda: run(status="Archived — 2026-12-10", complete=True), "no test results")
    junit(test_tags.results_dir(workspace, "android") / "unit.xml",
          [("a.PinTest", "pin", True), ("a.PinTest", "keeps the order", True)])
    done = run(status="Archived — 2026-12-10", complete=True)
    expect(done == "", f"a complete record with tagged, passing tests was rejected: {done}")
    source = roots["android"] / "app/src/test/java/a/PinTest.kt"
    write(source, KOTLIN.replace("// notes#AC-010", "// pins one note"))
    expect_failure(lambda: run(status="Archived — 2026-12-10", complete=True), "tagged notes#AC-010")
    write(source, KOTLIN)


def ui_contract_module():
    spec = importlib.util.spec_from_file_location("check_ui_contract", SCRIPTS / "check-ui-contract.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.use_platform("android")
    return module


def test_conformance_review(base: Path, roots: dict) -> None:
    root = roots["android"]
    workspace = base / "ui" / ".scratch" / "2026-12-10-pins"
    write(root / "app/src/test/java/a/roborazzi/PinReviewCaptureTest.kt", CAPTURE)
    ui = ui_contract_module()
    rows = [{"Screen": "Notes", "State ID": "notes-list", "Plan stage": "UI-1", "Viewport": "390x844",
             "Design image": "design/mockup_notes.png", "Design node role": "component", "State controls": "pin"}]
    png(workspace / "design/mockup_notes.png", 200)
    capture = png(workspace / "evidence/ui/notes-list.png", 100)
    png(workspace / "evidence/ui/compare/notes-list.png", 50)
    write(workspace / "evidence/ui/compare/findings.md", "### notes-list\nMatches.\n")
    report = workspace / "ui_verification.json"
    item = {"screen": "Notes", "state_id": "notes-list", "design_image": "design/mockup_notes.png",
            "review_capture": "evidence/ui/notes-list.png",
            "comparison_image": "evidence/ui/compare/notes-list.png", "reused_components": [], "review_decision": "approved",
            "approved_by": "user", "approved_on": "2026-12-10", "result": "PASS",
            "capture_sha256": hashlib.sha256(capture.read_bytes()).hexdigest()}
    write(report, json.dumps({"version": 1, "state_results": [item],
                              "capture": {"renderer": "r", "density": 2, "theme": "light", "locale": "en"},
                              "build_and_static_checks": {"build": "PASS"}}))

    def validate():
        with contextlib.redirect_stdout(io.StringIO()):
            ui.validate_report(report, rows, ui.tagged_targets(rows, root), True, root, "evidence/ui", workspace)

    def artifact():
        done = subprocess.run(["bash", str(SCRIPTS / "check-ui-verification-artifact.sh"), str(workspace),
                               "ui_verification.json", "android"], capture_output=True, text=True)
        return "" if done.returncode == 0 else done.stderr

    expect_failure(validate, "no test results")
    junit(test_tags.results_dir(workspace, "android") / "unit.xml",
          [("a.PinTest", "keeps the order", True), ("a.roborazzi.PinReviewCaptureTest", "notesList", True)])
    validate()
    expect(artifact() == "", f"an approved report without test names was rejected: {artifact()}")
    # The image changes after the user approved it: neither gate may keep the approval.
    png(capture, 10)
    png(workspace / "evidence/ui/compare/notes-list.png", 60)
    expect_failure(validate, "not the approved one")
    expect_failure(artifact, "not the approved one")
    expect_failure(lambda: ui.tagged_targets([{**rows[0], "State ID": "notes-empty"}], root), "review capture")


def test_keyboard_tags(base: Path, roots: dict) -> None:
    workspace = base / "ime" / ".scratch" / "2026-12-10-pins"
    ui = ui_contract_module()
    inventory = [{"Screen": "Notes", "Input tag": "title_field"}]
    source = roots["android"] / "app/src/test/java/a/ImeTest.kt"

    def run():
        ui.ime_runtime(inventory, None, True, roots["android"], workspace)

    expect_failure(run, "no test is tagged keyboard-open:title_field")
    write(source, "class ImeTest {\n    // keyboard-open:title_field\n    @Test\n    fun open() = Unit\n}\n")
    expect_failure(run, "must be on an instrumented/UI test")
    source.unlink()


def test_capture_helper_from_own_file(base: Path, roots: dict) -> None:
    """A same-named helper in an earlier test file must not stand in for the capture's own helper."""
    root = base / "helpers"
    write(root / "app/src/main/java/a/NotesScreen.kt", "@Composable\nfun NotesScreen() {}\n")
    write(root / "app/src/test/java/a/AaaTest.kt", "class AaaTest {\n    private fun frame() { NotesScreen() }\n}\n")
    write(root / "app/src/test/java/a/roborazzi/PinReviewCaptureTest.kt",
          "class PinReviewCaptureTest {\n    @Test\n    fun notes() = frame()\n"
          "    private fun frame() { Text(\"a padded component\") }\n}\n")
    error = harness_platform.load("android").UI_CONTRACT.screen_frame_capture_error(
        root, "app/src/test/java/a/roborazzi/PinReviewCaptureTest.kt#notes", "notes-list", "pin")
    expect_failure(lambda: error, "renders no production screen")


def test_bug_rows(base: Path, roots: dict) -> None:
    workspace = base / "bug" / ".scratch" / "2026-12-10-fix-pin"
    header = ("| Test ID | Covers AC | Test layer | Shared scenario(s) | Setup and action | Required assertions |\n"
              "|---|---|---|---|---|---|\n")

    def run(covers="notes#AC-010", layer="Unit", mode="--test"):
        write(workspace / "summary.md",
              f"## Tests\n\n{header}| TC-01 | {covers} | {layer} | N/A — no API | Given a note | Assert pinned |\n")
        done = subprocess.run([sys.executable, str(SCRIPTS / "check-single-lane-traceability.py"), "--platform",
                               "ios", str(workspace), mode, str(roots["ios"])], capture_output=True, text=True)
        return "" if done.returncode == 0 else done.stdout + done.stderr

    expect(run() == "", f"a tagged bug-fix row was rejected: {run()}")
    expect(run(mode="--planning") == "", "planning a tagged row was rejected")
    expect_failure(lambda: run(covers="AC-010"), "<capability>#AC-###")
    expect_failure(lambda: run(covers="notes#AC-050"), "tagged notes#AC-050")
    expect_failure(lambda: run(layer="XCUITest"), "no UI test is tagged")


def test_slice_rows(base: Path, roots: dict) -> None:
    import slice_plan
    os.environ.update(HARNESS_PLATFORM="android", HARNESS_PROJECT_ROOT=str(roots["android"]))
    body = ("### Tests\n\n" + slice_plan.TAGGED_ACCEPTANCE_HEADER + "\n|---|---|---|---|---|---|\n"
            "| TC-US-1-01 | notes#AC-010 | JVM | N/A — no API | Given | Assert |\n"
            "| TC-US-1-02 | notes#AC-050 | JVM | N/A — no API | Given | Assert |\n")
    rows = slice_plan._tests(body, base / ".scratch" / "2026-12-10-pins")[""]
    expect(rows[0][3] == "`app/src/test/java/a/PinTest.kt#pin`" and "testDebugUnitTest" in rows[0][7],
           f"a tagged slice row was not resolved: {rows[0]}")
    expect(rows[1][3] == "" and rows[1][7] == "", f"an untagged slice row must stay empty: {rows[1]}")
    expect_failure(lambda: slice_plan._tests(body, base / ".scratch" / "2026-12-09-pins"), "acceptance table")
    root = roots["android"]
    write(root / "app/src/test/java/a/FixturePinTest.kt", """package a

class FixturePinTest {
    // notes#AC-010
    @Test
    fun fixturePin() = load("pins.json")
}
""")
    slice_plan._SCANS.pop("android", None)
    fixture_body = body.replace("N/A — no API", "sharedContracts/test-scenarios/pins.json", 1)
    rows = slice_plan._tests(fixture_body, base / ".scratch" / "2026-12-10-pins")[""]
    expect(len(rows) == 2 and rows[0][3].endswith("FixturePinTest.kt#fixturePin`"),
           f"the declared fixture should select the fixture test from the tagged tests: {rows}")
    missing_body = fixture_body.replace("pins.json", "missing.json")
    rows = slice_plan._tests(missing_body, base / ".scratch" / "2026-12-10-pins")[""]
    expect(len(rows) == 3, "a missing fixture owner must retain targets for the gate's missing scenario error")
    (root / "app/src/test/java/a/FixturePinTest.kt").unlink()
    slice_plan._SCANS.pop("android", None)


JOURNEY = """package a

class ShareJourneyTest {
    @get:Rule val rule = createAndroidComposeRule<MainActivity>()

    // notes#AC-020 repro:fix-share-crash
    @Test
    fun opensShare() {
        rule.onNodeWithTag("share").performClick()
        pressBack()
        rule.onNodeWithTag("note").assertIsDisplayed()
    }
}
"""
BUG_PLAN = """# Implementation Plan — Share crash

**Feature ID**: `fix-share-crash`
**Lane**: single

## Root Cause & Reproduction

- **Violated requirement**: `notes.md#FR-010` / `AC-020`
- **Root cause**: the share view model dereferences a null note.

### Reproduction Test

- Layer: on-device UI
- Run result: FAILED — NullPointerException

## Rule Applicability

| Rule ID | Rule document | Decision | Feature-specific trigger or reason | Planned work and evidence |
|---|---|---|---|---|
| ARCH | `a.md` | Required | layers | review |
| IMPL | `i.md` | Required | behavior | tests |
| TEST | `t.md` | Required | tests | tests |
| SUI | `c.md` | Not applicable — no UI change | | |
| L10N | `l.md` | Not applicable — no copy | | |
| NAV | `n.md` | Required | route | journey |
| API | `a.md` | Not applicable — local | | |
| OBS | `o.md` | Not applicable — none | | |
| ANL | `y.md` | Not applicable — analytics: none | | |
| SEC | `s.md` | Not applicable — none | | |

## Verification

- **Reproduction test**: turns GREEN with the fix.
"""


def test_bug_gates(base: Path, roots: dict) -> None:
    """The bug-fix stage gates find the reproduction and the journey by tag."""
    root = base / "share"
    source = write(root / "app/src/androidTest/java/a/ShareJourneyTest.kt", JOURNEY)
    write(root / "docs/product/requirements/notes.md", SPEC)
    write(root / "docs/product/product.md", "# Product\n\n<!-- HARNESS_TRACKER_START -->\n"
          "| ID | Feature | Workspace | Status | Updated | Notes |\n|---|---|---|---|---|---|\n"
          "| fix-share-crash | Share crash | [.scratch/2026-12-10-fix-share-crash/](../../.scratch/2026-12-10-fix-share-crash/) | Planning | "
          "2026-12-10 | fix |\n<!-- HARNESS_TRACKER_END -->\n")
    workspace = root / ".scratch" / "2026-12-10-fix-share-crash"
    write(workspace / "implementation-plan.md", BUG_PLAN)

    def gate(stage, covers="notes#AC-020"):
        write(workspace / "summary.md", "# Summary\n\n## Production Journey Boundary\n\n"
              f"- Covers AC: {covers}\n- Production entry point: `MainActivity`\n"
              "- Return boundary: back\n- Post-return assertion: the note shows\n")
        done = subprocess.run(["bash", str(SCRIPTS / "check-stage-artifacts.sh"), "--platform", "android",
                               "bug-fixing", stage, str(workspace)], capture_output=True, text=True, cwd=root,
                              env={**os.environ, "HARNESS_PROJECT_ROOT": str(root)})
        return "" if done.returncode == 0 else done.stdout + done.stderr

    expect(gate("bug-reproduction") == "", f"a tagged reproduction was rejected: {gate('bug-reproduction')}")
    expect(gate("testing") == "", f"a tagged journey was rejected: {gate('testing')}")
    expect_failure(lambda: gate("testing", covers="notes#AC-021"), "tagged notes#AC-021")
    write(source, JOURNEY.replace("        pressBack()\n", ""))
    expect_failure(lambda: gate("testing"), "return boundary")
    write(source, JOURNEY.replace("repro:fix-share-crash", ""))
    expect_failure(lambda: gate("bug-reproduction"), "is tagged repro:fix-share-crash")


def sliced_workspace(root: Path) -> tuple[Path, Path]:
    """A one-slice workspace with evidence for its test; returns (test source, workspace)."""
    import slice_plan
    source = write(root / "app/src/test/java/a/PinTest.kt", KOTLIN)
    workspace = root / ".scratch" / "2026-12-10-pins"
    rows = "\n".join(f"| {rule} | x.md | {decision} | t | e |" for rule, decision in (
        ("ARCH", "Required"), ("IMPL", "Required"), ("TEST", "Required"), ("SUI", "Not applicable — no UI"),
        ("L10N", "Not applicable — none"), ("NAV", "Not applicable — none"), ("API", "Not applicable — none"),
        ("OBS", "Not applicable — none"), ("ANL", "Not applicable — analytics: none"),
        ("SEC", "Not applicable — none")))
    write(workspace / "implementation-plan.md", f"""# Plan

**Feature ID**: `pins`
**Lane**: sliced

## Rule Applicability

| Rule ID | Rule document | Decision | Feature-specific trigger or reason | Planned work and evidence |
|---|---|---|---|---|
{rows}

## Slices

| Slice | Title | Priority | Depends on | Independent test | Affects UI | Visual verification | Journey required | Journey reason |
|---|---|---|---|---|---|---|---|---|
| US-1 | Pin | 1 | none | Pin a note | No | No | No | Same screen |

## Verification Strategy

### Rule Verification

| Required Rule ID | Planned verification |
|---|---|
| ARCH | review |
| IMPL | tests |
| TEST | tests |

### Acceptance Coverage

| Source requirement | Capability file | Requirement summary | User story | Test layer | Handling |
|---|---|---|---|---|---|
| AC-010 | `notes.md` | Pin | US-1 | JVM | In scope |

## Platform Capability & Environment Contract

- **Platform-bound**: No — local only
""")
    write(workspace / "tasks.md", "# Tasks\n\n## US-1 — Pin\n\n- [ ] T001 [IMPL] Notes can be pinned (AC-010)\n")
    write(workspace / "summary.md", "# Summary\n\n## Slice US-1\n\n### Tests\n\n"
          f"{slice_plan.TAGGED_ACCEPTANCE_HEADER}\n|---|---|---|---|---|---|\n"
          "| TC-US-1-01 | notes#AC-010 | JVM | N/A — no API | Given a note | Assert pinned |\n\n"
          "### Test Evidence\n\n| Test ID | Executed command | Exit status | Result |\n|---|---|---|---|\n"
          '| TC-US-1-01 | `./gradlew testDebugUnitTest --tests "a.PinTest"` | 0 | 1 passed |\n')
    return source, workspace


def traceability(root: Path, workspace: Path, *mode: str) -> tuple[int, str]:
    done = subprocess.run(["bash", str(SCRIPTS / "check-acceptance-test-traceability.sh"), "--platform",
                           "android", str(workspace), *mode], capture_output=True, text=True,
                          env={**os.environ, "HARNESS_PROJECT_ROOT": str(root)})
    return done.returncode, done.stdout + done.stderr


def test_slice_gates(base: Path, roots: dict) -> None:
    """The sliced-lane traceability gate resolves rows without test names, and rejects an untagged AC."""
    root = base / "sliced"
    source, workspace = sliced_workspace(root)

    def gate(*mode):
        code, output = traceability(root, workspace, *mode)
        return "" if code == 0 else output

    for mode in (("--planning",), ("--test", "US-1"), ("--evaluate", "US-1")):
        expect(gate(*mode) == "", f"{mode}: tagged slice rows were rejected: {gate(*mode)}")
    write(source, KOTLIN.replace("// notes#AC-010", "// pins one note"))
    expect_failure(lambda: gate("--test", "US-1"), "no test is tagged notes#AC-010")
    expect(gate("--planning") != "", "planning a slice whose written row has no tagged test must fail")

    write(workspace / "intent.md", "# Refactor\n\n**Mode**: rigorous\n**Kind**: refactor\n")
    plan = workspace / "implementation-plan.md"
    write(plan, plan.read_text().replace("| AC-010 | `notes.md`", "| SC-001 | `intent.md`"))
    write(source, KOTLIN)
    expect_failure(lambda: gate("--test", "US-1"), "no test covers intent#SC-001")
    summary = workspace / "summary.md"
    write(summary, summary.read_text().replace("notes#AC-010", "intent#SC-001"))
    expect_failure(lambda: gate("--test", "US-1"), "no test is tagged intent#SC-001")
    write(source, KOTLIN.replace("// notes#AC-010", "// intent#SC-001"))
    expect(gate("--evaluate", "US-1") == "", f"refactor criterion was rejected: {gate('--evaluate', 'US-1')}")


def test_finished_feature(base: Path, roots: dict) -> None:
    """A finished feature is checked against the app commit its slices recorded; open work never is."""
    import slice_plan
    root = base / "finished"
    source, workspace = sliced_workspace(root)
    receipts = workspace / "evidence/stage-receipts.jsonl"
    record = workspace / "evidence/commits/US-1.json"

    def git(*args):
        return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    def commit(message):
        git("add", "app")
        git("commit", "-qm", message)
        return git("rev-parse", "HEAD")

    def receive(*rows):
        write(receipts, "".join(json.dumps({"time": "2026-12-11T10:00:00+08:00", "stage": stage, "scope": scope,
                                            "platform": platform, "status": "complete"}) + "\n"
                                for stage, scope, platform in rows))

    closed = (("Test", "US-1", "android"), ("Update State", "US-1", ""), ("Clean Exit", "US-1", ""))
    git("init", "-q")
    built = commit("slice")
    later = write(source.with_name("LaterPinTest.kt"), KOTLIN.replace("class PinTest", "class LaterPinTest"))
    later_commit = commit("a later feature tests the same criterion")
    write(record, json.dumps({"android": {"commit": built}}))
    receive(*closed)
    missing = "no successful evidence command scoped to LaterPinTest"

    code, output = traceability(root, workspace, "--evaluate")
    expect(code == 0 and built[:7] in output, f"a later feature's test was asked of a finished one: {output}")
    expect_failure(lambda: traceability(root, workspace, "--evaluate", "US-1")[1], missing)
    for reopened in (("Implement", "US-1", "android"), ("Fix Orient", "fix", "")):
        receive(*closed, reopened)
        expect_failure(lambda: traceability(root, workspace, "--evaluate")[1], missing)
    receive(closed[0])
    expect_failure(lambda: traceability(root, workspace, "--evaluate")[1], missing)
    receive(*closed)
    write(record, json.dumps({"android": {"commit": later_commit}}))
    expect_failure(lambda: traceability(root, workspace, "--evaluate")[1], missing)
    write(record, json.dumps({"android": {"commit": "0" * 40}}))
    expect_failure(lambda: traceability(root, workspace, "--evaluate")[1], missing)

    # The newest slice commit holds every slice, whatever order the slices were built in.
    plan = workspace / "implementation-plan.md"
    row = "| US-1 | Pin | 1 | none | Pin a note | No | No | No | Same screen |"
    write(plan, plan.read_text().replace(row, row + "\n" + row.replace("US-1", "US-2")))
    receive(*closed, *((stage, "US-2", platform) for stage, _, platform in closed))
    for first, second in ((built, later_commit), (later_commit, built)):
        write(record, json.dumps({"android": {"commit": first}}))
        write(record.with_name("US-2.json"), json.dumps({"android": {"commit": second}}))
        expect(slice_plan.finished_commit(workspace, "android", root) == later_commit, "the newest commit was not used")
    expect(slice_plan.finished_commit(workspace, "ios", root) is None, "a platform without commits has no recorded source")
    git("checkout", "-q", "-b", "side", built)
    write(later, KOTLIN)
    write(record, json.dumps({"android": {"commit": commit("side")}}))
    write(record.with_name("US-2.json"), json.dumps({"android": {"commit": later_commit}}))
    expect(slice_plan.finished_commit(workspace, "android", root) is None, "slices on separate histories have no one source")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="test-tags-contract.") as folder:
        base = Path(folder).resolve()
        roots = app_roots(base / "apps")
        for test in (test_scan_and_results, test_quick_change, test_conformance_review, test_keyboard_tags,
                     test_capture_helper_from_own_file, test_bug_rows, test_bug_gates, test_slice_rows,
                     test_slice_gates, test_finished_feature):
            test(base, roots)
            print(f"ok {test.__name__}")
    print("PASS: test tag contract")
    return 0


if __name__ == "__main__":
    sys.exit(main())
