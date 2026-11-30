# Note Sharing & Access Control

**Capability ID**: `note-sharing`
**Updated**: 2026-11-07
**Status**: Draft — implementation-derived requirements, pending product approval  
**Scope**: Current Android client behavior for note sharing only  
**Source scope confirmed by user**: Current code (2026-11-05)

This document records observable behavior in the Android implementation. It does not
establish requirements for backend authorization, invitation delivery/acceptance, link
sharing, or collection sharing. Those gaps are listed separately so source presence is not
mistaken for verified product intent.

Requirement IDs follow the harness `FR-###` / `AC-###` standard and are never reused.
They were renumbered from `NSH-###` / `NSH-AC-###` on 2026-11-09; each entry keeps its former ID
so earlier QA and change records still trace.

## User goal

As a signed-in user, I want to see who can access a note and manage their access, so the
Android app presents the collaborator state consistently when share data is available or
temporarily fails to load.

## Capability Summary

An authenticated app user with an editable note can open its Shared Users screen, invite
someone by email, view existing collaborators/invitations, and change or remove share
records. Notes shared with the signed-in user appear in the Shared section of Folders and
the Shared filter on Home. The Android editor uses the note's `accessRole` to enable editing
or render a read-only note.

## Requirements

### Requirement: FR-001 Open sharing for an editable note

The app SHALL provide the behavior described below.

*Formerly NSH-001.*

The note editor exposes Share for an editable note. Selecting Share opens the Shared Users
screen for that note. Read-only notes omit Share from both the editor top bar and action sheet.

#### Scenario: AC-001 NSH-AC-001
- **WHEN** the described sharing operation or state occurs
- **THEN** Given an editable note, when its editor action sheet opens, Share is available; selecting Share opens `sharedUsers/{noteId}` with that note ID.
#### Scenario: AC-002 NSH-AC-002
- **WHEN** the described sharing operation or state occurs
- **THEN** Given a read-only note, neither the editor top bar nor its action sheet exposes Share.

**Source**: `ui/editor/components/EditorNoteActionsSheet.kt`,
`navigation/Destinations.kt`, `navigation/AppNavigationHost.kt`.

### Requirement: FR-002 List people with access

The app SHALL provide the behavior described below.

*Formerly NSH-002.*

Shared Users displays the note title and the server-backed share records for the note. The
API omits the owner, so the app adds an Owner row using the authenticated profile email when
available. A returned record with the same email as the profile is not shown as a duplicate
owner row. Collaborator rows show email, a server display name or a name derived from the
email, and the Viewer/Editor role. Pending records show a Pending label.

#### Scenario: AC-003 NSH-AC-003
- **WHEN** the described sharing operation or state occurs
- **THEN** Given shares load successfully, the list contains the note title, the locally supplied Owner row when a profile email exists, and the share records returned by the API.
#### Scenario: AC-004 NSH-AC-004
- **WHEN** the described sharing operation or state occurs
- **THEN** The client displays `read_only` as Viewer and `full_access` as Editor. Pending records show Pending; the current screen does not display an Active badge.
#### Scenario: AC-005 NSH-AC-005
- **WHEN** the described sharing operation or state occurs
- **THEN** When the collaborator count is zero and loading has completed, the screen shows “No collaborators yet.” and does not show “Unable to load shared users.”, even if a load error remains in state. The locally supplied Owner row may still be visible and does not count as a collaborator.

**Source**: `ui/share/viewmodel/SharedUsersViewModel.kt`,
`ui/share/model/ShareUiModels.kt`, `ui/share/screen/SharedUsersScreen.kt`, and the
`GET /v1/notes/{itemID}/shares` description in `sharedContracts/openapi.yaml`.

### Requirement: FR-003 Invite by email

The app SHALL provide the behavior described below.

*Formerly NSH-003.*

The Share Invite screen accepts an email address and offers Viewer/read-only and
Editor/full-access. Editor is selected by default. The Invite action is enabled when the
trimmed address matches the current email validator and a request is not in progress. The
submitted address is trimmed.

