# Sample Tabs

**Capability ID**: `sample-tabs`
**Updated**: 2026-11-30

## User goal

Explore the appearance of the app's primary destinations using illustrative content.

## Requirements

### Requirement: FR-001 Navigate the sample tabs
The app SHALL provide a temporary sample experience with Home, Folders and Settings tabs on Android and iOS.

#### Scenario: AC-001 Launch
- **WHEN** the app launches while this temporary experience is active
- **THEN** it displays the sample Home screen with Home selected.

#### Scenario: AC-002 Select a tab
- **WHEN** the user selects Home, Folders or Settings
- **THEN** the corresponding sample screen is displayed and its tab is identified as selected.

#### Scenario: AC-003 Reselect the current tab
- **WHEN** the user selects the already selected tab
- **THEN** that sample screen remains visible.

### Requirement: FR-002 Show illustrative tab content
The app SHALL show static sample content from the existing tab designs in each sample tab without offering active secondary actions.

#### Scenario: AC-004 View sample content
- **WHEN** the user views any sample tab
- **THEN** it shows illustrative content appropriate to that destination as shown in the existing design.

#### Scenario: AC-005 Secondary actions
- **WHEN** the user views a sample tab
- **THEN** secondary actions do not perform note, folder, account or settings operations.
