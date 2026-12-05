---
description: Quick-change (fast mode) for logic-only refactors, bug fixes, test changes, bounded behavior or appearance changes, and low-risk new screens on one or both apps; one record, tests, gates; one agent.
---

# Workflow: Quick Change (fast mode)

Fast mode for low-risk work, entered from
[`harness-router`](../skills/harness-router/SKILL.md#choose-the-mode), which chooses this mode and
its kind. It replaces `standard-change`, `harness-planning`, or `bug-fixing` for that change.

One agent runs every stage; no separate planner, tester, or evaluator role is used. The mechanical
gates in Stage 3 are the control; the user's go-ahead in Stage 1 is needed only where the change
decides product behavior (`behavior`, `screen`).

**Platforms**: a fast change touches one app or both apps for the same bounded change; the record
lists them in `**Platforms**:`. Its mandatory gate is the common `check-quick-change.sh --platform
<app>`, run from this repo root once per affected app (it diffs that app repo against the kind's
limits; the record stays in this repo's `.scratch/`).

Load only: root `AGENTS.md`, the platform `AGENTS.md` and architecture rule, the one affected living
capability file under `docs/product/requirements/` (behavior or bug-fix kinds), and the
`android-unit-test` / `ios-unit-test` skill. A `behavior` change that edits a screen also loads
the platform UI-framework rule (`compose-rules.md` / `swiftui-rules.md`), `docs/product/design_system.md`
(Component Registry), the `ui-verification` skill, and `localization-rules.md` when copy changes. An `appearance` change loads the
UI-framework rule, the design system, and the `ui-verification` skill, plus the `design-to-ui`
skill when its design source is a frame. A `screen` change loads what `appearance` loads plus the
platform navigation rule (`NAV`) and rule `RUNTIME-EVIDENCE` for its production journey. Load any other rule only for a `Required` row. Do not
load the Harness Feature Tracker, `harness-planning`, `bug-fixing`, or the plan/test-plan templates.

```text
Record + Entry Check ⛔ → Implement → Gates + Self-check → Close
```

---

## Kinds

| `**Kind**` | Use for | Scenario Affected | `specs/` | Prod source files |
|---|---|---|---|---|
| `refactor` | Restructure without behavior change, logic layers only | `None — refactor` | none | ≤5 |
| `behavior` | Add or change behavior in one capability; may edit existing screens | `<capability>.md#AC-###` | one delta: ≤1 ADDED requirement, MODIFIED allowed, ≤3 new `AC-###`, no REMOVED | ≤12 |
| `bug-fix` | Restore an already-specified scenario whose root cause is in logic code | violated `<capability>.md#AC-###` | none | ≤5 |
| `test-only` | Add or fix tests; no production code | `None — test-only` | none | 0 |
| `appearance` | Layout, spacing, size, typography, color, icons, display copy, or order of existing elements on an existing screen | `None — appearance` | none | ≤5, existing UI view files (Android `ui/` Composables; iOS `Views/` SwiftUI views) files |
| `screen` | One [low-risk new screen](../skills/harness-router/SKILL.md#choose-the-mode) in one capability | `<capability>.md#AC-###` | one delta: ≤1 ADDED requirement, MODIFIED allowed, ≤5 new `AC-###`, no REMOVED | ≤15, new UI view files allowed |

## Entry check

Record that the router's choice still holds, then check this kind's limits. Every item must hold;
otherwise stop and return to `harness-router` with the failing item:

- [ ] [Choose the mode](../skills/harness-router/SKILL.md#choose-the-mode) still picks Fast and this
      kind: no Standard or Rigorous trigger; a `screen` is still a low-risk new screen.
- [ ] Layers: `refactor`, `bug-fix`, `test-only` touch logic only (ViewModel, use case, mapper,
      domain, data-layer logic). `behavior` may also edit UI views in **existing** files (Composables /
      SwiftUI views) and string resources (`strings.xml` / String Catalog); UI state may gain fields.
      `appearance` edits only existing UI views (Android `ui/`, iOS `Views/`) and UI resources
      (strings, drawables / asset catalogs, fonts), with no new or changed state, interaction,
      gesture, callback, or analytics. `screen` adds its one new screen.
- [ ] UI (`behavior`, `appearance`, `screen`): `appearance` follows its design source: a frame the
      user names, an approved `UI_contract.md` state, or `docs/product/design_system.md`; theme or
      shared-component edits only when the user wants every consumer to change
      (`**Shared change**: Approved — …`). An approved design-system exception is listed in the record.
- [ ] The kind's scenario rule above holds.
- [ ] Bug fixes only: a JVM unit test reproduces the defect.
- [ ] The kind's production-file limit above holds in each affected app.

`harness/scripts/check-quick-change.sh` enforces the mechanical items (paths, file limits, new
UI view files, delta shape, Rule Applicability rows; for `screen`, root navigation files, new hosts,
start-destination and deep-link changes, new data-layer files, and the registered journey); the rest
are judged here and recorded.
If any item fails later, stop, note the failing item in the record, raise `**Mode**`, and return to
`harness-router`, which picks the new workflow; `intent.md` becomes that workflow's intent or
bug-context input. Never narrow the change to stay in fast mode.

---

## Stage 1 — Record (go-ahead ⛔ for `behavior` and `screen`)

1. Create `.scratch/<YYYY-MM-DD>-<change-id>/intent.md` from
   [`quick-change-intent-template.md`](../../harness/templates/quick-change-intent-template.md).
2. `behavior`: add `specs/<capability>.md`
   ([`spec-delta-template.md`](../../harness/templates/spec-delta-template.md)) with the ADDED
   requirement and/or the full MODIFIED requirements, fill all ten `## Rule Applicability`
   rows, and write `## Approach` (3–5 lines: data flow, `UiState`/event changes, components). `NAV`, `API`, and `SEC` must be `Not applicable`; if one is triggered, raise the mode
   and return to `harness-router`. When it edits a screen, also write `**Design source**:` (a frame the user names,
   an approved `UI_contract.md` state, or the design system) for the Stage 3 conformance review.
   `screen`: the same delta, rows, and Approach (`NAV` may be `Required`; `API` and `SEC` may not), plus
   `**Design source**:` (with a frame, run the `design-to-ui` design-source steps as in step 4) and
   `**Journey**:` naming the entry you add to `docs/product/journey-registry.yaml` for the route from
   the existing screen.
3. `bug-fix`: state the root cause (triggered when <cond>, causing <behavior>) under Intent.
4. `appearance`: write `**Design source**:` and a `## Differences` table (reference value → current
   code value, file, per state). With a frame, first run the `design-to-ui` design-source steps
   (resolve the frame, export, extract `layout.json`, minimal `UI_contract.md` and `test-plan.md`)
   with `$CHANGE_DIR` as the workspace and pass `check-ui-contract.py`. States without a frame are
   out of scope; say so.
5. `behavior`, `screen`: show the user the record. ⛔ STOP for go-ahead. Then set
   `**Status**: Approved — <user, YYYY-MM-DD>`. Other kinds: the user's request is the approval; set
   `**Status**: Requested by user — YYYY-MM-DD` and continue. No tracker row is created.

Gate: `bash harness/scripts/check-quick-change.sh --platform <android|ios> "$CHANGE_DIR"` exits 0 for
each affected app.

## Stage 2 — Implement

- `behavior` / `bug-fix`: each new, changed, or violated scenario's test fails first, then passes;
  record both runs under Tests (`RED:` and `GREEN:`).
- `behavior` with screen edits: every new interactive element has a test identifier (`testTag` /
  `accessibilityIdentifier`) and every string a platform string resource; add a structural test
  (required identifiers present and in order)
  for each changed screen state and list it under Tests.
- `screen`: each new scenario's test fails first, then passes (`RED:` / `GREEN:`); every interactive
  element has a test identifier and every string a string resource; add a structural test per state
  and the registered journey test, which reaches the new screen from its entry screen through real UI
  and returns.
- `appearance`: follow the `design-to-ui` implement step (values from `layout.json` or design-system
  tokens; keep `testTag`s, semantics, content descriptions, enabled state, callbacks, analytics;
  `stringResource()`). List the existing structural test for each changed state under Tests (add a
  narrow one only when none covers it).
- `refactor`: existing tests stay unchanged and pass before and after.
- `test-only`: new or fixed tests pass; no production file changes.
- Follow rule `IMPL`: no stubs, TODOs, or no-op branches.

## Stage 3 — Gates

`$CHANGE_DIR` is the absolute workspace path. The scope gate runs from this repo root; the platform
checks run from each affected app root. Android (`android/`):

```bash
bash harness/scripts/check-quick-change.sh --platform android "$CHANGE_DIR"   # from this repo root
cd android
bash harness/scripts/check-full-source-rules.sh
./gradlew testDebugUnitTest ktlintCheck detekt assembleDebug
```

iOS (`ios/`):

```bash
bash harness/scripts/check-quick-change.sh --platform ios "$CHANGE_DIR"   # from this repo root
cd ios
bash harness/scripts/check-full-source-rules.sh
swiftlint
xcodebuild -project NotesTakingAppiOS.xcodeproj -scheme NotesTakingAppiOS -destination 'platform=iOS Simulator,name=iPhone 16' -derivedDataPath Build test -enableCodeCoverage YES
```

A `behavior` or `screen` change that adds a ViewModel or use case also runs the platform coverage gate (Android
`./gradlew :app:koverXmlReportDebug` and `bash harness/scripts/check-coverage.sh app/build/reports/kover/reportDebug.xml`;
iOS `bash harness/scripts/check-coverage.sh <xcresult>`).

A `screen` change runs `bash harness/scripts/check-journey-registry.sh --platform <android|ios> --run-one <journey-id>`
on the declared runtime. An `appearance`, `screen`, or screen-editing `behavior` change then runs the
`ui-verification` skill with `FEATURE_DIR=$CHANGE_DIR` for each changed state: review
captures, structural checks, side-by-side comparison, at most 3 fix loops, the user's approval per
state, and `ui_verification.json` passing both of its validators. A missing build, runtime, or
capture leaves the gate open; never report it as passed.

Then self-check the final diff (`git diff <base>...HEAD` plus working-tree changes) once:

- the entry check, kind, and (behavior) all ten Rule Applicability decisions still hold — any
  failure raises the mode and returns to `harness-router`;
- each new, changed, or restored scenario (refactor: unchanged behavior) has an executed test;
- screen edits use registered components, test identifiers, string resources, and the structural test;
- `appearance`: the diff changes no state, callback, gesture, navigation, or analytics (including
  new `remember`/`mutableStateOf` state in a Composable or `@State` in a SwiftUI view).
- `screen`: the new screen is still a low-risk new screen; any Standard or Rigorous trigger raises
  the mode and returns to `harness-router`.
- both apps: each app meets the same scenario, or the difference is recorded under Intent.

Gate: every command exits 0, the unit-test run has a non-zero executed count, and the self-check
holds. Record commands, exit codes, counts, and `Self-check: pass` under `## Result`.

## Stage 4 — Close

1. `behavior`, `screen`: `python3 harness/scripts/archive-change.py "$CHANGE_DIR"` merges the delta and sets
   `intent.md` to `Archived`. Other kinds: set `**Status**: Archived — YYYY-MM-DD` by hand.
2. Gate: `bash harness/scripts/check-quick-change.sh --platform <android|ios> "$CHANGE_DIR" --complete` exits 0 for each affected app (`appearance`,
   `screen`, and screen-editing `behavior` changes also need `ui_verification.json` with every state
   approved and PASS).
3. Screen edits (`behavior` with screen edits, `appearance`, `screen`): install on each affected platform (Android `./gradlew installDebug` on every connected device; iOS `xcrun simctl install booted <App.app>`); record device IDs and exit
   status under `## Result` (no device → report Blocked, not done).
4. No `docs/changes/` entry and no tracker transition are needed.

```text
Status: quick-change · <stage and result>
Done: <evidence>
Next: <user or agent> — <one action, or none>
```
