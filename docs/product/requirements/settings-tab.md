# Settings Tab

**Capability ID**: `settings-tab`
**Updated**: 2026-11-30

> Reconstructed from the current Android implementation. Runtime verification has not been rerun for this specification.

## User goal

View account information, sign out, and manage voice recording preferences.

## Requirements

### Requirement: FR-001 Display account information
The app SHALL show the account section and the available profile identity.

#### Scenario: AC-001 Signed-in profile
- **GIVEN** a signed-in user has an account email
- **WHEN** the user opens Settings
- **THEN** the account row displays that email.

#### Scenario: AC-002 Profile unavailable
- **WHEN** no signed-in email is available
- **THEN** the account row displays Guest.

### Requirement: FR-002 Sign out
The app SHALL provide a Logout action in the Account section.

#### Scenario: AC-003 Successful sign-out
- **WHEN** the user selects Logout and sign-out succeeds
- **THEN** the app returns to onboarding as described in [Authentication FR-004](authentication.md).

### Requirement: FR-003 Show voice storage
The app SHALL display the total storage used by saved voice recordings and their count.

#### Scenario: AC-004 No recordings
- **WHEN** there are no saved recordings
- **THEN** the Voice Notes section shows zero storage and zero recordings.

#### Scenario: AC-005 Saved recordings
- **WHEN** recordings have been saved
- **THEN** the Voice Notes section displays the total size and recording count.

### Requirement: FR-004 Select a voice recording format
The app SHALL offer AAC and OPUS as voice recording formats.

#### Scenario: AC-006 Choose a format
- **WHEN** the user selects AAC or OPUS
- **THEN** the selection is saved and applied to future recordings, as described in [Voice Notes FR-009](voice-notes.md).
- **AND** the selected format and its quality information are displayed.

### Requirement: FR-005 Display general and other entries
The app SHALL display App Languages and Restore Purchase under General, and Rate Us, Feedback, Share, Privacy Policy and Terms of Use under Other.

#### Scenario: AC-007 View entries
- **WHEN** the user opens Settings
- **THEN** these labeled rows are visible.

These rows currently have no implemented click action in the Android screen. The displayed upgrade banner likewise has no implemented upgrade action. No language, purchase, feedback, sharing, legal-page or upgrade flow is established by these rows.

### Requirement: FR-006 Access debug API routing
The app SHALL provide the debug-only developer API routing entry described in [Developer Runtime API Routing](developer-runtime-api-routing.md).

#### Scenario: AC-008 Open debug routing
- **GIVEN** a debug build
- **WHEN** the user taps the AI Notes title seven times within three seconds
- **THEN** the developer API routing dialog opens.

#### Scenario: AC-009 Release build
- **WHEN** the app runs as a release build
- **THEN** the developer routing entry is unavailable.
