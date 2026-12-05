# Quick-Change Intent Template

Write `intent.md` at the root of `.scratch/<YYYY-MM-DD>-<change-id>/` for the
[`quick-change`](../../.agents/workflows/quick-change.md) (fast mode). Keep it to one page.
`harness/scripts/check-quick-change.sh` requires every heading below, `**Mode**: fast` (legacy records:
`**Lane**: quick-change`), a valid `**Kind**`, `**Platforms**:` naming the checked app (legacy records
without it: one app), a status of Approved (`behavior`, `screen`), Requested by user (other kinds), or
Archived, no unchecked entry-check box, and (behavior,
bug-fix, screen) `RED:` and `GREEN:` runs under Tests. A `behavior` or `screen` record also keeps
`## Rule Applicability` with all ten rows (`API`, `SEC` may not be Required; `NAV` only for `screen`), a
filled `## Approach`, and, when it edits or adds a screen, a structural test under Tests; other kinds delete
those two sections. A `screen` record also keeps `**Design source**:`, a `**Journey**:` registered in
`docs/product/journey-registry.yaml`, and (at close) an approved `ui_verification.json`; a `behavior`
record that edits a screen keeps `**Design source**:` and needs the same approved `ui_verification.json`. An `appearance` record
keeps `**Design source**:`, a filled `## Differences` table, a structural test under Tests, and (at close)
an approved `ui_verification.json`; other kinds delete those. `archive-change.py` reads the `**Status**` line.

---

```markdown
# <change-id> — <short title>

**Mode**: fast
**Kind**: refactor / behavior / bug-fix / test-only / appearance / screen
**Platforms**: android / ios / android, ios
**Status**: Draft / Approved — <user, YYYY-MM-DD> (behavior, screen) / Requested by user — YYYY-MM-DD (other kinds) / Archived — YYYY-MM-DD
**Input**: "<the user's request, verbatim>"
**Design source**: <appearance, screen, and behavior that edits a screen only: `<file>.fig` node `<id>` per state / approved `UI_contract.md` state / design system>
**Journey**: <screen only: the `J-…` id registered in `docs/product/journey-registry.yaml`>
**Shared change**: <appearance only, delete unless theme or shared components change: Approved — <user, YYYY-MM-DD>>

## Intent

<One to three sentences: what changes and why. bug-fix: root cause — triggered when <cond>, causing <behavior>.>

## Entry Check

- [x] Layers: logic only (refactor, bug-fix, test-only); behavior may also edit existing screens' Composables and `strings.xml`; appearance edits only existing `ui/` Composables and UI resources, with no state, interaction, callback, or navigation change; screen adds one new screen (UI views, a ViewModel, use-case logic) on existing repositories
- [x] No new screen or route (screen: exactly one forward route from an existing screen), no deep link, start-destination, auth-gating, or back-stack change, Room entity/DAO/migration, DTO/API, permission, platform service, dependency, or new analytics event
- [x] UI (behavior, appearance): registered design-system components and tokens only (exceptions approved and listed); behavior needs no new frame and contradicts no approved one; appearance follows its design source (otherwise not applicable — tick)
- [x] The kind's scenario rule holds (behavior: one capability, ≤1 ADDED requirement, ≤3 new `AC-###`; screen: ≤5 new `AC-###`)
- [x] Bug fixes: a JVM unit test reproduces the defect (otherwise not applicable — tick)
- [x] Production source files (per affected app): ≤15 (screen), ≤12 (behavior), ≤5 (refactor, bug-fix, appearance), none (test-only)

## Scenario Affected

<`<capability>.md#AC-###` (behavior: delta in `specs/<capability>.md`; bug-fix: violated scenario), or `None — refactor` / `None — test-only` / `None — appearance`>

## Rule Applicability

*(behavior and screen only — delete for other kinds; `NAV` may be Required only for screen.)* Vocabulary and triggers:
`harness/templates/rule-applicability-template.md`.

| Rule ID | Decision | Trigger / reason and planned evidence |
|---|---|---|
| ARCH | Required | <layers touched> |
| IMPL | Required | <real branches and callbacks> |
| TEST | Required | <tests below> |
| SUI | <decision> | |
| L10N | <decision> | |
| NAV | Not applicable — <reason> | |
| API | Not applicable — <reason> | |
| OBS | <decision> | |
| ANL | <decision> | |
| SEC | Not applicable — <reason> | |

## Approach

*(behavior and screen only — delete for other kinds.)* 3–5 lines on how the pieces fit: data flow
(repository → use case → ViewModel → screen), `UiState` fields or events added, and the registered
components a screen edit uses.

- <data flow>
- <UiState / event changes>
- <registered components, or "No screen change">

## Differences

*(appearance only — delete for other kinds.)* One row per difference, per state; values come from
the frame's `layout.json` or the design-system token.

| State | Element | Reference value | Current code value | File |
|---|---|---|---|---|
| <state> | <element> | <e.g. gap 16dp (`spacing.md`)> | <e.g. 12dp> | <path> |

## Files

- `<path>` — <what changes>

## Tests

- `<TestClass.testName>` — <scenario or preserved behavior it proves>
- `<Feature>StructureTest.<state>` — structural check: required test identifiers (`testTag` / `accessibilityIdentifier`) present and ordered (behavior with screen edits, appearance, screen)
- `<JourneyTest.method>` — production journey from the entry screen to the new screen and back (screen)
  - RED: <command → failing result> (behavior, bug-fix, screen)
  - GREEN: <command → passing result>

## Result

<Filled after Stage 3: each gate command, exit code, and executed test count, then `Self-check: pass`.>
```
