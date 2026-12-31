---
description: Quick-change (fast mode) for logic-only refactors and bug fixes, tests, bounded behavior or appearance, low-risk new screens, dependency or config bumps; one or both apps; one agent.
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

In addition to the L1 and L2 context required by `AGENTS.md`, load the
`android-unit-test` / `ios-unit-test` skill. For `behavior`, `bug-fix`, and `screen`, invoke
[product-docs-start](../skills/product-docs-start/SKILL.md) and read the one affected
capability file. A change that edits or adds a screen also loads rule
`SUI`, `UX/design-system/README.md` with its `components.md` (Component Registry) and
`business-knowledge.md`, and the `ui-verification` skill, plus
rule `L10N` when copy changes; `appearance` adds the `design-to-ui` skill when its design source is a
frame; `screen` adds rules `NAV` and `RUNTIME-EVIDENCE`. Load other rules according to the
context-loading policy in `AGENTS.md`. Do not load the Harness Feature Tracker, `harness-planning`,
`bug-fixing`, or the plan templates. Skills are capabilities to use when they fit, not stages.

## Kinds

| `**Kind**` | Use for | Acceptance Criteria | `specs/` |
|---|---|---|---|
| `refactor` | Restructure without behavior change, logic layers only | `None — refactor` | none |
| `behavior` | Add or change behavior in one capability; may edit existing screens | `<capability>.md#AC-###` | one delta: ≤1 ADDED requirement, MODIFIED allowed, ≤3 new `AC-###`, no REMOVED |
| `bug-fix` | Restore an already-specified scenario whose root cause is in logic code | violated `<capability>.md#AC-###` | none |
| `test-only` | Add or fix tests; no production code | `None — test-only` | none |
| `appearance` | Layout, spacing, size, typography, color, icons, display copy, or order of existing elements on an existing screen, in existing UI view files (Android `ui/` Composables; iOS `Views/` SwiftUI views); also a purely visual defect with no state or logic cause | `None — appearance` | none |
| `screen` | One [low-risk new screen](../skills/harness-router/SKILL.md#choose-the-mode) in one capability | `<capability>.md#AC-###` | one delta: ≤1 ADDED requirement, MODIFIED allowed, ≤5 new `AC-###`, no REMOVED; new UI view files allowed |
| `config` | A patch or minor version bump of an existing dependency or plugin, or a new value for an existing config key (Android build files and `gradle.properties`; iOS `Package.resolved`, package version lines, `Config/*.xcconfig`); no new dependency, SDK, key, permission, or production code | `None — config` | none |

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
      gesture, callback, or analytics. `screen` adds its one new screen. `config` edits only existing
      dependency versions and config values, changes no production source, and is undone by reverting it.
- [ ] UI (`behavior`, `appearance`, `screen`): `appearance` follows its design source: a frame the
      user names, an approved `UI_contract.md` state, or `UX/design-system/README.md`; theme or
      shared-component edits only when the user wants every consumer to change
      (`**Shared change**: Approved — …`). An approved design-system exception is listed in the record.
- [ ] Visible `behavior`: record the design reference for each affected state under `**Design source**:`
      before approval. Check coverage using the router's [visual behavior rule](../skills/harness-router/SKILL.md#choose-the-mode).
      If a state needs a new or revised design frame, return to the router before implementation.
- [ ] The kind's Acceptance Criteria rule above holds.
- [ ] Bug fixes only: a JVM unit test reproduces the defect. Refactors only: existing tests exercise the
      code being restructured (code no test covers is a Standard refactor).

`harness/scripts/check-quick-change.sh` enforces the mechanical items (paths, new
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
     value, screen or component, per state). With a frame, first run the `design-to-ui` design-source steps
     (resolve the frame, export, extract `layout.json`, minimal `UI_contract.md`)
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

1. **Tests**, each tagged with what it covers (`harness/scripts/lib/test_tags.py`); `## Verification`
   lists the outcomes and names no test:
   - `behavior`, `bug-fix`, `screen`: each new, changed, or violated `AC-###` has a test that fails
     first, then passes; record both runs as `RED:` and `GREEN:`.
   - A screen edit or new screen: every interactive element has a test identifier (`testTag` /
     `accessibilityIdentifier`) and every string a platform string resource; a structural test
     (required identifiers present and in order) covers each changed state; `screen` adds the
     registered journey test, which reaches the new screen from its entry screen through real UI and
     returns. `appearance` tags the existing structural test of each state `state:<State ID>` (adds a
     narrow one only when none covers it).
   - `refactor`: existing tests stay unchanged and pass before and after. `test-only`: new or fixed
     tests pass and no production file changes. `config`: the full build and unit-test gates below pass
     on the new versions or values.
   - Rule `IMPL`: implemented behavior proven by tests; mechanical stub checks run in lint.
2. **Gates**: `check-quick-change.sh --platform <app>` from this repo root; from each app root
   `bash harness/scripts/check-full-source-rules.sh` plus Android
   `./gradlew testDebugUnitTest ktlintCheck detekt assembleDebug`, iOS `swiftlint` and the
   `xcodebuild … test` command in its `AGENTS.md` with `-only-testing:<unit-test-target>`.
   Read the target from the iOS platform adapter (`UNIT_TEST_TARGET`). Require a non-zero executed
   test count on each affected platform. A
   `behavior` or `screen` change that adds a ViewModel or use case also runs the coverage gate (Android
   `./gradlew :app:koverXmlReportDebug` and `bash harness/scripts/check-coverage.sh app/build/reports/kover/reportDebug.xml`;
   iOS `bash harness/scripts/check-coverage.sh <xcresult>`); pass `--min-file <path>=90`
   for each new ViewModel/use-case file per rule `TEST`, recording each threshold in Result.
   A `screen` runs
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
   merges the delta and archives `intent.md`. Apply the `product-docs-close` skill to update the
   capability index if needed and run `python3 harness/scripts/check-product-docs.py`.
   Other kinds: set `**Status**: Archived — YYYY-MM-DD`; for `bug-fix`, confirm the existing
   capability contract remains correct.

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
