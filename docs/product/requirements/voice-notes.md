# Voice Notes

**Capability ID**: `voice-notes`
**Updated**: 2026-11-29

> Approved by the user on 2026-11-30. Reconstructed from Android source; consult the product tracker for feature review status and verification limits.

## User goal

Capture audio and transcripts in notes.

## Requirements

### Requirement: FR-001 Start from Home or editor
The app SHALL start from Home or editor as described below.

#### Scenario: AC-001 Start from Home or editor
- **WHEN** the user starts a recording from Home or the editor microphone
- **THEN** Home starts a new voice note and the editor uses the current note context.

### Requirement: FR-002 Recover from microphone denial
The app SHALL recover from microphone denial as described below.

#### Scenario: AC-002 Recover from microphone denial
- **WHEN** microphone permission is denied
- **THEN** the recorder shows permission recovery instead of starting audio capture.

### Requirement: FR-003 Require free space
The app SHALL require free space as described below.

#### Scenario: AC-003 Require free space
- **WHEN** a recording is requested with less than 128 MiB available
- **THEN** the recorder reports insufficient storage and does not start.

### Requirement: FR-004 Pause, resume, stop or discard
The app SHALL pause, resume, stop or discard as described below.

#### Scenario: AC-004 Pause, resume, stop or discard
- **WHEN** the user operates the recording controls
- **THEN** the recorder carries out the selected action, with discard removing the unsaved recording.

### Requirement: FR-005 Handle unavailable transcription
The app SHALL handle unavailable transcription as described below.

#### Scenario: AC-005 Handle unavailable transcription
- **WHEN** on-device recognition is unavailable or fails to produce a transcript
- **THEN** the app can save the recording as audio only.

### Requirement: FR-006 Save and reopen audio and transcript
The app SHALL save and reopen audio and transcript as described below.

#### Scenario: AC-006 Save and reopen audio and transcript
- **WHEN** the user saves a recording with recognized text
- **THEN** the note contains playable audio and editable transcript text after reopening.

### Requirement: FR-007 Seek through saved audio
The app SHALL seek through saved audio as described below.

#### Scenario: AC-007 Seek through saved audio
- **WHEN** the user plays and seeks within a voice block
- **THEN** playback moves to the requested position.

### Requirement: FR-008 Delete audio independently
The app SHALL delete audio independently as described below.

#### Scenario: AC-008 Delete audio independently
- **WHEN** the user chooses to delete only the recording audio
- **THEN** the app removes audio while preserving transcript text.

### Requirement: FR-009 Configure future recordings
The app SHALL configure future recordings as described below.

#### Scenario: AC-009 Configure future recordings
- **WHEN** the user selects AAC or OPUS in Settings
- **THEN** the selected format persists and is applied to subsequent recordings.
