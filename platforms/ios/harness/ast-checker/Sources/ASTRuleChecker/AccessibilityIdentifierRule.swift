import SwiftSyntax

/// Finds interactive SwiftUI views that have no accessibilityIdentifier of their own.
///
/// The unit is a view, not a file. A view passes when its own modifiers set an identifier or hide it from
/// accessibility. A view that is the whole result of a property, function or type hands the duty to every
/// use of it, and so on up. What cannot be followed is reported, never passed.
final class AccessibilityIdentifierRule {
    private static let controls: Set<String> = [
        "Button", "TextField", "SecureField", "TextEditor", "Toggle", "Picker", "DatePicker", "ColorPicker",
        "Stepper", "Slider", "Menu", "Link", "NavigationLink", "ShareLink", "PhotosPicker", "EditButton", "PasteButton", "List"
    ]
    private static let taps: Set<String> = ["onTapGesture", "onLongPressGesture"]
    private static let gestures: Set<String> = ["gesture", "simultaneousGesture", "highPriorityGesture"]
    private static let transparent: Set<String> = ["Group", "AnyView"]

    private struct File {
        let source: ParsedSource
        let calls: [FunctionCallExprSyntax]
        let references: [DeclReferenceExprSyntax]
    }

    private struct Modifier {
        let name: String
        let call: FunctionCallExprSyntax
    }

    private enum State {
        case tagged
        case missing
        case handedOn(name: String, declaration: Syntax, isType: Bool)
    }

    private struct Problem {
        let path: String
        let diagnostic: Diagnostic
        var origins: Set<String>
    }

    private let files: [File]
    private let declaredTypes: Set<String>
    private var problems: [String: Problem] = [:]
    private var seen: Set<String> = []

    init(sources: [ParsedSource]) {
        var types: Set<String> = []
        files = sources.map { source in
            let collector = Collector()
            collector.walk(source.tree)
            types.formUnion(collector.types)
            return File(source: source, calls: collector.calls, references: collector.references)
        }
        declaredTypes = types
    }

    /// Problems that a change in one of `scanned` can have caused.
    func diagnostics(scanned: Set<String>) -> [Diagnostic] {
        for file in files where sourceIsIn(file.source, directory: "Views") {
            for call in file.calls { check(call, in: file) }
        }
        return problems.values
            .filter { !$0.origins.union([$0.path]).isDisjoint(with: scanned) }
            .map(\.diagnostic)
    }

    private func check(_ call: FunctionCallExprSyntax, in file: File) {
        guard let name = calledName(call), !isPreview(Syntax(call)) else { return }
        if Self.controls.contains(name), !declaredTypes.contains(name), call.calledExpression.is(DeclReferenceExprSyntax.self) {
            let (modifiers, top) = outer(Syntax(call))
            settle(judge(modifiers, top), control: name, at: Syntax(call), name: name, in: file, origins: [file.source.path])
        } else if Self.taps.contains(name) || Self.gestures.contains(name) && hasTap(call) {
            let (below, base) = inner(call)
            // A tap on a control, such as a text field, is part of that control.
            if let base = base?.as(FunctionCallExprSyntax.self), let kind = calledName(base), Self.controls.contains(kind) { return }
            let (above, top) = outer(Syntax(call))
            let place = call.calledExpression.as(MemberAccessExprSyntax.self).map { Syntax($0.declName) } ?? Syntax(call)
            settle(judge(below + above, top), control: name, at: place, name: name, in: file, origins: [file.source.path])
        }
    }

    private func hasTap(_ call: FunctionCallExprSyntax) -> Bool {
        containsFunctionCall(Syntax(call.arguments), named: "TapGesture")
            || containsFunctionCall(Syntax(call.arguments), named: "SpatialTapGesture")
            || containsFunctionCall(Syntax(call.arguments), named: "LongPressGesture")
    }

    private func settle(
        _ state: State, control: String, at node: Syntax, name: String, in file: File, origins: Set<String>
    ) {
        switch state {
        case .tagged:
            return
        case .missing:
            let what = name == control ? "Interactive element '\(control)'" : "'\(name)' holds an interactive '\(control)' that"
            report(node, "\(what) is missing its own accessibilityIdentifier", in: file, origins: origins)
        case let .handedOn(handed, declaration, isType):
            checkUses(of: handed, declaration, isType: isType, control: control, at: node, in: file, origins: origins)
        }
    }

