# Standard-Change Intent Template

Write `intent.md` at the root of `.scratch/<YYYY-MM-DD>-<change-id>/` for the
[`standard-change`](../../.agents/workflows/standard-change.md) workflow. It is the change's only
required planning document: it states the outcome and the constraints, not the implementation steps.
Link to living requirements, rules, and design instead of copying them.

`harness/scripts/check-quick-change.sh --platform <app>` validates it (run once per affected app):
`**Mode**: standard`; an Approved or Archived status; `**Platforms**:` naming the checked app; every
heading below; all ten Rule Applicability rows (`SEC` `Required` needs a recorded `**Mode override**`);
an `AC-###` under Acceptance Criteria; every `AC-###` of the `specs/` deltas under Verification; no open
question once Approved; and `**Design source**:` when `SUI` is `Required`. With `--complete`: Archived by
`archive-change.py`, `## Result` with gate commands, `Review:` and `Self-check: pass`, the review file
of an override, and an approved `ui_verification.json` when `SUI` is `Required`.

---

```markdown
# <change-id> — <short title>

**Mode**: standard
**Status**: Draft / Approved — <user, YYYY-MM-DD> / Archived — YYYY-MM-DD
**Platforms**: android, ios
**Input**: "<the user's request, verbatim>"
**Design source**: <SUI Required only: `<file>.fig` node `<id>` per state / approved `UI_contract.md` state / design system>
**Mode override**: <delete unless the user overrode the router: standard — approved by <user, YYYY-MM-DD>>

## Intent

<3–6 lines: the problem, the outcome, and who is affected.>

## Mode Reason

<Which Standard triggers apply, and why neither Fast nor Rigorous does (harness-router, Choose the mode).>

## Scope

- In: <user-visible changes>
- Non-goals: <explicit exclusions>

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

| AC / Rule | Android | iOS | Level |
|---|---|---|---|
| AC-### | `<TestClass.method>` | `<TestClass.method>` | unit / integration / UI / device |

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
