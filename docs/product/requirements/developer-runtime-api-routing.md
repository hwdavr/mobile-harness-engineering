# Developer Runtime API Routing

**Capability ID**: `developer-runtime-api-routing`
**Updated**: 2026-11-06
**Scope**: Debug builds only. This capability supports QA and agent-driven testing; it is not a production user setting.

## User goal

Let an authorized tester route debug-build API requests to a local mock server so API
conditions can be controlled during QA without sending those requests to production.

## Requirements

### Requirement: FR-001 Reveal routing settings
The app SHALL reveal routing settings as described in the scenario. Formerly DEV-API-001.

#### Scenario: AC-001 Reveal routing settings
- **WHEN** a tester taps the AI Notes Settings title seven times within three seconds in a debug build
- **THEN** the developer routing menu opens.

### Requirement: FR-002 Route new requests
The app SHALL route new requests as described in the scenario. Formerly DEV-API-001.

#### Scenario: AC-002 Route new requests
- **WHEN** the tester selects Production or the fixed http://localhost:8080/ target
- **THEN** subsequent requests use the selected target while in-flight requests retain their original URL.

### Requirement: FR-003 Reset routing on restart
The app SHALL reset routing on restart as described in the scenario. Formerly DEV-API-001.

#### Scenario: AC-003 Reset routing on restart
- **WHEN** the app process restarts
- **THEN** the configured production target is selected.

### Requirement: FR-004 Fail closed on localhost errors
The app SHALL fail closed on localhost errors as described in the scenario. Formerly DEV-API-002.

#### Scenario: AC-004 Fail closed on localhost errors
- **WHEN** a localhost request fails
- **THEN** the existing error flow is shown without falling back to production.

### Requirement: FR-005 Limit local routing to debug builds
The app SHALL limit local routing to debug builds as described in the scenario. Formerly DEV-API-002.

#### Scenario: AC-005 Limit local routing to debug builds
- **WHEN** the app runs as a release build
- **THEN** the routing switch is unavailable and the configured production API is used.

## Verification evidence

Verification evidence recorded in the previous capability document:


- Unit coverage verifies the default, selected target, request URL rewriting, and no-fallback behavior.
- An ephemeral agent-device QA run selects localhost through Settings, triggers a request through the real app UI, and retains a correlated WireMock receipt. This run is not a maintained instrumented regression test or CI requirement.
- Release build and merged manifest evidence verify the debug menu/cleartext override are unavailable to release and production routing stays configured.