#### Scenario: AC-006 NSH-AC-006
- **WHEN** the described sharing operation or state occurs
- **THEN** The form offers Viewer (“Can view but not edit”) and Editor (“Can view and edit”), with Editor selected initially.
#### Scenario: AC-007 NSH-AC-007
- **WHEN** the described sharing operation or state occurs
- **THEN** Invite is disabled while submitting and unless the trimmed email matches `^[A-Za-z0-9+_.-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$`.
#### Scenario: AC-008 NSH-AC-008
- **WHEN** the described sharing operation or state occurs
- **THEN** A successful `POST /v1/notes/{itemID}/shares` stores the returned share in Room and returns to Shared Users. The submitted request contains the trimmed email and selected role mapped to `read_only` or `full_access`.
#### Scenario: AC-009 NSH-AC-009
- **WHEN** the described sharing operation or state occurs
- **THEN** A `409` duplicate response displays “User already has access to this note.” Other invite failures display “Unable to send invite right now.”

**Source**: `ui/share/screen/ShareInviteScreen.kt`,
`ui/share/viewmodel/ShareInviteViewModel.kt`,
`data/repository/NoteShareRepositoryImpl.kt`,
`sharedContracts/test-scenarios/note_share_invite_001.json`, and
`note_share_duplicate_invite_001.json`.

### Requirement: FR-004 Change or remove access

The app SHALL provide the behavior described below.

*Formerly NSH-004.*

Manage Access lists the share records for a note. Each row can be set to Viewer, Editor, or
Delete. The Confirm action is disabled when no selection differs from the current value, or
while the screen is loading or submitting. Changed rows are sent sequentially. Successful
updates/deletions are persisted locally; after all selected changes succeed, the app returns
to Shared Users.

#### Scenario: AC-010 NSH-AC-010
- **WHEN** the described sharing operation or state occurs
- **THEN** Selecting a different permission enables Confirm; leaving all rows unchanged keeps Confirm disabled.
#### Scenario: AC-011 NSH-AC-011
- **WHEN** the described sharing operation or state occurs
- **THEN** Viewer/Editor selections call `PATCH /v1/notes/{itemID}/shares/{shareID}` with `read_only`/`full_access`; Delete calls `DELETE /v1/notes/{itemID}/shares/{shareID}`.
#### Scenario: AC-012 NSH-AC-012
- **WHEN** the described sharing operation or state occurs
- **THEN** After all selected operations succeed, their results are reflected in Room and the app returns to Shared Users.
#### Scenario: AC-013 NSH-AC-013
- **WHEN** the described sharing operation or state occurs
- **THEN** If an operation fails, the screen remains open, submitting ends, and “Unable to update access right now.” is shown. Earlier successful operations in the same multi-row submission are not rolled back by the client.

**Source**: `ui/share/screen/ManageAccessScreen.kt`,
`ui/share/viewmodel/ManageAccessViewModel.kt`,
`data/repository/NoteShareRepositoryImpl.kt`, and the update/delete shared scenarios.

### Requirement: FR-005 Find and read shared notes

The app SHALL provide the behavior described below.

*Formerly NSH-005.*

Notes marked `isShared` are available in the Folders Shared section and Home's Shared filter.
Home's All Notes results combine owned and shared notes. A note mapped to `read_only` is
non-editable in the Android editor, and a note mapped to `full_access` is editable. Home and
Folders expose mutation actions only for editable notes. The repository blocks mutations when
either the supplied note or the stored note is read-only. These are client behaviors and do
not prove server-side authorization.

#### Scenario: AC-014 NSH-AC-014
- **WHEN** the described sharing operation or state occurs
- **THEN** Given a note with `isShared=true`, it appears in the Folders Shared section and the Home Shared filter.
#### Scenario: AC-015 NSH-AC-015
- **WHEN** the described sharing operation or state occurs
- **THEN** Home's All Notes results include owned and shared notes; selecting Shared filters to shared notes.
#### Scenario: AC-016 NSH-AC-016
- **WHEN** the described sharing operation or state occurs
- **THEN** A read-only note's editor controls are disabled and Share is omitted from the editor top bar and action sheet; a full-access note remains editable.
#### Scenario: AC-023 NSH-AC-023
- **WHEN** the described sharing operation or state occurs
- **THEN** Home and Folders omit favorite, move, rename, and delete actions for read-only shared notes. The repository does not persist mutation changes for those notes.
#### Scenario: AC-024 NSH-AC-024
- **WHEN** the described sharing operation or state occurs
- **THEN** When an HTTP response rejects a note mutation, the Android repository does not apply an offline local mutation. An I/O failure without an HTTP response may use the existing local fallback for an editable note.

