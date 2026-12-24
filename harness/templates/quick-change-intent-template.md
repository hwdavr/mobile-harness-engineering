# Quick-Change Intent Template

Write `intent.md` at the root of `.scratch/<YYYY-MM-DD>-<change-id>/` for the
[`quick-change`](../../.agents/workflows/quick-change.md) (fast mode). Keep it to one page. Its
headings follow the [standard-change template](standard-change-intent-template.md); the kind decides
which optional sections stay.

`harness/scripts/check-quick-change.sh` requires `**Mode**: fast` (legacy records: `**Lane**:
quick-change`), a valid `**Kind**`, `**Platforms**:` naming the checked app (legacy records without
it: one app), a status of Approved (`behavior`, `screen`), Requested by user (other kinds), or
Archived, and the headings Intent, Entry Check, Acceptance Criteria, Verification, and Result (legacy
records: Scenario Affected, Files, Tests). Entry Check has no unchecked box. `behavior`, `bug-fix`, and
`screen` record `RED:` and `GREEN:` runs under Verification, which maps every `AC-###` they cite.
`behavior` and `screen` keep `## Rule Applicability` with all ten rows (`API`, `SEC` may not be
Required; `NAV` only for `screen`) and a filled `## Decisions` (legacy: `## Approach`); a screen edit
or new screen lists a structural check under Verification. `screen` also keeps `**Design source**:`, a
`**Journey**:` registered in `docs/product/journey-registry.yaml`, and (at close) an approved
`ui_verification.json`; a `behavior` record that edits a screen keeps `**Design source**:` and needs
the same approved `ui_verification.json`. `appearance` keeps `**Design source**:`, a filled
`## Differences` table, a structural check under Verification, and (at close) an approved
`ui_verification.json`. `config` declares `Acceptance Criteria: None — config` and lists the build and
test commands under Verification. Delete the sections your kind does not keep. `archive-change.py` reads the
`**Status**` line.

Plans name no test file or function. Each test says what it covers in a comment directly above it
(`harness/scripts/lib/test_tags.py`): `<capability>#AC-###`, `state:<State ID>` (layout check, or the
Android review capture; on iOS a `#Preview` named by the state ID is the capture),
`keyboard-open:<input tag>` / `keyboard-dismiss:<input tag>`, and `repro:<change-id>` for a bug's
reproduction. The gates find tests by these tags and read the final runs' results from
`evidence/test-results/<platform>/` (Android JUnit XML; iOS `.xcresult`).

---

```markdown
# <change-id> — <short title>

**Mode**: fast
**Kind**: refactor / behavior / bug-fix / test-only / appearance / screen / config
**Platforms**: android / ios / android, ios
**Status**: Draft / Approved — <user, YYYY-MM-DD> (behavior, screen) / Requested by user — YYYY-MM-DD (other kinds) / Archived — YYYY-MM-DD
**Input**: "<the user's request, verbatim>"
**Design source**: <appearance, screen, and behavior that edits a screen only: `<file>.fig` node `<id>` per state / approved `UI_contract.md` state / design system>
**Journey**: <screen only: the `J-…` id registered in `docs/product/journey-registry.yaml`>
**Shared change**: <appearance only, delete unless theme or shared components change: Approved — <user, YYYY-MM-DD>>

## Intent

<One to three sentences: what changes and why. bug-fix: root cause — triggered when <cond>, causing <behavior>. config: each dependency (old → new version, patch or minor) or value (old → new).>

## Entry Check

- [x] Layers: logic only (refactor, bug-fix, test-only); behavior may also edit existing screens' Composables and `strings.xml`; appearance edits only existing `ui/` Composables and UI resources, with no state, interaction, callback, or navigation change; screen adds one new screen (UI views, a ViewModel, use-case logic) on existing repositories; config edits only existing dependency versions and config values (no production code)
- [x] No new screen or route (screen: exactly one forward route from an existing screen), no deep link, start-destination, auth-gating, or back-stack change, Room entity/DAO/migration, DTO/API, permission, platform service, new dependency or SDK, major version bump, or new analytics event; the change is undone by reverting its commit (no user-data rewrite or migration)
- [x] UI (behavior, appearance): registered design-system components and tokens only (exceptions approved and listed); behavior needs no new frame and contradicts no approved one; appearance follows its design source (otherwise not applicable — tick)
- [x] The kind's scenario rule holds (behavior: one capability, ≤1 ADDED requirement, ≤3 new `AC-###`; screen: ≤5 new `AC-###`)
- [x] Bug fixes: a JVM unit test reproduces the defect; refactors: existing tests exercise the code being restructured (otherwise not applicable — tick)

## Acceptance Criteria

<`specs/<capability>.md` — ADDED/MODIFIED FR-### (AC-###) (behavior, screen); the violated `<capability>.md#AC-###` (bug-fix); or `None — refactor` / `None — test-only` / `None — appearance` / `None — config`>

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

## Decisions

*(behavior and screen only — delete for other kinds.)* 3–5 lines on how the pieces fit, plus any
difference between the two apps.

- <data flow: repository → use case → ViewModel → screen>
- <UiState / event changes>
- <registered components, or "No screen change">

## Differences

*(appearance only — delete for other kinds.)* One row per difference, per state; values come from
the frame's `layout.json` or the design-system token.

| State | Element | Reference value | Current code value | Screen / component |
|---|---|---|---|---|
| <state> | <element> | <e.g. gap 16dp (`spacing.md`)> | <e.g. 12dp> | <name> |

## Verification

| AC / Rule | What is checked | Level |
|---|---|---|
| AC-### | <observable outcome the tagged test proves> | unit / integration / UI / device |
| Structure | <states whose layout is checked> | UI (screen edits, appearance, screen) |
| Journey | <the user path> | device (screen) |

<refactor: the existing behavior that must pass unchanged; test-only: what the added or fixed tests cover.>

- RED: <command → failing result> (behavior, bug-fix, screen)
- GREEN: <command → passing result>

## Result

<Filled before close: each gate command with exit code and executed test count, per platform; evidence
paths; then `Self-check: pass`.>
```
