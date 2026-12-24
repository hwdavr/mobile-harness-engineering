# Accepted duplicate-code matches (jscpd)

Look-alike code the user accepted rather than merged, kept so it is not argued again.

## Why they are not flagged again

The new-clone gate reports only matches **added** since a change's base commit, so an accepted match is
part of the baseline for every later change. It comes back only if a later change edits one of the two
blocks enough to make a new match; check this list first, and merge it if the two now do the same job.
This file is a record: the tool does not read it. The one-off approval the gate reads is
`evidence/jscpd-exceptions-<platform>.json` in the change workspace. No `jscpd:ignore` comment or
ignore pattern is used, because either would also hide real duplication added later.

## note-editor-links (approved by the user, 2026-12-24)

| App | First | Second | Why it stays |
|---|---|---|---|
| android | `DraftMarksJson.kt:3-9` | `EditorLinkActions.kt:7-11` | Import and declaration lines that only share a shape. |
| android | `DraftSyncJson.kt:19-24` | `DraftSyncJson.kt:63-67` | Draft fields saved and read field by field; the links line sits beside marks and formulas. |
| android | `DraftSyncJson.kt:49-57` | `DraftSyncJson.kt:73-81` | Draft fields saved and read field by field; the links line sits beside marks and formulas. |
| android | `DraftStore.kt:60-66` | `DraftStore.kt:87-93` | Draft fields saved and read field by field; the links line sits beside marks and formulas. |
| android | `EditorRecovery.kt:66-71` | `EditorRecovery.kt:68-79` | Dialog enum entries: data, not logic. |
| android | `EditorScreen.kt:146-152` | `LinkPickerScreen.kt:104-110` | Compose layout of the same shape on unrelated screens (header, button, spinner or rail). |
| android | `EditorToolbar.kt:31-37` | `SettingsScreen.kt:39-45` | Compose layout of the same shape on unrelated screens (header, button, spinner or rail). |
| android | `LinkPickerScreen.kt:89-96` | `ItemActions.kt:376-379` | Compose layout of the same shape on unrelated screens (header, button, spinner or rail). |
| android | `LinkPickerScreen.kt:157-167` | `HomeScreen.kt:155-165` | Compose layout of the same shape on unrelated screens (header, button, spinner or rail). |
| android | `EditorFormulaActions.kt:8-13` | `EditorLinkActions.kt:20-25` | Import and declaration lines that only share a shape. |
| ios | `EditorDraftStore.swift:64-69` | `NoteSync.swift:75-80` | Draft fields saved and read field by field; the links line sits beside marks and formulas. |
| ios | `EditorViewModel.swift:129-138` | `EditorViewModel.swift:130-139` | Initialiser assignments of unrelated dependencies. |

Follow-up candidate: a shared loading indicator with its label for Home and the link picker.

## note-editor-checklists (approved by the user, 2026-12-24)

| App | First | Second | Why it stays |
|---|---|---|---|
| android | `DraftItemJson.kt:11-17` | `DraftLinkJson.kt:11-17` | Two draft fields with the same list shape; each checks different positions. |
| android | `DraftSyncJson.kt:51-57` | `DraftSyncJson.kt:77-83` | The pending save and the kept draft list the same fields for different records. |
| android | `DraftStore.kt:63-70` | `DraftStore.kt:91-98` | Two draft types declare the same body fields as constructor properties. |
| android | `EditorCallbacks.kt:29-34` | `MainTabsScreen.kt:157-162` | Unrelated lists of callback properties with default values. |
| ios | `EditorDraft.swift:15-21` | `NoteSync.swift:29-34` | Two draft types with memberwise initializers for the same body fields. |
| ios | `EditorDraft.swift:16-23` | `NoteSync.swift:29-36` | Two draft types with memberwise initializers for the same body fields. |
| ios | `NoteSync.swift:54-60` | `NoteSync.swift:71-77` | Two optional draft fields decoded the same way with different checks. |
