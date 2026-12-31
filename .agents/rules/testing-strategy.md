---
trigger: always_on
---

# Testing Strategy Rules

## Purpose

Define the always-applicable test-layer, coverage, and evidence contract for both apps. Load detailed
authoring practices only during testing or review, and load runtime evidence rules only when UI,
navigation, visual, platform, locale, permission, lifecycle, or OS SDK behavior is in scope.
This file owns the contract; read it before the app files of split rule `TEST`, which add
only test locations, frameworks, base classes, naming, transport, and coverage commands.

## Choose the execution intent first

Requests to explore an installed app or temporarily simulate backend conditions use the
`exploratory-qa` skill with `agent-device`. This is ephemeral testing: keep scenarios,
WireMock mappings, captures, reports, and cleanup receipts in `.qa-artifacts/<run-id>/`.
Do not create on-device test classes (Android instrumented / iOS XCUITest), shared regression
scenarios, app test dependencies, journey-registry entries, or CI jobs merely to execute that QA
request. Promoting a finding or journey into a maintained regression requires an explicit product
change/bug-fixing scope. Unavailable CI is not a blocker for an authorized local QA run.

The test-layer, per-endpoint integration, and platform regression requirements below apply
to maintained application changes. Ephemeral runtime evidence does not replace a required
feature regression gate, and a source test does not replace the requested device exploration.

## Maintained test pyramid

```text
      [On-device UI tests]         <- smallest layer
      [Integration tests]          <- primary cross-layer verification
      [Unit tests]                 <- foundation
```

Start at the lowest layer that proves the requirement. A lower layer cannot replace a declared
OS runtime or production-entry boundary.

## Layer Selection

### Unit tests

Use for business rules, domain use cases, ViewModel state transitions, mappers, formatters,
reducers, and fallback logic that do not require OS runtime behavior. Keep one main scenario per
test; use the app's unit-test framework, ViewModel test base class (if any), and naming suffix.

### Integration tests

Use for repository/use-case/ViewModel data flow, DTO parsing, error mapping, cache behavior, retry,
and fallback behavior that can run deterministically off-device.

- Use the app's integration framework, base class (if any), and naming suffix.
- API tests use shared JSON scenarios; do not inline mock response bodies.
- Assert `expected.ui` when the ViewModel owns the endpoint and `expected.domain` when only the
  repository or use case owns it.
- When the claim crosses the real app process and the shipped HTTP client, the integration owner may
  live in the on-device test target beside a deterministic loopback HTTP server. The test must launch
  the shipped app, exercise the shipped client, assert server request receipts and decoded state, and
  never call the server helper directly as a substitute for the client boundary.

### On-device UI tests

Use only when UI rendering, gestures, navigation, lifecycle, OS SDK behavior, device capability,
permission, locale, or another real runtime boundary is part of the claim. Load
rule `RUNTIME-EVIDENCE` before planning, implementing, or reviewing such
evidence. Do not use on-device tests for behavior that a deterministic off-device test proves completely.

## Coverage Requirements

| Scope | Minimum line coverage |
|---|---|
| Overall project | 80% |
| New ViewModel classes | 90% |
| New domain use case classes | 90% |
| UI screens/components | Excluded; verify runtime semantics and interaction with on-device tests when triggered; visuals pass `ui-verification` conformance review |

Machine-readable verification runs the platform `harness/scripts/check-coverage.sh` from the app root
(Android: Kover XML; iOS: `.xcresult`); the exact commands are in each platform `AGENTS.md`.

## Feature and Bug Policy

- Feature and enhancement workflows implement approved behavior before the Testing stage. The
  Testing stage then creates or completes the planned tests and verifies them GREEN.
- Bug fixing is the only TDD lane: the `bug-fixing` skill's Bug Reproduction stage must produce a
  relevant RED test before the approved fix is implemented, and its later Testing stage must prove
  it GREEN.
- Every new feature includes ViewModel/state tests, use-case tests when business logic changes,
  mapper tests when mapping is non-trivial, and at least one shared-scenario integration test per
  affected API endpoint — on every platform the feature ships to.
- Every bug fix includes at least one regression test that proves the reported behavior.

## Evidence Invariants

- A test result is passing only when the declared command ran, exited 0, executed a non-zero test
  count when applicable, and produced the required source-fed evidence.
- Missing runtimes, simulators/emulators, devices, models, locales, permissions, services, skipped tests, empty output,
  fake-only platform evidence, and unexecuted commands cannot be recorded as passing.
- Reuse a prior successful command only when its source, build configuration, declared command,
  and runtime fingerprints are unchanged and `check-evidence-receipt.sh` accepts its receipt.
- Keep one overwritten log/report per gate, scope and platform (`record-stage.py`). Record the command,
  exit status, test count or coverage, failures, evidence path (full `.qa-artifacts/<run>` path for QA)
  and fingerprint receipt in the owning change record; raw output may expire after verified completion.
- Never delete evidence by hand; use `harness/scripts/prune-harness-artifacts.py` (dry run by default).
  Override retention defaults only at the user's request.
- Load rule `TEST-PRACTICES` during test authoring and test review.

## Shared JSON Scenarios

Every affected API endpoint has at least one integration test backed by
`sharedContracts/test-scenarios/` or a feature-owned test-target scenario resource when the endpoint is exercised
through an on-device loopback server. A scenario may contain `apiMocks`, `expected.domain`, and
`expected.ui`; each test asserts only the layer it owns. The same scenario files serve both platforms.