    private func report(_ node: Syntax, _ message: String, in file: File, origins: Set<String>) {
        let diagnostic = file.source.diagnostic(rule: "SUI", node: node, message: message)
        let key = "\(file.source.path):\(diagnostic.line):\(diagnostic.column)"
        problems[key, default: Problem(path: file.source.path, diagnostic: diagnostic, origins: [])].origins.formUnion(origins)
    }

    // MARK: - Following a view to its uses

    private func checkUses(
        of name: String, _ declaration: Syntax, isType: Bool, control: String, at node: Syntax, in file: File, origins: Set<String>
    ) {
        let key = "\(file.source.path):\(declaration.position.utf8Offset):\(control):\(origins.sorted())"
        guard seen.insert(key).inserted else { return }
        // Members share common names, so another file counts only when this one has no use.
        let own = uses(of: name, isType: isType, in: file)
        var found = own.map { (file, $0) }
        if isType || own.isEmpty, !isPrivate(declaration) {
            found += files.filter { $0.source.path != file.source.path }.flatMap { other in
                uses(of: name, isType: isType, in: other).map { (other, $0) }
            }
        }
        guard !found.isEmpty else {
            report(node, "'\(name)' leaves the accessibilityIdentifier of its '\(control)' to its user, but no use was found",
                   in: file, origins: origins)
            return
        }
        for (home, reference) in found {
            let (modifiers, top) = modifiers(around: reference)
            settle(judge(modifiers, top), control: control, at: Syntax(reference), name: name, in: home,
                   origins: origins.union([file.source.path]))
        }
    }

    private func uses(of name: String, isType: Bool, in file: File) -> [DeclReferenceExprSyntax] {
        file.references.filter { reference in
            guard reference.baseName.text == name, !isPreview(Syntax(reference)) else { return false }
            guard isType else { return true }
            // `Card(...)` or `Card { }` builds the view; `Card.height` does not.
            return reference.parent?.as(FunctionCallExprSyntax.self).map { Syntax($0.calledExpression) == Syntax(reference) } ?? false
        }
    }

    private func modifiers(around reference: DeclReferenceExprSyntax) -> ([Modifier], Syntax) {
        var node = Syntax(reference)
        var below: [Modifier] = []
        if let member = node.parent?.as(MemberAccessExprSyntax.self), Syntax(member.declName) == node { node = Syntax(member) }
        if let call = node.parent?.as(FunctionCallExprSyntax.self), Syntax(call.calledExpression) == node {
            node = Syntax(call)
            below = inner(call).0
        }
        // `.modifier(TapToOpen())` applies a type's modifiers to the view it is attached to.
        if let argument = node.parent?.as(LabeledExprSyntax.self), let call = argument.parent?.parent?.as(FunctionCallExprSyntax.self),
           calledName(call) == "modifier" {
            node = Syntax(call)
            below = inner(call).0
        }
        let (above, top) = outer(node)
        return (below + above, top)
    }

    // MARK: - Reading one view

    private func judge(_ modifiers: [Modifier], _ top: Syntax) -> State {
        if modifiers.contains(where: { $0.name == "accessibilityIdentifier" || isHidden($0) }) { return .tagged }
        var node = top
        var whole = true
        while let parent = node.parent {
            if let call = parent.as(FunctionCallExprSyntax.self) {
                if let name = calledName(call), Self.transparent.contains(name), whole {
                    let (modifiers, top) = outer(Syntax(call))
                    return judge(modifiers, top)
                }
                whole = false
            } else if let state = binding(parent, node: node, whole: whole) {
                return state
            } else if let function = parent.as(FunctionDeclSyntax.self) {
                if !whole { return .missing }
                // `body(content:)` of a view modifier belongs to its type.
                if function.name.text != "body" { return .handedOn(name: function.name.text, declaration: parent, isType: false) }
            } else if let type = typeName(parent) {
                return whole ? .handedOn(name: type, declaration: parent, isType: true) : .missing
            }
            node = parent
        }
        return .missing
    }

