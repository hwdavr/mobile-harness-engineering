# Navigation Rules

## Purpose
Platform-neutral rules for navigation in both apps. The concrete framework rules and examples
are in each app's `.agents/rules/navigation-rules.md` (Android: Navigation Compose;
iOS: SwiftUI `NavigationStack` / navigation state).

---

## Route Definition

- Define all routes as typed constants / sealed types / enums — never raw strings inline.
- Route arguments are simple serializable values (`String`, `Int`, `Bool`, `Long`, IDs).
- Do not pass complex objects as navigation arguments — pass an ID and fetch the object in the destination.

## Arguments

- Optional arguments have an explicit default.
- Required arguments are non-optional types — navigating without them is a programming error.

## Back Stack Behavior

Define back-stack behavior explicitly for each navigation action and verify it matches the
intended UX during review. Common patterns, expressed in each platform's API:
- **Open detail**: push onto the stack (default).
- **Login → Home after auth**: remove login from the stack so Back cannot return to it.
- **Tab switch**: never create duplicate destinations for the same tab.

## Navigation from the ViewModel

Navigation is a one-off effect emitted by the ViewModel (or owned navigation state the ViewModel
mutates), consumed by the screen. Do not encode destinations as boolean flags in UI state.

## Deep Links

If deep links are added:
- Declare them beside the route they open.
- Validate every deep-link argument — it is untrusted input.
- Exercise them on a real device/simulator (platform file gives the command).

## Testability

- Every route is reachable in tests without multi-step setup.
- Add direct navigation helpers for test scenarios where needed.
- Prefer deterministic fake/seed data at navigation entry points.

## Verification

Run the platform gate from the app root: `bash harness/scripts/check-navigation-rules.sh`.
