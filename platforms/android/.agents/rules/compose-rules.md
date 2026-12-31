# Compose Rules

Android mechanics for rule `SUI`. Resolve and read its common UI invariants first. Use the
`android-ui-layer` skill for implementation.

- Stateful Screen uses `hiltViewModel`/`collectAsStateWithLifecycle`; stateless Content takes immutable
  UiState and callbacks. One `<Feature>Screen.kt` per destination with its private helpers; extract
  repeated components to `components/`.
- Use `Modifier.testTag` with descriptive names. Register dynamic tags in
  `docs/harness/documented-dynamic-test-tags.json` (source file, template, source type, line pattern).
- Use `stringResource`/`pluralStringResource` per L10N. All raw color values in `AppColors.kt`;
  `LocalAppColors.current.<semanticToken>` in views, LightAppColors and DarkAppColors both provide new
  tokens; no global singleton colors. Use LazyColumn/stable key for lists.
- Edge-to-edge: every public `*Screen` under `screen/` takes `parentPadding` passed by AppNavigationHost and
  consumes it at root or uses real `statusBarsPadding`/`systemBarsPadding`. Applies to routes without bottom
  bar too. `check-edge-to-edge-insets.sh` detects missing source insets; review captures include them, even
  when tests lack bars.

## Keyboard / sheets

- Dismiss/restore bottom toolbar using `WindowInsets.isImeVisible`; use `imePadding` or equivalent. The only
  toolbar-visible alternative is `screen-toolbar-stays-visible` with a documented reason in `UI_contract.md`
  (`- Toolbar stays visible (<input tag>): <reason>` in IME State Coverage) and implementation plan when
  present. Toolbar stays above actual keyboard, no focused-field overlap, usable scrollable results;
  prove geometry on production Activity.
- For editable sheets use `sheet-stays-open` and distinct keyboard-visible Pen frame. Sheet stays open on
  focus and expands above IME; use native drag handle and scrim/swipe exit per SUI.
- Bottom buttons follow `UX/design-system/visual-rules.md`; real WindowInsets, read navigation height
  outside sheet and pass in if sheet reports none. Check keyboard open/closed gaps on device/emulator.

Run full-source gate (Compose/localization/inset checks). For evidence follow RUNTIME-EVIDENCE and
`ui-verification`.
