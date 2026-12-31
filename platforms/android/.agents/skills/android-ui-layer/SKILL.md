---
name: android-ui-layer
description: Implement Compose UI with unidirectional state flow — the UI step of a planned change, a quick-change behavior screen edit, or a quick-change appearance-only change.
---

# Skill — Android UI Layer

## Purpose
Implement UI layer changes: ViewModels, UiState, UI models, UI mappers, Composable screens, and navigation wiring.

Used in two ways:

- **Within a workflow** (`bug-fixing`, `sliced-lane-generator`): implement the
  approved plan's UI State Stages.
- **Within `quick-change`** (`.agents/workflows/quick-change.md`): a `behavior` change that edits an
  existing screen, or an `appearance` change (spacing, color, icon, copy wording, reordering existing
  elements, aligning with the design system). Quick change owns the record, go-ahead,
  `ui-verification` gate, and close; this skill supplies the Composable and resource steps.

---

## Load
- `UX/design-system/README.md` — mandatory project-wide visual tokens and component contracts
- rule `ARCH` (skip if already loaded this session — L1 is session-scoped)
- rule `SUI`
- rules `NAV`, `ANL`, `L10N`, `OBS` only when Required, excepted, or newly triggered
- rule `IMPL`
- rule `SEC` when the change handles deep links, URI grants,
  permissions, WebView, exported entry points, AI/model output, or sensitive UI data
- Within a workflow: `$FEATURE_DIR/implementation-plan.md` (UiState design, UI State Stages and their
  reused registered components) and `$FEATURE_DIR/UI_contract.md`.
- Quick change: its `intent.md` (`## Decisions` or `**Design source**:` and `## Differences`).

---

## Execute

### 1. ViewModel
1. Implement or update the ViewModel using the ViewModel pattern in rule `ARCH`
2. Expose screen state as `StateFlow<UiState>` — one state object per screen
3. Handle all states: loading, success, empty, error, retry, permission
4. Emit one-off events (navigation, toast, dialog) via a separate `Channel<Event>`
5. Call use cases only — never call repositories or data sources directly
6. Do not import Retrofit, Room, or data-layer classes

### 2. UI model and mapper
1. Create or update UI model data classes if the domain model needs formatting for display
2. Create or update the Domain → UI mapper in the Presentation layer
3. Do not pass domain models directly to Composables when UI formatting is needed

### 3. Composable screen
1. Split every screen into stateless content + stateful wrapper (see rule `SUI`)
2. The stateless `Content` Composable receives `UiState` and callbacks — it does not call the ViewModel
3. Keep Composables small — extract reusable UI to `components/`
4. Use `stringResource()` for all user-visible text — **no hardcoded strings**
5. Add `Modifier.testTag("stable_name")` to all interactive elements and key content areas
6. Reuse semantic tokens from `LocalAppColors` and the registered components in the design-system Component Registry; never call a Material primitive that has a registered wrapper (the compose "Registered design-system components" rule enforces this), add raw colors, or create a parallel component style without an approved design exception

For a new screen, wire the stateful entry with `hiltViewModel()` and
`collectAsStateWithLifecycle()`, pass the immutable UiState and ViewModel
method references into the stateless Content. When adding a theme token, define it in
`AppColors.kt` and both light/dark palettes, using the existing composition-local provider.

### 4. Navigation wiring
1. Update the navigation graph if new routes are added or arguments changed
2. Pass only serializable types as navigation arguments
3. Confirm back-stack behavior matches the design

### 5. Analytics
When ANL is Required, fire approved analytics from the ViewModel — not Composables.
Use rule `OBS` for required safe diagnostics; do not add telemetry merely to satisfy a gate.

### 6. String resources
Add all new user-visible text to `res/values/strings.xml` following rule `L10N`.

---

## Output

Updated / created:
- ViewModel file
- UiState and UI model files
- UI mapper file
- Composable screen and component files
- Navigation graph (if changed)
- `strings.xml` (for all new copy)

Record the UI layer changes in `$FEATURE_DIR/summary.md` (the slice's `## Slice <ID>` section in
the sliced lane; the stage itself is recorded by `android-implementation`): files changed, UiState branches covered, testTags added, and registered components reused.

---

## Done When

**This stage is complete when all of the following are true — all must be mechanically verifiable:**
- [ ] ViewModel does not import `retrofit2.*`, `androidx.room.*`, or any data-layer class
- [ ] Composable screens do not contain business logic
- [ ] Localization source gate passes; review meaningful copy and accessibility.
- [ ] All interactive elements have `Modifier.testTag(...)` with a stable name
- [ ] UI uses `UX/design-system/README.md` semantic tokens and registered components, and documents every approved exception
- [ ] `bash harness/scripts/check-compose-rules.sh` exits 0
- [ ] UiState covers loading, success, empty, and error states
- [ ] Navigation arguments are serializable types
- [ ] Detekt passes; rule `IMPL` semantic behavior is implemented and covered by the workflow's verification.
- [ ] Build passes: `./gradlew assembleDebug`

**APPROVED →** Return to the active workflow file and proceed to the next stage defined there.
