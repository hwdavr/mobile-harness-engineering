# Onboarding

**Capability ID**: `onboarding`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Welcome signed-out users and let them create an account or log in.

## Requirements

### Requirement: FR-001 Show onboarding to signed-out users
The app SHALL show onboarding to signed-out users as described below.

#### Scenario: AC-001 Show onboarding to signed-out users
- **WHEN** the app opens without a signed-in session
- **THEN** the onboarding entry screen is shown.

### Requirement: FR-002 Provide sign-in and registration entry points
The app SHALL present a Create account button and a Log in action alongside a prompt for users who already have an account.

#### Scenario: AC-002 Create an account
- **GIVEN** the onboarding page is displayed
- **WHEN** the user selects Create account
- **THEN** the authentication flow opens.

#### Scenario: AC-004 Log in to an existing account
- **GIVEN** the onboarding page is displayed
- **WHEN** the user selects Log in
- **THEN** the authentication flow opens.

### Requirement: FR-003 Enter notes after authentication
The app SHALL enter notes after authentication as described below.

#### Scenario: AC-003 Enter notes after authentication
- **WHEN** authentication succeeds from onboarding
- **THEN** the app navigates to Notes and removes onboarding from the back stack.

#### Scenario: AC-005 Authentication fails
- **WHEN** authentication reports an error
- **THEN** the app displays the error and the user remains on onboarding.

### Requirement: FR-004 Introduce the app
The app SHALL present the onboarding message and illustration before the account choices.

#### Scenario: AC-006 View the introduction
- **WHEN** the onboarding page is displayed
- **THEN** it shows “Write your ideas”, an illustration, and “Save and share notes”.

Both account actions currently launch the same authentication flow; the app does not set a separate registration mode for Create account.
