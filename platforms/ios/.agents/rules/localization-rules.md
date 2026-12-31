# Localization Rules — iOS

Follow common L10N. Use `<App>/Localizable.xcstrings` (`<App>` = `app_target` in `harness/app.json`), including
plural variants and format arguments. Use `LocalizedStringKey`/`Text` with a catalog key or
`String(localized:)` rather than literal display copy. Non-text controls use `accessibilityLabel` with a
localized label.
Run full-source bundle; diagnose with `check-localization-rules.sh`.