**Source**: `data/local/NoteDao.kt`, `data/remote/ApiMappers.kt`,
`ui/home/viewmodel/HomeViewModel.kt`, `ui/folders/viewmodel/FoldersViewModel.kt`,
`ui/common/components/NoteItemActionsSheet.kt`, `data/repository/NoteRepositoryImpl.kt`,
`ui/editor/viewmodel/NoteEditorViewModel.kt`, and
`sharedContracts/test-scenarios/note_shared_list_001.json` / `home_shared_pill_001.json`.

### Requirement: FR-006 Persist and refresh share metadata

The app SHALL provide the behavior described below.

*Formerly NSH-006.*

The app observes share records from Room. A successful list refresh replaces the cached
records for that note. Successful create/update responses are inserted locally; successful
deletion removes the matching share ID. Share records contain share ID, note ID, nullable
user ID, email, nullable display name, access role, status, inviter ID, and timestamps. Room
indexes the table by note ID and enforces a unique `(noteId, email)` index.

#### Scenario: AC-017 NSH-AC-017
- **WHEN** the described sharing operation or state occurs
- **THEN** A successful `GET /v1/notes/{itemID}/shares` refresh replaces that note's cached share rows.
#### Scenario: AC-018 NSH-AC-018
- **WHEN** the described sharing operation or state occurs
- **THEN** Create/update insert the returned row; delete removes the row by share ID.
#### Scenario: AC-019 NSH-AC-019
- **WHEN** the described sharing operation or state occurs
- **THEN** Notes' `isShared` and `accessRole` fields are retained locally and drive shared-note discovery and client editor access state.

**Source**: `data/local/NoteShareEntity.kt`, `NoteShareDao.kt`, `NoteEntity.kt`,
`data/repository/NoteShareRepositoryImpl.kt`, and `data/remote/ApiMappers.kt`.

### Requirement: FR-007 Show operation states and errors

The app SHALL provide the behavior described below.

*Formerly NSH-007.*

Shared Users and Manage Access show a loading indicator while refreshing. Shared Users keeps
loading active through Room emissions until refresh succeeds or fails. It shows “No
collaborators yet.” when no collaborator rows remain after loading ends, including when the
refresh failed; it shows the load error alongside cached collaborator rows. Invite and access
mutations show localized errors. The inspected screens expose no explicit retry control.

#### Scenario: AC-020 NSH-AC-020
- **WHEN** the described sharing operation or state occurs
- **THEN** Shared Users remains loading until its remote refresh completes or fails, even if Room emits an empty list or temporarily clears cached rows. Empty and error states use the current screen-specific strings and indicators after loading ends.
#### Scenario: AC-021 NSH-AC-021
- **WHEN** the described sharing operation or state occurs
- **THEN** A non-404 list failure leaves cached share rows in local state. When at least one cached collaborator row remains, the screen displays “Unable to load shared users.” with those rows. After loading completes with no collaborator rows, the screen shows only the empty-state message, regardless of the retained load error.
#### Scenario: AC-022 NSH-AC-022
- **WHEN** the described sharing operation or state occurs
- **THEN** Changing invite email or role clears the invite error state.

**Source**: the three sharing screens/ViewModels and `app/src/main/res/values/strings.xml`.

### Requirement: FR-008 Resolve note access roles fail-closed

The app SHALL provide the behavior described below.

*Formerly NSH-008.*

The Android client grants note editing only when the API or stored value is exactly
`full_access`. Exact `read_only`, and any missing, blank, or unrecognized value, resolve to
read-only access.

#### Scenario: AC-025 NSH-AC-025
- **WHEN** the described sharing operation or state occurs
- **THEN** Only exact `full_access` enables editing or sharing actions. Missing, blank, `read_only`, and unknown values resolve to read-only.

**Source**: `data/remote/ApiModels.kt`, `data/remote/ApiMappers.kt`,
`data/repository/NoteMapper.kt`, and `ui/editor/viewmodel/NoteEditorViewModel.kt`.

## Data And API Contract

The Android client calls the following bearer-authenticated endpoints defined in
`sharedContracts/openapi.yaml`:

| Operation | Contract behavior |
|---|---|
| `GET /v1/notes/{itemID}/shares` | Returns collaborator and invite records; the owner is omitted. `200`, `401`, `404`. |
| `POST /v1/notes/{itemID}/shares` | Accepts email and access role. `201`, `400`, `401`, `404`, `409`; duplicate note/email invites are documented as `409`. |
| `PATCH /v1/notes/{itemID}/shares/{shareID}` | Updates access role. `200`, `400`, `401`, `404`. |
| `DELETE /v1/notes/{itemID}/shares/{shareID}` | Removes a share. `204`, `401`, `404`. |

