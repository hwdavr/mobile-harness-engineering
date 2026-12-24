# Layer 2: Components And Page Templates

Part of the [{{PRODUCT}} Design System](README.md). Reuse these before building anything new. When to use each
pattern is in [business knowledge](business-knowledge.md).

## Component Contracts

### Component Registry

Shared Android Compose components that UI work must reuse instead of rebuilding.
`kotlin_ast_checker.py compose` and `check-ui-contract.py` read this table (keep the header exactly):
a Material primitive named in **Wraps Material** may only be called inside that row's composable file;
`None` registers the component for reuse without enforcing wrapping yet. A reused component that is not
listed here fails the UI contract.

| Component | Pen component | Composable | Required testTag | Wraps Material |
|-----------|---------------|------------|------------------|----------------|

### iOS Component Registry

Shared SwiftUI components that iOS UI work must reuse instead of rebuilding. The iOS UI-contract checker
reads this table (keep the header exactly).

| Component | Pen component | SwiftUI view | Required accessibilityIdentifier | Wraps SwiftUI |
|-----------|---------------|--------------|----------------------------------|---------------|

## Page Templates

None yet. Add one when a second screen repeats the same layout.
