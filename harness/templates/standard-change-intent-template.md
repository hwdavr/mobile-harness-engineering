# Standard-Change Intent Template

Write `intent.md` at the root of `.scratch/<YYYY-MM-DD>-<change-id>/` for the
[`standard-change`](../../.agents/workflows/standard-change.md) workflow. It is the change's only
required planning document: it states the outcome and the constraints, not the implementation steps.
Link to living requirements, rules, and design instead of copying them.

`harness/scripts/check-quick-change.sh --platform <app>` validates it (run once per affected app):
`**Mode**: standard`; an Approved or Archived status; `**Platforms**:` naming the checked app; every
heading below; a filled `## Impact` naming the affected screens and components (no source files) and one
requirement (or `none — <reason>`); all ten Rule Applicability rows (`SEC` `Required` needs a recorded `**Mode override**`);
an `AC-###` under Acceptance Criteria; every `AC-###` of the `specs/` deltas under Verification, which names no test file or function; no open
question once Approved; and `**Design source**:` when `SUI` is `Required`. With `--complete`: Archived by
`archive-change.py`, `## Result` with gate commands, `Review:` and `Self-check: pass`, the review file
of an override, and an approved `ui_verification.json` when `SUI` is `Required`; and, when `tasks.md` exists, every task
checked with its commit ([`tasks-template.md`](tasks-template.md)); and every `AC-###` of the deltas has a tagged
test that passed.
A committed, unchanged record reads the tags from the app commit recorded with it, so tests that later
changes add, rename or move do not count against it.

Plans name no test file or function. Each test says what it covers in a comment directly above it
(`harness/scripts/lib/test_tags.py`): `<capability>#AC-###`, `state:<State ID>` (layout check, or the
Android review capture; on iOS a `#Preview` named by the state ID is the capture),
`keyboard-open:<input tag>` / `keyboard-dismiss:<input tag>`, and `repro:<change-id>` for a bug's
reproduction. The gates find tests by these tags and read the final runs' results from
`evidence/test-results/<platform>/` (Android JUnit XML; iOS `.xcresult`).

---

```markdown
# <change-id> — <short title>

**Mode**: standard
**Status**: Draft / Approved — <user, YYYY-MM-DD> / Archived — YYYY-MM-DD
**Platforms**: android, ios
**Input**: "<the user's request, verbatim>"
**Design source**: <SUI Required only: `<file>.fig` node `<id>` per state / approved `UI_contract.md` state / design system>
**Mode override**: <delete unless the user overrode the router: standard — approved by <user, YYYY-MM-DD>>
**Depends on**: <delete unless this is a later part of a chain: <change-id> it waits for>

## Intent

<3–6 lines: the problem, the outcome, and who is affected.>

## Mode Reason

<Which Standard triggers apply, and why neither Fast nor Rigorous does (harness-router, Choose the mode).>

## Scope

- In: <user-visible changes>
- Non-goals: <explicit exclusions>
- Chain: <delete unless shipped as parts: the change-ids in order, this one first>

## Impact

<Written by the `impact-analysis` skill (.agents/skills/impact-analysis/SKILL.md); references, not copies.>

- **Anchors**: <screens, routes, entities, strings, APIs, events>
- **Code**: <android: screens and components — role; other users> / <ios: …>
- **Related requirements (must not regress)**: <capability>.md#AC-###, …
- **Contracts**: <openapi / journey / analytics / components / strings, or none — reason>
- **Existing tests**: <behavior already covered; gaps>
- **Platform differences**: <or none>
- **Knowledge**: <docs/knowledge/… — lesson, or none found>

## Acceptance Criteria

- `specs/<capability>.md` — ADDED FR-### (AC-###, AC-###); MODIFIED FR-### (AC-###)
- <or, with no behavior change: the existing `<capability>.md#AC-###` this change must keep passing>

## Rule Applicability

Vocabulary and triggers: `harness/templates/rule-applicability-template.md`.

| Rule ID | Decision | Trigger / reason and planned evidence |
|---|---|---|
| ARCH | Required | <layers touched> |
| IMPL | Required | <real branches and callbacks> |
| TEST | Required | <test levels below> |
| SUI | <decision> | |
| L10N | <decision> | |
| NAV | <decision> | |
| API | <decision> | |
| OBS | <decision> | |
| ANL | <decision> | |
| SEC | Not applicable — <reason> | |

## Decisions

<Each consequential choice: options → choice → why. Data, API, navigation, and cross-platform
differences belong here. "None." when there are none.>

## Verification

| AC / Rule | What is checked | Level |
|---|---|---|
| AC-### | <observable outcome the tagged test proves> | unit / integration / UI / device |
| Related AC-### (from Impact) | <existing behavior that must stay green>, or `not affected — <why>` | regression |

- Runtime evidence: <ui-verification states, journey, real-device boundary test, or "none — no runtime change">
- Triggered gates: <coverage, L10N checker, API contract, analytics validator, journey registry>
- Independent review: <no — no trigger / yes — evaluator (Independent review) because <trigger>>

## Open Questions

None.

## Result

<Filled before close: each gate command with exit code and executed test count, per platform;
evidence paths; `Review: <self-review | independent: <path>> — <n> blocking (resolved), <n> non-blocking`;
remaining non-blocking risks; then `Self-check: pass`.>
```
