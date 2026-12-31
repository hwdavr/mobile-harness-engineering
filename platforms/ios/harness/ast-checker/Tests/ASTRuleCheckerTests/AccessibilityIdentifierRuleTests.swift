import Foundation
import XCTest
@testable import ASTRuleChecker

/// An identifier elsewhere in the file must not cover a control that has none.
final class AccessibilityIdentifierRuleTests: XCTestCase {
    func testEachControlNeedsItsOwnIdentifier() throws {
        try expect([4], in: """
        VStack {
            Button("Save") {}.accessibilityIdentifier("save")
            Button("Cancel") {}
        }
        """)
    }

    func testIdentifierOnTheContainerOrContentDoesNotCount() throws {
        try expect([3], in: """
        HStack {
            Button {} label: { Text(title).accessibilityIdentifier("label") }
        }.accessibilityIdentifier("row")
        """)
    }

    func testIdentifierAnywhereInTheModifierChainCounts() throws {
        try expect([], in: """
        VStack {
            Toggle(isOn: $on) { Text(title) }.padding().accessibilityIdentifier("toggle").disabled(true)
            Group { TextField("", text: $text) }.accessibilityIdentifier("field")
        }
        """)
    }

    func testOnlyViewsHiddenForGoodAreExempt() throws {
        try expect([4], in: """
        VStack {
            Button("A") {}.accessibilityHidden(true)
            Button("B") {}.accessibilityHidden(isBusy)
        }
        """)
    }

    func testTapGesturesAreInteractive() throws {
        try expect([3, 4], in: """
        VStack {
            Text(title).onTapGesture { open() }
            Color.clear.gesture(TapGesture().onEnded { open() })
            Text(title).onTapGesture { open() }.accessibilityIdentifier("after")
            Text(title).accessibilityIdentifier("before").onTapGesture { open() }
            Color.clear.gesture(DragGesture().onEnded { _ in close() })
        }
        """)
    }

    func testATapOnAControlIsPartOfTheControl() throws {
        try expect([], in: """
        VStack { TextField("", text: $text).onTapGesture { focus() }.accessibilityIdentifier("field") }
        """)
    }

    func testLocalValueIsFollowedToItsUse() throws {
        try expect([], in: """
        let save = Button("Save") {}
        return save.accessibilityIdentifier("save")
        """)
        try expect([2], in: """
        let save = Button("Save") {}
        return VStack { save }.accessibilityIdentifier("screen")
        """)
    }

    func testSharedViewIsCheckedAtEveryUse() throws {
        let shared = "struct SaveButton: View { var body: some View { Button(\"Save\") {} } }"
        let user = """
        struct Screen: View {
            var body: some View {
                VStack {
                    SaveButton().accessibilityIdentifier("save")
                    SaveButton()
                }
            }
        }
        """
        let diagnostics = try check(["SaveButton": shared, "Screen": user], scanned: ["SaveButton", "Screen"])
        XCTAssertEqual(diagnostics.map(\.line), [5])
        XCTAssertTrue(diagnostics[0].message.contains("'SaveButton' holds an interactive 'Button'"))
    }

    func testAChangedSharedViewIsFollowedToUnchangedFiles() throws {
        let files = [
            "SaveButton": "struct SaveButton: View { var body: some View { Button(\"Save\") {} } }",
            "Screen": "struct Screen: View { var body: some View { VStack { SaveButton() } } }",
            "Old": "struct Old: View { var body: some View { VStack { Button(\"Old\") {} } } }"
        ]
        XCTAssertEqual(try check(files, scanned: ["SaveButton"]).map { ($0.path as NSString).lastPathComponent }, ["Screen.swift"])
        XCTAssertEqual(try check(files, scanned: ["Old"]).map { ($0.path as NSString).lastPathComponent }, ["Old.swift"])
    }

    func testPropertyFunctionAndViewModifierHandTheDutyToTheirUse() throws {
        for (declaration, use) in [
            ("private var save: some View { Button(\"Save\") {} }", "save"),
            ("private func save() -> some View { Button(\"Save\") {} }", "save()")
        ] {
            let tagged = "struct S: View {\n\(declaration)\nvar body: some View { VStack { \(use).accessibilityIdentifier(\"save\") } } }"
            XCTAssertEqual(try check(["S": tagged], scanned: ["S"]).count, 0, use)
            let untagged = "struct S: View {\n\(declaration)\nvar body: some View { VStack { \(use) } } }"
            XCTAssertEqual(try check(["S": untagged], scanned: ["S"]).map(\.line), [3], use)
        }
        let modifier = "struct Tap: ViewModifier { func body(content: Content) -> some View { content.onTapGesture { open() } } }\n"
        let screen = "struct S: View { var body: some View { VStack { Text(title).modifier(Tap())%@ } } }"
        XCTAssertEqual(try check(["S": modifier + screen.replacingOccurrences(of: "%@", with: "")], scanned: ["S"]).map(\.line), [2])
        let tagged = modifier + screen.replacingOccurrences(of: "%@", with: ".accessibilityIdentifier(\"open\")")
        XCTAssertEqual(try check(["S": tagged], scanned: ["S"]).count, 0)
    }

    func testASharedViewWithoutAUseIsReported() throws {
        let unused = "struct Unused: View { var body: some View { Button(\"Save\") {} } }\n#Preview { Unused() }"
        let diagnostics = try check(["Unused": unused], scanned: ["Unused"])
        XCTAssertEqual(diagnostics.count, 1)
        XCTAssertTrue(diagnostics.first?.message.contains("no use was found") ?? false)
    }

    private func expect(_ lines: [Int], in body: String, line: UInt = #line) throws {
        let text = "struct Screen: View { var body: some View {\n\(body)\n} }"
        XCTAssertEqual(try check(["Screen": text], scanned: ["Screen"]).map(\.line).sorted(), lines, line: line)
    }

    private func check(_ files: [String: String], scanned: Set<String>) throws -> [Diagnostic] {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let views = root.appendingPathComponent("Views")
        try FileManager.default.createDirectory(at: views, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let sources: [(String, ParsedSource)] = try files.sorted { $0.key < $1.key }.map { name, text in
            let file = views.appendingPathComponent("\(name).swift")
            try text.write(to: file, atomically: true, encoding: .utf8)
            return (name, try SourceParser.parse(path: file.path))
        }
        return ASTRuleChecker().checkAcrossFiles(
            .swiftui, scanned: sources.filter { scanned.contains($0.0) }.map(\.1), known: sources.map(\.1)
        )
    }
}
