---
name: feature-specification
description: Specify and clarify a feature or enhancement by writing intent.md and specs/ requirement deltas in its dated change workspace.
---

# Skill — Feature Specification (Specify + Clarify)

Invoke [product-docs-start](../product-docs-start/SKILL.md). The dated change workspace **is** the
specification of a change: `intent.md` (what and why, user stories, flow, product decisions, UI
scope) and any `specs/<capability>.md` requirement deltas for behavior changes. Living
capability files in `docs/product/requirements/` state delivered behavior only and are not edited
here; `archive-change.py` merges the deltas into them after delivery.

## Purpose

Turn a request into an approved, unambiguous change. A rigorous-mode feature is delivered in the
sliced lane: one slice per independently deliverable, independently testable user story — one story
or more.

Specify only a change [`harness-router`](../harness-router/SKILL.md#choose-the-mode) routed to
Rigorous mode. If the change now looks lower-risk, stop and return to the router, which picks the
mode.

Describe WHAT and WHY only. Do not choose libraries, classes, or files; do not write code; do not
plan slices or tasks; do not invent product decisions; do not create visual designs. For UI scope, the
`ux-design` contract step writes `UI_contract.md` at the end of this stage; UX Design draws the frames after approval.

## Load

- L1 rules (skip if already loaded this session).
- Approved product context and any selected roadmap item from the `product-docs-start` skill. Reuse
  confirmed decisions and cite the roadmap ID in `intent.md` when applicable. Resolve the
  selected feature's own scope and acceptance criteria here.
- `harness/templates/intent-template.md` and `spec-delta-template.md`.
- `docs/product/requirements/README.md`, then every affected capability file **in full**.
- `harness/templates/capability-spec-template.md` when a capability file must be converted.

## Execute

### 1. Capture the request

Record the user's words verbatim for the **Input** line of `intent.md`. Preserve concrete anchors:
named screens, entry points, roles, copy, non-goals. Save supplied screenshots or mockups unchanged
under `<workspace>/design/` for UX Design.

### 2. Set up the workspace

- Reuse the selected roadmap item's ID, or choose a lowercase kebab-case `<feature-id>`.
  Create `.scratch/<YYYY-MM-DD>-<feature-id>/`
  (local date) with `summary.md` from `harness/templates/summary-template.md` and the
  `harness-planning` stage profile.
- Add the Harness Feature Tracker row in `docs/product/product.md` (status `Planning`, link label
  = the workspace path) and run `bash harness/scripts/check-feature-lifecycle.sh`.

### 3. Capture intent — `intent.md`

Fill the template: Problem, Proposed Outcome with `SC-###` success criteria, Affected Users and
Systems with the capability table, Constraints (out of scope, assumptions), Open Questions. Set
`**UI scope**: Yes — <screens>` when any screen's appearance or states change, else `No`.

### 4. Specify — `specs/<capability>.md`

For a rigorous refactor, record scope and preserved behavior in `intent.md`.
Reference existing requirements where applicable. Behavior-preserving changes need no delta.

For a behavior change, write one delta per affected capability.

- `## ADDED Requirements` continue the file's `FR-###` and `AC-###` sequences; never reuse an ID.
  `## MODIFIED Requirements` restate the whole requirement under its existing `FR-###`.
  `## REMOVED Requirements` give a `**Reason**:`.
- One `#### Scenario: AC-###` per outcome the requirement promises: happy path plus each
  fallback, error, boundary, and compatibility outcome.
  For example, when user or localized text must fit in a constrained component, specify what
  happens on overflow and what accessibility exposes. Pair a long folder name with a large note
  count in one scenario when both must fit on the same card.
- MODIFIED or REMOVED against a capability file that still uses a status table: first convert
  that file to `capability-spec-template.md` format without changing behavior, and say so.
- A new capability starts its delta with `# <Title>` and `**User goal**:`; do not create the
  living file.

### 5. Stories and decisions — `intent.md`

- Write `## User Scenarios` with one story per independently deliverable change, each listing its
  `<capability>.md#FR-###`; a change that does not split has exactly one story (`US-1`). Never
  split or merge stories to change the approval count. Each story becomes one slice.
- For a rigorous refactor, describe each slice's regression outcome. In `**Requirements**`, cite
  existing `<capability>.md#FR-###` where applicable and use `intent.md#SC-###` for internal outcomes.
- Write `## Invariants`: what must stay true across every story, whatever the user does or whatever
  fails. A requirement says what one action does; an invariant says what nothing may break. Logic and
  UI share the list: "a note is never lost or saved twice" and "the status never says Saved before
  the server confirms" are both invariants. Keep at most eight, and state the outcome, not the mechanism.
- For each invariant, walk the failures that could break it: retry, offline, timeout, timeout after
  the server committed, a late or overlapping response, process death, and upgrade with existing data.
  Write one `AC-###` scenario per case that applies, never two outcomes in one scenario, and cite them
  in **Proven by**. That column is the change's failure matrix; do not write a second one.
- Add **Key Entities** when data is involved and **User Flow and Navigation** when routes or the
  back stack change.
- Record each product choice and its rejected alternatives under **Product Decisions**.
- Do not list screen states here: the UI contract step enumerates them in `UI_contract.md`.

### 6. Clarify — resolve the open questions

Mark every unresolved product decision as `[NEEDS CLARIFICATION: <question>]`, then resolve them with
the router's [Clarify](../harness-router/SKILL.md#clarify) protocol: technical facts looked up, not
asked; rounds of every question whose prerequisites are settled, highest impact first, each with a
recommended answer that "yes" accepts; low-impact guesses listed under Assumptions. After each round,
re-check the mode: until approval it is provisional, so answers that remove every Rigorous trigger
move the change to `standard-change` (rewrite `intent.md` on the standard template with the reason; the deltas carry over), and answers
that add one keep it here. After each answer:

- record it in `intent.md` under `## Clarifications` → `### Session <YYYY-MM-DD>` as `- Q: … → A: …`;
- update the affected requirement, scenario, or story text immediately and remove the marker.

Repeat until no `[NEEDS CLARIFICATION` remains and every Review Checklist item holds. Set the
`intent.md` **Status** to `Clarified`.

### 7. Gate

```bash
bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> harness-planning specify .scratch/<YYYY-MM-DD>-<feature-id>
```

The `specify` gate records the stage when it passes. Add the artifact paths and a one-line excerpt
in `summary.md`.

### 8. UI contract and data check *(UI scope)*

Invoke [`ux-design`](../ux-design/SKILL.md) steps 1–2 only: the state inventory, Frame Plan, Data Needs,
and the `ui-contract` gate. Draw nothing. A missing state or data item that changes behavior is a
specification gap: fix it in `intent.md` or the deltas, then rerun both gates.

## Approval

- **UI scope, or two or more stories**: ⛔ STOP. Set the tracker to `Awaiting specification approval` and
  present `intent.md` and any required `specs/` deltas now. For UI scope, also show the Frame Plan with
  its total, and the Data Needs gaps. On explicit approval set the `intent.md` **Status** to
  `Approved — <user>, <YYYY-MM-DD>` and, for UI scope, the `UI_contract.md` **Screen list** to
  `Confirmed — <user>, <YYYY-MM-DD>`. Continue with UX Design (UI) or Implementation Plan.
- **One story without UI scope**: do not stop here. The change is approved together with the plans in
  one review at the end of the Implementation Plan stage.

After approval, scope changes return to this skill for re-approval. Record SHA-256 values where
required by the owning workflow.

## Done When

- [ ] `intent.md` and any required behavior-change deltas exist.
- [ ] No `[NEEDS CLARIFICATION]` remains; the Clarifications log records every answer.
- [ ] IDs continue each capability's sequence; every outcome has its own scenario.
- [ ] `intent.md` declares `**UI scope**` and, when routes change, User Flow and Navigation.
- [ ] `intent.md` has one or more user stories, each listing its requirements.
- [ ] `## Invariants` lists each invariant with its scope, criteria, and stories, or `None — <reason>`.
- [ ] Workspace, `summary.md`, and tracker row exist; the `specify` gate exits 0.
- [ ] UI scope: `UI_contract.md` has its Frame Plan total and Data Needs, and the `ui-contract` gate exits 0.
