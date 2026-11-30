# App Navigation and Settings

**Capability ID**: `app-navigation-and-settings`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Navigate primary destinations and configure the app.

## Requirements

### Requirement: FR-001 Navigate primary destinations
The app SHALL navigate primary destinations as described below.

#### Scenario: AC-001 Navigate primary destinations
- **WHEN** the user selects Home, Folders or Settings
- **THEN** the app opens Notes, Folders or Settings respectively.

### Requirement: FR-002 Identify the signed-in profile
The app SHALL identify the signed-in profile as described below.

#### Scenario: AC-002 Identify the signed-in profile
- **WHEN** the user opens Settings while signed in
- **THEN** the profile title uses the account email when available.

### Requirement: FR-003 Sign out from Settings
The app SHALL sign out from Settings as described below.

#### Scenario: AC-003 Sign out from Settings
- **WHEN** sign-out succeeds
- **THEN** the app returns to onboarding.

### Requirement: FR-004 Show voice storage usage
The app SHALL show voice storage usage as described below.

#### Scenario: AC-004 Show voice storage usage
- **WHEN** the user opens voice settings
- **THEN** the app displays storage usage for saved voice recordings.
