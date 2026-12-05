---
description: Quick-change (fast mode) for logic-only refactors, bug fixes, test changes, bounded behavior or appearance changes, and low-risk new screens on one or both apps; one record, tests, gates; one agent.
---

# Workflow: Quick Change (fast mode)

Fast mode for low-risk work, entered from
[`harness-router`](../skills/harness-router/SKILL.md#choose-the-mode), which chooses this mode and
its kind. It defines **what** must be true before the change is complete, not the order in which the
agent gets there. One agent does the work; no separate planner, tester, or evaluator role is used.
The kind limits and mechanical gates are the control; the user's go-ahead is needed only where the
change decides product behavior (`behavior`, `screen`).

```text
intent.md (+ one specs/ delta) ⛔ behavior/screen only → implement and verify in any order → completion checklist → close
```

**Workspace**: `CHANGE_DIR=.scratch/<YYYY-MM-DD>-<change-id>/` (absolute path in commands).
**Platforms**: one app or both apps for the same bounded change; the record lists them and every
platform item below applies to each. The scope gate is the common `check-quick-change.sh --platform
<app>`, run from this repo root once per affected app (it diffs that app repo against the kind's
limits; the record stays here).

Load only: root `AGENTS.md`, each affected platform `AGENTS.md` and rule `ARCH`, the one affected
capability file under `docs/product/requirements/` (behavior, bug-fix, screen), and the
`android-unit-test` / `ios-unit-test` skill. A change that edits or adds a screen also loads rule
`SUI`, `docs/product/design_system.md` (Component Registry), and the `ui-verification` skill, plus
rule `L10N` when copy changes; `appearance` adds the `design-to-ui` skill when its design source is a
frame; `screen` adds rules `NAV` and `RUNTIME-EVIDENCE`. Load any other rule only for a `Required`
row. Do not load the Harness Feature Tracker, `harness-planning`, `bug-fixing`, or the plan
templates. Skills are capabilities to use when they fit, not stages.

## Kinds

| `**Kind**` | Use for | Acceptance Criteria | `specs/` | Prod source files |
|---|---|---|---|---|
| `refactor` | Restructure without behavior change, logic layers only | `None — refactor` | none | ≤5 |
| `behavior` | Add or change behavior in one capability; may edit existing screens | `<capability>.md#AC-###` | one delta: ≤1 ADDED requirement, MODIFIED allowed, ≤3 new `AC-###`, no REMOVED | ≤12 |
| `bug-fix` | Restore an already-specified scenario whose root cause is in logic code | violated `<capability>.md#AC-###` | none | ≤5 |
| `test-only` | Add or fix tests; no production code | `None — test-only` | none | 0 |
| `appearance` | Layout, spacing, size, typography, color, icons, display copy, or order of existing elements on an existing screen | `None — appearance` | none | ≤5, existing UI view files (Android `ui/` Composables; iOS `Views/` SwiftUI views) |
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
- [ ] The kind's Acceptance Criteria rule above holds.
- [ ] Bug fixes only: a JVM unit test reproduces the defect.
- [ ] The kind's production-file limit above holds in each affected app.

`harness/scripts/check-quick-change.sh` enforces the mechanical items (paths, file limits, new
UI view files, delta shape, Rule Applicability rows; for `screen`, root navigation files, new hosts,
start-destination and deep-link changes, new data-layer files, and the registered journey); the rest
are judged here and recorded.

## Contract and approval (⛔ `behavior` and `screen` only)

1. Write `$CHANGE_DIR/intent.md` from
   [`quick-change-intent-template.md`](../../harness/templates/quick-change-intent-template.md); the
   kind decides which optional sections it keeps.
   - `behavior`, `screen`: one `specs/<capability>.md` delta
     ([`spec-delta-template.md`](../../harness/templates/spec-delta-template.md)), all ten
     `## Rule Applicability` rows, and `## Decisions` (3–5 lines: data flow, `UiState`/event changes,
     components). `API` and `SEC` must be `Not applicable`, and `NAV` too unless the kind is
     `screen`; a triggered one raises the mode. A screen edit or new screen records
     `**Design source**:` (a frame the user names, an approved `UI_contract.md` state, or the design
     system); `screen` also records `**Journey**:`, the entry it adds to
     `docs/product/journey-registry.yaml` for the route from the existing screen.
   - `bug-fix`: the root cause (triggered when <cond>, causing <behavior>) under Intent.
   - `appearance`: `**Design source**:` and a `## Differences` table (reference value → current code
     value, file, per state). With a frame, first run the `design-to-ui` design-source steps
     (resolve the frame, export, extract `layout.json`, minimal `UI_contract.md` and `test-plan.md`)
     with `$CHANGE_DIR` as the workspace and pass `check-ui-contract.py`. States without a frame are
     out of scope; say so.
2. `behavior`, `screen`: show the user the record and the delta. ⛔ STOP for go-ahead, then set
   `**Status**: Approved — <user, YYYY-MM-DD>`. Other kinds: the user's request is the approval; set
   `**Status**: Requested by user — YYYY-MM-DD` and continue. No tracker row is created.

Gate: `bash harness/scripts/check-quick-change.sh --platform <app> "$CHANGE_DIR"` exits 0 for each
affected app. After it, do not ask for approval of implementation order, tests, debugging, or
repairs within the kind's limits.

## Completion checklist

The change is complete only when every item holds on every affected platform. Each item is met by
executed evidence recorded under `## Result`; a confidence statement, an unexecuted plan, or a
screenshot without assertions meets nothing.

1. **Tests**, mapped in `## Verification`:
   - `behavior`, `bug-fix`, `screen`: each new, changed, or violated `AC-###` has a test that fails
     first, then passes; record both runs as `RED:` and `GREEN:`.
   - A screen edit or new screen: every interactive element has a test identifier (`testTag` /
     `accessibilityIdentifier`) and every string a platform string resource; a structural test
     (required identifiers present and in order) covers each changed state; `screen` adds the
     registered journey test, which reaches the new screen from its entry screen through real UI and
     returns. `appearance` lists the existing structural test per state (adds a narrow one only when
     none covers it).
   - `refactor`: existing tests stay unchanged and pass before and after. `test-only`: new or fixed
     tests pass and no production file changes.
   - Rule `IMPL`: no stubs, TODOs, or no-op branches.
2. **Gates**: `check-quick-change.sh --platform <app>` from this repo root; from each app root
   `bash harness/scripts/check-full-source-rules.sh` plus Android
   `./gradlew testDebugUnitTest ktlintCheck detekt assembleDebug`, iOS `swiftlint` and the
   `xcodebuild … test` command in its `AGENTS.md`, with a non-zero executed test count. A
   `behavior` or `screen` change that adds a ViewModel or use case also runs the coverage gate (Android
   `./gradlew :app:koverXmlReportDebug` and `bash harness/scripts/check-coverage.sh app/build/reports/kover/reportDebug.xml`;
   iOS `bash harness/scripts/check-coverage.sh <xcresult>`). A `screen` runs
   `bash harness/scripts/check-journey-registry.sh --platform <app> --run-one <journey-id>` on the
   declared runtime.
3. **Runtime evidence**: An `appearance` change then runs the `ui-verification` skill with
   `FEATURE_DIR=$CHANGE_DIR` for each changed state, and so do `screen` and screen-editing `behavior`
   changes: review captures, structural checks, side-by-side comparison, at most 3 fix loops, the
   user's approval per state, and `ui_verification.json` passing both of its validators. A missing
   build, runtime, or capture leaves the item open; never report it as passed.
4. **Parity**: both apps meet the same `AC-###`, or the difference is recorded under `## Decisions`.
5. **Self-check**: re-read the final diff (`git diff <base>...HEAD` plus working-tree changes) once:
   the entry check, kind, and all ten Rule Applicability decisions still hold; every `AC-###` (refactor:
   unchanged behavior) has an executed test; screen edits use registered components, test identifiers,
   string resources, and the structural test; `appearance` changes no state, callback, gesture,
   navigation, or analytics (including new `remember`/`mutableStateOf` state in a Composable or
   `@State` in a SwiftUI view); a `screen` is still a low-risk new screen. Record `Self-check: pass`.
   Fast mode needs no review pass; the `*-code-review` and `*-test-review` skills apply when asked.
6. **Product docs**: `behavior`, `screen`: `python3 harness/scripts/archive-change.py "$CHANGE_DIR"`
   merges the delta and archives `intent.md`. Other kinds: set `**Status**: Archived — YYYY-MM-DD`.
7. **Install**: a screen edit or new screen is installed on each affected platform (Android
   `./gradlew installDebug` on every connected device; iOS `xcrun simctl install booted <App.app>`),
   device IDs and exit status recorded; no device → Blocked, not done.

Close: `bash harness/scripts/check-quick-change.sh --platform <app> "$CHANGE_DIR" --complete` exits 0
for each affected app (a screen change also needs `ui_verification.json` with every state approved
and PASS). No `docs/changes/` entry and no tracker transition are needed.

## Failures and escalation

- A failing gate or test: find the root cause, repair it within the kind's limits, re-run that check
  and every check the repair affects. Nothing restarts.
- Escalate to the user when the same check still fails after three repair attempts, the specification
  turns out wrong, or a required device, service, or tool is unavailable. Classify the failure as
  application defect, harness defect, environment, or specification gap; a harness defect goes to
  `harness-retrospective`.
- A failed entry-check item, kind limit, or Rule Applicability decision, or a Standard or Rigorous
  trigger found during the work: note it in the record, raise `**Mode**`, and return to
  `harness-router`, which picks the new workflow; `intent.md` becomes that workflow's intent or
  bug-context input. Never narrow the change to stay in fast mode.

```text
Status: quick-change · <item and result>
Done: <evidence>
Next: <user or agent> — <one action, or none>
```
