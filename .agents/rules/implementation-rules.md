# Implementation Rules

Every production function, branch and callback must implement the approved requirement it claims to
fulfill. A build that compiles but returns a dummy value, delegates to a stub, silently skips a required
path, or leaves an action as a no-op/log-only handler is missing implementation.

Scope: Android main source sets, iOS app/module production sources and `sharedContracts/`. Use Detekt
(including the custom handler rule), SwiftLint and the existing source/contract gates for mechanically
detectable markers, stub comments, empty functions and callbacks. Reviewers must reject incomplete
semantic behavior even when lint passes; prove it through requirement-linked tests. Android lint does not
catch a function that returns a fixed empty result, such as `emptyList()`; check this in review.

### Allowed exceptions

- Test-source doubles, interface/protocol declarations and abstract members.
- Compose `@Preview` and SwiftUI `#Preview` sample state used only for rendering tooling; production UI and
  state types remain in scope.
- A legitimate intentional no-op or constant result must have a documented reason; an actual violation or
  suppression requires explicit user approval recorded in review. A comment does not excuse missing
  behavior.
