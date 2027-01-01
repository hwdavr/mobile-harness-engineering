# Implementation-plan fragment — Bug-fixing lane

A bug fix writes only `implementation-plan.md` and `summary.md`. Add these sections to
`implementation-plan.md`: Root Cause & Reproduction directly after `## Summary`, written before the
fix plan; `## Verification` in place of `## Verification Strategy`. Headings are gate-checked; keep
them verbatim. The plan names no test file or function; tests are listed by ID in `summary.md`
during Testing (`## Tests`, `## Production Journey Boundary`, `## Test Evidence`) and are not approved.

## Root Cause & Reproduction

- **Violated requirement**: `<capability>.md#FR-###` / `AC-###`
- **Observed vs expected**: <observed behavior> vs <behavior the requirement promises>
- **Root cause**: <file, function, and the faulty assumption>

### Reproduction Test

Written in the bug-reproduction stage, before any fix. Name no test: tag the reproduction test
`repro:<change-id>` and `<capability>#AC-###` in a comment above it
(`harness/scripts/lib/test_tags.py`), on each affected app. The root cause above may name where the
bug is.

- Multi-platform fix: suffix each field name `(android)` or `(ios)`; the gate reads the active
  platform's set.
- Layer: `<unit / integration / structural UI / on-device UI>`
- Run result: FAILED — <assertion excerpt proving the bug>

### Exploratory QA Handoff *(only when the bug came from an exploratory QA finding)*

- Report: `.qa-artifacts/<run-id>/report.json`
- Finding: `<finding-id>`

### Project Structure

Under `## Phase 1 — Design`, in place of `### Design Decisions`: the files of the minimal fix. The UI
row lists the screen files; the component check reads them.

| Layer | Files affected | Change type |
|---|---|---|
| UI | `path/to/Screen.kt` / `path/to/ScreenView.swift` | new / modify / delete |
| Presentation | `path/to/ViewModel.kt` | |
| Domain | `path/to/UseCase.kt` | |
| Data | `path/to/Repository.kt`, `path/to/Dto.kt` | |
| Navigation | `path/to/NavGraph.kt` | |
| Test infrastructure | `path/to/FixtureServer.kt` | |
| Tests | `path/to/ViewModelTest.kt` | |

## Screen States *(UI bug only; the screen/state pairs the fix touches)*

| Screen | State ID | Requirement | Acceptance Criteria |
|---|---|---|---|
| <screen> | <screen-state> | FR-### | AC-### |

## Verification

What the fix must prove; approval covers these decisions, not test names.

- **Reproduction test**: turns GREEN with the fix (skip marker removed).
- **Related existing tests**: <behavior covering the changed code, rerun with suite-scoped selectors>
- **New regression tests**: <outcome and layer for each fix branch the reproduction does not cover, or "None">
- **UI states**: <`UI_contract.md` state IDs the fix touches; each gets a review capture and
  tagged structural check, `state:<State ID>`> *(UI bug only)*
- **Required rules**: each `Required` Rule Applicability row's planned evidence is in its
  "Planned work and evidence" cell.