API access roles are `read_only` and `full_access`; share statuses are `pending` and
`active`. The Android app stores the share metadata in Room and sends bearer authentication
  through its existing auth interceptor. API note roles are required by OpenAPI, but the
  Android DTO accepts a missing value defensively and maps all unsupported values to
  read-only access.

## Screen And Navigation States

| Screen | Current states / behavior |
|---|---|
| Shared Users | Loading; content with owner and collaborator rows; empty message without a load error when there are no collaborators; load error alongside cached collaborator rows. The note ID is passed in the route. |
| Share Invite | Ready with Editor preselected; email validity controls the Invite action; submitting disables it; duplicate/generic error; success pops back to Shared Users. Email input and bottom action apply IME padding. |
| Manage Access | Loading; share rows with Viewer/Editor/Delete options; empty message; generic update error; successful Confirm pops back to Shared Users. |
| Folders / Home | Shared notes appear in the Shared section/filter. All Notes includes owned and shared notes. |
| Note Editor | Read-only access disables editing and omits Share from the top bar and action sheet. |

Routes use note IDs: `sharedUsers/{noteId}`, `shareInvite/{noteId}`, and
`manageAccess/{noteId}`. Back actions pop the current destination.

## Observed Behavior And Contract Discrepancies

These are source findings, not claims that the behavior is approved product intent:

- The product overview says invites can use a link or email and refers to sharing a note or
  collection. The inspected Android flow and API support email invites for notes only.
- `note_shares_list_001.json` expects role labels “Full access” / “Read only” and an
  “Active” label. The current screen displays “Editor” / “Viewer” and only renders a Pending
  label. `note_share_update_role_001.json` also expects “Full access” where the UI says
  “Editor”. Reconcile the scenario UI oracles before using them for runtime acceptance.
- The client treats share-list `404` as an empty list and clears Room, while OpenAPI describes
  `404` as Not Found. This mapping needs an approved server/product interpretation.
- Unknown share-role values map to Viewer and unknown share-status values map to Pending.
  Note access roles now fail closed: only exact `full_access` grants editing; missing, blank,
  `read_only`, and unknown note-role values resolve to read-only.
- New invitations default to Editor/full access. This is current UI state, not a security
  approval of that default.
- Multi-row access changes run sequentially and are not atomic; earlier successful changes
  remain if a later operation fails.
- The Android client source does not prove which server principals may manage shares, whether
  pending invites can read a note, or how server access changes propagate to another account.
- No sharing-specific analytics calls were found in the inspected feature code.

## Verification Evidence

The following existing tests and scenarios were inspected as source evidence; none were run
for this requirements document, and no runtime or backend acceptance result is claimed:

- `app/src/test/java/com/example/notesapp/domain/share/NoteShareRepositoryIntegrationTest.kt`
- ViewModel tests under `app/src/test/java/com/example/notesapp/ui/share/viewmodel/`.
- Integration tests for invite, list and manage-access ViewModels under that same directory.
- Compose tests for Share Invite, Shared Users and Manage Access under
  `app/src/androidTest/java/com/example/notesapp/ui/share/screen/`.
- Shared scenarios `sharedContracts/test-scenarios/note_share_*.json`,
  `note_shared_list_001.json` and `home_shared_pill_001.json`.

## Source Provenance

- Checkout: branch `codex/qa-plan-approval`, commit
  `390e5813829280fe9be656d6954463977a07aff8`.
- Product overview: `docs/product/product.md`, SHA-256
  `0610a56db80c05e480041c1101f50e71671ba5f5c81d0476fb59ad4625813222`.
- API contract: `sharedContracts/openapi.yaml`, SHA-256
  `cae3bda6381535e112122508979a44f2b75545c0a62a576fa5e69beadb28503e`.
- No callable Skill interface was exposed. The complete local
  `.agents/skills/feature-specification/SKILL.md` was read and followed.

## Approval

- The user confirmed the scope should describe current code on 2026-11-05.
- This requirements document remains a draft pending explicit product approval.
- Until approved, it must not be treated as the authoritative product acceptance oracle.
