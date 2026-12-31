# Localization Rules — Android

Follow common L10N. Use `app/src/main/res/values/strings.xml` and localized variants as the single resource
owner. Use `stringResource(R.string.key)` and localized `contentDescription` for non-text interactive
controls.
- Counts: plurals resource and `pluralStringResource(R.plurals.key, count, count)`.
- Dynamic values: resource format arguments, e.g. `stringResource(R.string.note_shared_by_label, ownerName)`.
Run full-source bundle; diagnose with `check-localization-rules.sh`.