    /// A local `let` is followed to its uses in the same block; a computed property to its uses in the type.
    private func binding(_ parent: Syntax, node: Syntax, whole: Bool) -> State? {
        guard let binding = parent.as(PatternBindingSyntax.self),
              let name = binding.pattern.as(IdentifierPatternSyntax.self)?.identifier.text else { return nil }
        if !whole { return .missing }
        if binding.initializer != nil, let block = enclosingBlock(parent) {
            let collector = Collector()
            collector.walk(block)
            let later = collector.references.filter { $0.baseName.text == name && $0.position >= parent.endPosition }
            guard !later.isEmpty else { return .missing }
            for reference in later {
                let (modifiers, top) = modifiers(around: reference)
                let state = judge(modifiers, top)
                if case .tagged = state { continue }
                return state
            }
            return .tagged
        }
        return name == "body" ? nil : .handedOn(name: name, declaration: parent, isType: false)
    }

    private func enclosingBlock(_ node: Syntax) -> Syntax? {
        var current = node.parent
        while let candidate = current {
            if candidate.is(CodeBlockItemListSyntax.self) { return candidate }
            if candidate.is(MemberBlockSyntax.self) { return nil }
            current = candidate.parent
        }
        return nil
    }

    /// The modifiers applied after `start`, and the outermost expression of the chain.
    private func outer(_ start: Syntax) -> ([Modifier], Syntax) {
        var modifiers: [Modifier] = []
        var node = start
        while let member = node.parent?.as(MemberAccessExprSyntax.self), member.base.map({ Syntax($0) }) == node,
              let call = member.parent?.as(FunctionCallExprSyntax.self), Syntax(call.calledExpression) == Syntax(member) {
            modifiers.append(Modifier(name: member.declName.baseName.text, call: call))
            node = Syntax(call)
        }
        return (modifiers, node)
    }

    /// The modifiers applied before `call`, and the view at the start of the chain.
    private func inner(_ call: FunctionCallExprSyntax) -> ([Modifier], Syntax?) {
        var modifiers: [Modifier] = []
        var base = call.calledExpression.as(MemberAccessExprSyntax.self)?.base
        while let next = base?.as(FunctionCallExprSyntax.self), let member = next.calledExpression.as(MemberAccessExprSyntax.self) {
            modifiers.append(Modifier(name: member.declName.baseName.text, call: next))
            base = member.base
        }
        return (modifiers, base.map { Syntax($0) })
    }

    private func isHidden(_ modifier: Modifier) -> Bool {
        modifier.name == "accessibilityHidden" && modifier.call.arguments.first?.expression.trimmedDescription == "true"
    }

    private func isPrivate(_ declaration: Syntax) -> Bool {
        var node: Syntax? = declaration
        while let current = node, !current.is(MemberBlockItemSyntax.self), !current.is(CodeBlockItemSyntax.self) {
            if let modifiers = current.asProtocol(WithModifiersSyntax.self)?.modifiers {
                return modifiers.contains { ["private", "fileprivate"].contains($0.name.text) }
            }
            node = current.parent
        }
        return false
    }

    private func isPreview(_ node: Syntax) -> Bool {
        hasAncestor(node) { ancestor in
            if let macro = ancestor.as(MacroExpansionDeclSyntax.self) { return macro.macroName.text == "Preview" }
            if let macro = ancestor.as(MacroExpansionExprSyntax.self) { return macro.macroName.text == "Preview" }
            if let type = ancestor.as(StructDeclSyntax.self) { return inheritedNames(type).contains("PreviewProvider") }
            return false
        }
    }

    private func typeName(_ node: Syntax) -> String? {
        node.as(StructDeclSyntax.self)?.name.text ?? node.as(ClassDeclSyntax.self)?.name.text
            ?? node.as(ExtensionDeclSyntax.self)?.extendedType.trimmedDescription
    }

    private final class Collector: SyntaxAnyVisitor {
        var calls: [FunctionCallExprSyntax] = []
        var references: [DeclReferenceExprSyntax] = []
        var types: Set<String> = []

        init() { super.init(viewMode: .sourceAccurate) }

        override func visitAny(_ node: Syntax) -> SyntaxVisitorContinueKind {
            if let call = node.as(FunctionCallExprSyntax.self) { calls.append(call) }
            if let reference = node.as(DeclReferenceExprSyntax.self) { references.append(reference) }
            if let type = node.as(StructDeclSyntax.self) { types.insert(type.name.text) }
            if let type = node.as(EnumDeclSyntax.self) { types.insert(type.name.text) }
            if let type = node.as(ClassDeclSyntax.self) { types.insert(type.name.text) }
            return .visitChildren
        }
    }
}
