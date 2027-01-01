---
trigger: always_on
---

# Testing Strategy Rules

Common contract for TEST; platform files add only test locations, frameworks, naming and coverage mechanics.

## Choose the execution intent first

Installed-app exploration or temporary backend simulation uses `exploratory-qa` with `agent-device`; retain
scenarios, mock mappings, captures, reports and cleanup receipts in `.qa-artifacts/<run-id>/`. Do not
create maintained test classes, shared regression scenarios, app test dependencies, journeys or CI jobs
just to run ephemeral QA. Promotion requires explicit feature/bug scope. Unavailable CI does not block
authorized local QA. Neither exploratory evidence nor source tests substitute for the other when
requested.

## Layer Selection

Start at the lowest layer that proves the requirement; never substitute a lower layer for an
OS/production-entry boundary.

- Unit: domain rules/use cases, ViewModel transitions, mappers, formatters, reducers and fallback logic
  without OS behavior.
- Integration: cross-layer data flow, decoding, errors, cache, retry and fallback. Use shared JSON
  scenarios; when crossing the shipped app process, exercise the shipped HTTP client via local loopback
  and assert requests plus decoded state; never call the server helper instead.
- On-device: rendering, gestures, navigation, lifecycle, SDK/device capability, locale and permissions;
  load RUNTIME-EVIDENCE. Avoid device tests for behavior fully proven off-device.

## Coverage Requirements

| Scope | Minimum line coverage |
|---|---|
| Project-owned logic overall | 80% |
| New ViewModel classes | 90% |
| New domain use case classes | 90% |
| UI rendering | Excluded; prove required semantics, interactions and conformance |

Run the platform `check-coverage.sh`; the overall threshold is its default. Supply `--min-file <path>=90` for
every new ViewModel/use-case source file (repeat per file); do not report the new-class threshold as
passed from overall coverage alone. Platform commands are in `AGENTS.md` and the split rule.

## Feature and Bug Policy

- Workflows own test ordering: fast/standard new or changed behavior requires RED then GREEN per their
  completion checklist; rigorous feature implementation follows the approved plan and Testing stage. Bug
  fixes reproduce the defect with a relevant RED test before fixing and prove GREEN after.
- Every new feature includes ViewModel/state tests, use-case tests when business logic changes, mapper
  tests for nontrivial mapping, and per-endpoint integration tests on every affected platform. Every bug
  fix has a behavior-proving regression.
- Load TEST-PRACTICES when authoring/reviewing tests.

## Evidence Invariants

- Passing evidence requires an executed declared command, exit 0, nonzero test count when applicable and
  expected source-fed artifacts.
- Missing runtimes, devices, models, locales, permissions, services, skips, empty output, fake-only
  platform evidence and unexecuted commands cannot pass.
- Reuse only identical source, build, command and runtime fingerprints accepted by
  `check-evidence-receipt.sh`.
- Keep one overwritten log/report per gate, scope and platform (`record-stage.py`). Record command, exit
  status, counts/coverage, failures, evidence path (full `.qa-artifacts/<run>` for QA) and fingerprint
  receipt in the owning change record; raw output may expire after verified completion.
- Never manually delete evidence; use `harness/scripts/prune-harness-artifacts.py` (dry run default).
  Override retention defaults only at the user's request.

## Shared JSON Scenarios

Every affected API endpoint has at least one integration test using `sharedContracts/test-scenarios/` or a
feature-owned test-target JSON resource for an on-device loopback boundary. Do not inline API response
bodies in tests. A typed fixture-server adapter may supply UI-only variants if payloads have boundary
coverage. Assert `expected.ui` when the ViewModel owns the endpoint or `expected.domain` for
repository/use-case ownership; both platforms share scenarios.

Cover six cases per new or changed endpoint: success, 4xx, 5xx, malformed payload, timeout, and unknown
enum fallback.
