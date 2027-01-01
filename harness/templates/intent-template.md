# Intent Template (Specify + Clarify)

Write `intent.md` at the root of the change workspace `.scratch/<YYYY-MM-DD>-<feature-id>/`. It
is the change's product specification, in the originator's terms: what is wanted, why, for whom,
under which constraints, delivered as which user stories. Requirement deltas live in
`specs/<capability>.md` (`spec-delta-template.md`). The screen-state inventory lives in
`UI_contract.md`, written at the end of Specify & Clarify and confirmed with this file; this file only
says whether the change has UI scope. Approval covers
`intent.md` and every file in `specs/`; `implementation-plan.md` records each SHA-256, so a later
edit requires re-approval. The `**Status**` line is excluded from the hash.

Writing rules:

- Describe WHAT and WHY, never HOW: no libraries, classes, files, or APIs.
- Cite requirements with their capability: `drawing.md#FR-008`.
- Write one user story per independently deliverable, independently testable change; a change that
  does not split has exactly one story (`US-1`). Each story is one slice. Never split or merge
  stories to steer the approval count.
- **Invariants** hold logic and UI in one list of at most eight rows. *Scope* is `Logic`, `UI`, or
  `Logic + UI`; *Proven by* cites `<capability>#AC-###` (a refactor: `intent#SC-###`), at least one of
  them in this change's scope. When the change has none, replace the table with `None — <reason>`.
- Mark each open product decision as `[NEEDS CLARIFICATION: <question>]` under Open Questions
  (at most three open at a time). Move each answer to Clarifications; an `Approved` intent has none open.
- A bug fix that restores already-specified behavior writes no intent; it cites the violated
  `FR-###`/`AC-###` in `implementation-plan.md`.
- Remove sections marked *(include when …)* that do not apply.

---

```markdown
# <feature-id> — <Feature title>

**Mode**: rigorous
**Author**: <originator>
**Status**: Draft / Clarified / Approved — <user, YYYY-MM-DD> / Archived — YYYY-MM-DD
**Input**: "<the user's request, verbatim>"
**UI scope**: Yes — <affected screens> / No

## Problem

<What can't be done today, or what causes pain.>

## Proposed Outcome

- <What better looks like: one bullet per user-visible change. Mark **BREAKING** changes.>

**Success criteria**

- **SC-001**: <measurable, technology-agnostic outcome>

## Affected Users and Systems

- **Users**: <who is affected and how>
- **Systems**: <screens, modules, services, contracts, by name; no implementation>

| Capability | Delta file | Change |
|---|---|---|
| `<capability>` | `specs/<capability>.md` | ADDED FR-###; MODIFIED FR-### |

## User Scenarios

### US-1 — <Brief title> (Priority: P1)

<The user journey in plain language.>

**Why this priority**: <value and reason for its rank>
**Independent Test**: <how this story alone is verified and what value it delivers>
**Requirements**: <capability>.md#FR-###, <capability>.md#FR-###

## Invariants

| ID | Must always hold | Scope | Proven by | Stories |
|---|---|---|---|---|
| INV-1 | <what no action, failure, or timing may break> | Logic + UI | `<capability>#AC-###`, `<capability>#AC-###` | US-1 |

## Key Entities *(include when data is involved)*

- **<Entity>**: <what it represents, key attributes, relationships>

## User Flow and Navigation *(include when a route, destination, or back stack changes)*

- **Entry**: <route or source screen>
- **Back/cancel**: <exact behavior>
- **Success**: <destination or state>
- **Error recovery**: <destination or state>

## Constraints

- <Platform, privacy, performance, design-system, or compatibility limits>

**Out of scope**

- <explicit non-goal>

**Assumptions**

| # | Assumption | Risk if wrong |
|---|---|---|
| A1 | <assumption> | <impact> |

## Product Decisions

| Decision | Chosen | Alternatives considered | Reason |
|---|---|---|---|
| <decision> | <choice> | <rejected options> | <why> |

## Open Questions

None.

## Clarifications

### Session YYYY-MM-DD

- Q: <question asked> → A: <answer> (updated `<capability>.md#FR-###`)

## Review Checklist

- [ ] No open questions remain here or in `specs/`.
- [ ] The capability table matches the files in `specs/`.
- [ ] Every story lists its requirements, and every ADDED/MODIFIED requirement belongs to a story.
- [ ] Every invariant names its stories and has one scenario per failure case that could break it.
- [ ] `**UI scope**` says Yes exactly when a screen's appearance or states change.
- [ ] Success criteria are measurable and technology-agnostic.
- [ ] Scope and assumptions are explicit; no implementation details.
```
