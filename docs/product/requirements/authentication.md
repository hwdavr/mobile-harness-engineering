# Authentication and Session Persistence

**Capability ID**: `authentication`
**Updated**: 2026-11-05

## User goal

Stay signed in when updating or reopening the Android app while the saved Auth0 session can still be recovered securely.

## Requirements

### Requirement: FR-001 Sign in and store credentials
The app SHALL sign in and store credentials as described in the scenario. Formerly AUTH-001.

#### Scenario: AC-001 Sign in and store credentials
- **WHEN** the user completes Auth0 web sign-in requesting openid, profile, email and offline access
- **THEN** the app stores the access token and any refresh and ID tokens in encrypted storage.

### Requirement: FR-002 Restore a saved session
The app SHALL restore a saved session as described in the scenario. Formerly AUTH-002.

#### Scenario: AC-002 Restore a saved session
- **WHEN** the app starts with a saved access token
- **THEN** it presents the signed-in state and handles an expired token when a request is rejected.

### Requirement: FR-003 Recover an unauthorized request
The app SHALL recover an unauthorized request as described in the scenario. Formerly AUTH-003.

#### Scenario: AC-003 Recover an unauthorized request
- **WHEN** an authenticated request receives a 401
- **THEN** the app attempts renewal with the refresh token and retries at most once; a repeated 401 invalidates only the matching session.

### Requirement: FR-004 Sign out
The app SHALL sign out as described in the scenario. Formerly AUTH-004.

#### Scenario: AC-004 Sign out
- **WHEN** the user completes sign-out
- **THEN** saved credentials and signed-in state are cleared and the login surface becomes available.

### Requirement: FR-005 Retain credentials across updates
The app SHALL retain credentials across updates as described in the scenario. Formerly AUTH-005.

#### Scenario: AC-005 Retain credentials across updates
- **WHEN** the app is updated without clearing its data
- **THEN** saved credentials remain available for session restoration.

### Requirement: FR-006 Preserve renewal credentials
The app SHALL preserve renewal credentials as described in the scenario. Formerly AUTH-006.

#### Scenario: AC-006 Preserve renewal credentials
- **WHEN** renewal succeeds
- **THEN** the new access token and returned rotated credentials are saved before retry; omitted optional credentials retain their prior values.

### Requirement: FR-007 Handle concurrent and failed renewal
The app SHALL handle concurrent and failed renewal as described in the scenario. Formerly AUTH-007.

#### Scenario: AC-007 Handle concurrent and failed renewal
- **WHEN** requests concurrently require renewal
- **THEN** they share renewal; stale results cannot restore a logged-out session or invalidate a changed session; temporary failures preserve credentials and definitive invalid credentials require login.

## Verification evidence

Verification qualification: synthetic recovery and encrypted-storage tests were reported passing. Live tenant behavior, production Activity restoration and replacement-install acceptance remain unverified.
