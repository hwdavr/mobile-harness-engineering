# Localization Rules

## Purpose
Platform-neutral rules for all user-visible text in both apps. The concrete APIs, file
locations, and examples are in each app's `.agents/rules/localization-rules.md`
(`android/NoteEditorAndroid/` — `strings.xml` / `stringResource()`;
`ios/NoteEditorIOS/` — String Catalog / `LocalizedStringKey`).

---

## Rules

- **String resources are mandatory** — no hardcoded user-visible text in UI views; every
  label, header, error, and accessibility string comes from the platform's localized resources.
- **One owner per string** — strings live in the platform's single resource location; do not
  duplicate copy across files.
- **Descriptive, prefixed keys** — pattern `<screen>_<component>_<type>`
  (e.g. `note_detail_title_label`, `home_empty_state_message`); never `title` or `button1`.
  Use the same key for the same copy on both platforms where practical.
- **Plurals** — count-dependent text uses the platform plural mechanism, never manual
  `if count == 1` string building.
- **Dynamic content** — use format arguments in the resource, never string concatenation.
- **Accessibility descriptions** — every non-text interactive element (icon, image button)
  has a localized accessibility description.

---

## Verification

Run the platform gate from the app root:

```bash
bash harness/scripts/check-localization-rules.sh
```

When a diff adds or changes localized copy, review only the semantic risks it introduces:
resource ownership, key naming, plural and format-argument behavior, and accessibility
descriptions for non-text controls. The platform full-source rules bundle is the required CI
evidence; review and merge approval are handled in the review workflow.
