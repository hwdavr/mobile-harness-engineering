---
name: harness-router
description: Route Android and iOS product discovery, delivery, fixes, reviews, QA, harness upkeep and resumptions to the appropriate workflow or skill. Skip general questions.
---

# Harness Router

Identify the user's outcome, select the existing project entry point, and continue at
the first incomplete stage supported by evidence. Keep routing thin: workflows own
stage order, role assignments, gates, approval stops, and completion criteria.

Route product-wide discovery and roadmap decisions to [product-explore](../product-explore/SKILL.md)
before continuation checks or delivery mode selection. Keep a request to deliver a specific
roadmap item in the delivery flow below. A request to explore an installed app uses QA routing.

## Resolve project context

- Resolve every path below from the consuming application's repository root.
  Common instructions live in this repo's `.agents/` and `harness/`; platform rules, skills,
  and gates live in each app folder (`android/`, `ios/`).
- Read the root `AGENTS.md`, the platform `AGENTS.md`, the platform architecture rule (`android-architecture.md` / `ios-architecture.md` in each affected app), and
  rule `TEST` once per session. The consuming project's
  explicit routing instructions take precedence over a shared harness index.
- Use the conversation and affected living capability requirements under
  `docs/product/requirements/` to understand intent. Follow
  rule `PRODUCT-DOCS` for requirement changes.
- Load the relevant approved product context as defined by rule `PRODUCT-DOCS` before deciding
  the route. For a selected roadmap item, carry its ID, outcome, platforms, dependencies and
  relevant decisions into the owning workflow. Cite the roadmap ID in the feature intent and
  reuse it for a new workspace when applicable. Clarify only open decisions for that change.
- For new features, enhancements, UI changes, bugs, or changed scope, clarify
  below, then choose the mode in [Choose the mode](#choose-the-mode). This router is the only place a
  mode is chosen; workflows assume it. A clearly worded outcome alone is insufficient. A routing
  decision does not grant implementation or acceptance approval.

## Check for a continuation

When the request resumes earlier work or asks what comes next, inspect the Harness Feature
Tracker in `docs/product/product.md`. Follow the workspace linked by the tracker, then inspect
its `intent.md` (`**Mode**` and Status) and, in rigorous mode, `summary.md`,
`implementation-plan.md`, `tasks.md`, the slice sections of `summary.md`, and `review.md`.
Load only the candidate work needed to identify the target.

- Continue the work clearly identified by the request and evidence. Ask which target
  the user means only when several candidates remain plausible.
- Before selecting tracked work, run
  `bash harness/scripts/check-feature-lifecycle.sh`. Failure blocks selection;
  report the inconsistency and use the harness-maintenance route for diagnosis.
- Use recorded status and approvals, rather than folder location, timestamps, or
  the mere existence of an artifact. `Blocked` means inspect the recorded blocker.
  Pending approvals or human review remain pending until their owning workflow's
  conditions are met. `Complete` is not authorization for another implementation.
- A clearly new request can proceed independently of unrelated open work. Preserve
  existing edits and evidence; do not replace an earlier workspace or summary.

## Clarify

One protocol for requirement questions in every mode, used here before a mode is final and again by
`standard-change` and `feature-specification` for their open questions. `product-explore` reuses
Facts first and Ask in rounds at product scope, with its own stopping condition. Reuse recorded
scope for unchanged approved work.

| Scope fact | Establish from the request, conversation, and focused repository inspection |
|---|---|
| Outcome and boundaries | What must the user be able to do end to end? What is excluded? |
| Journeys and states | Which existing or new flows and important states change? |
| Data and external dependencies | Does this affect persistence, migration, APIs, sync, permissions, or platform services? |
| Delivery dependencies | Is this one cohesive change, or does it need ordered, independently deliverable behaviors? |
| Verification | What observable result proves success, and which test/runtime boundaries are involved? |

1. **Facts first.** Mark each scope fact known (with its source) or open. Settle technical facts by
   inspecting the requirements and code (a read-only subagent for a broad search; the
   [`impact-analysis`](../impact-analysis/SKILL.md) skill is the full sweep), never by asking the
   user. Ask the user only for product decisions: outcome, scope, behavior, priorities. Do not ask
   them to estimate file counts, architecture, or complexity.
2. **Ask in rounds.** Each round asks every open decision whose prerequisites are settled, numbered
   and highest impact first (scope, security and privacy, user experience, then technical defaults).
   Each question says in one line why it matters and gives a recommended answer worded so that "yes"
   accepts it, plus the alternatives when there are few. A question that depends on another open
   answer waits for a later round. Guess only low-impact defaults, and list each guess as an
   assumption the user can correct.
3. **Re-check the mode after every round.** Re-apply [Choose the mode](#choose-the-mode) to the
   answers. Until approval the mode is provisional: it moves up or down with what the answers reveal,
   and the move and its reason are recorded (`**Mode**` and Mode Reason in `intent.md`, or the status
   line before one exists), carrying the artifacts forward. Details that stay within the mode's
   triggers change nothing.
4. **Stop** when no decision is open and nothing was assumed silently. Restate the outcome, scope,
   exclusions, and mode in a few lines and get the user's confirmation; inside a workflow, its
   approval stop is that confirmation.

Fast mode asks only when a fact that decides the route or the kind is open; a clearly worded
refactor, bug fix, or appearance change goes straight to its workflow. While answers are pending,
continue read-only investigation, report "Route: undecided — scope clarification" with the open
decisions, and do not create a workspace, transition the tracker, or start delivery on a guessed
mode. Never turn a missing answer into a small-feature assumption. If the user wants help shaping
the idea first, explore options with them and start a mode only when they want to proceed.

## Choose the mode

Modes are chosen by risk and uncertainty — behavioral, architectural, security and privacy impact,
reversibility, cross-app dependencies, and existing test coverage — never by changed-file count or
the number of apps. Defects go through the same checks as other work. For a UI request, inspect
current-state evidence (the screen and its code) first, to tell a defect from a wanted change. After
[Clarify](#clarify), apply these in order and stop at the first match:

1. **Rigorous** → `harness-planning` (planning, then the sliced lane; a defect → `bug-fixing`):
   - rule `SEC` would be `Required`: authentication or authorization, session or token handling,
     sensitive storage, exported components or IPC, network/TLS, WebView, AI/model, or a new SDK
     that handles network, auth, analytics, or user data or runs at app start;
   - a change a plain revert cannot undo: a destructive or data-rewriting database migration, a
     migration of user data, or a breaking API, public, or server-side contract change;
   - auth-gating navigation or a deep link (an external entry point);
   - complex concurrency, or a major architecture change;
   - product behavior still too uncertain to write acceptance criteria for. Size alone is never
     Rigorous.
2. **Defect with an unknown root cause** — observed behavior contradicts an existing requirement
   and investigation has not found the cause → `bug-fixing`, which reproduces it first.
3. **Standard** → `standard-change`: new or changed product behavior beyond the fast limits below —
   a new screen or route (`NAV`), a new navigation host or start-destination change, an API
   integration (`API`), an additive database change, a permission, platform service, any other new
   dependency or a major version bump, a new build setting, or new analytics event, a new reusable
   design-system component or token, a large feature (one or more user stories, delivered together through `tasks.md` or shipped as a
   chain of standard changes), a bug with a
   known cause whose reproduction needs a UI or device test, or a refactor of code no existing test
   exercises.
4. **Fast** → `quick-change` with exactly one kind from its
   [Kinds table](../../workflows/quick-change.md#kinds): `refactor`, `behavior`, `bug-fix` (a
   logic defect an off-device unit test reproduces), `test-only`, `appearance` (also a purely visual
   defect: spacing, alignment, size, color, with no state or logic cause), `screen`, or `config` (a
   patch or minor bump of an existing dependency, or a new value for an existing config key). A fast
   change may touch one app or both apps for the same bounded change, and is undone by reverting it.
   If it exceeds the kind's layer or scenario limits, it is Standard.

**Refactoring.** Apply the same risk tests to behavior-preserving changes. Fast logic
refactors use `quick-change`, broader refactors use `standard-change`, and refactors
with a Rigorous trigger use `harness-planning`. Follow rule `PRODUCT-DOCS` for deltas.

**Visual behavior on an existing screen.** Before choosing Fast `behavior`, identify the existing
approved design reference that covers each new or changed visible state, including a modal or sheet.
Check that the reference covers the agreed controls and their enabled or disabled states, and can
support the required conformance review. Record the reference per state in the intent. A generic
design-system citation does not establish coverage when it leaves the state unspecified. If a state
needs a new or revised design frame to cover the agreed behavior, route to Standard for design before
approval. Apply this rule to `behavior`; the other Fast kinds keep their own entry limits.

**Dependencies, one definition**: a new SDK of the kind named under Rigorous is Rigorous; any other
new library or a major version bump is Standard; a patch or minor bump of an existing dependency is
Fast `config`.

A **low-risk new screen** is reached by exactly one forward route from an existing screen, with
standard back; uses only registered design-system components and tokens; reads and writes only
through existing repositories (it may add a ViewModel and use-case logic); and has a registered
journey for its route. Anything from the Standard or Rigorous lists above makes it Standard or
Rigorous.

**Escalation.** When unsure between two modes, choose the higher one. Before approval the mode is
provisional and follows [Clarify](#clarify) in either direction; after approval it only rises. The mode is recorded as
`**Mode**: fast | standard | rigorous` in the change's `intent.md`. Any agent that finds a trigger of a
higher mode during the work records it, raises `**Mode**`, and continues in that mode's workflow,
reusing the artifacts it has; it never lowers the mode because verification is slow, inconvenient,
or failing. The user may override the recommended mode explicitly; the override is recorded as
`**Mode override**: <mode> — approved by <user, YYYY-MM-DD>`, mandatory rules and gates still apply,
and a `SEC`-triggered change run below Rigorous requires the evaluator's independent review
before it completes.

Do not classify by prompt length, requirement counts, an assumed one-session
duration, or the user's word "small" alone. A new screen or API is a signal to
investigate, not an automatic size decision. State the selected route, the concrete
scope evidence supporting it, and relevant exclusions. If all facts are already
established, proceed without a redundant clarification or route-confirmation pause.
Workflow-level specification still follows; this check only chooses its owner.

## Select the entry point

Use an explicitly requested workflow when it fits the task and its prerequisites.
For ongoing work, keep its owning workflow unless the scope or recorded lifecycle
requires a handoff. Apply the root `AGENTS.md` if this map becomes stale.

| Intent | Workflow or direct skill to read in full |
|---|---|
| App bug, crash, regression, or unexpected behavior with a Rigorous trigger or an unknown root cause ([Choose the mode](#choose-the-mode); other bugs go to Fast or Standard) | `.agents/skills/bug-fixing/SKILL.md` |
| [Choose the mode](#choose-the-mode) picks Fast | `.agents/workflows/quick-change.md` (one record, gates; single agent; every visible UI change ends with the `ui-verification` conformance review; `design-to-ui` handles a frame) |
| [Choose the mode](#choose-the-mode) picks Standard | `.agents/workflows/standard-change.md` (one approved `intent.md`, autonomous implementation, completion checklist) |
| [Choose the mode](#choose-the-mode) picks Rigorous | `.agents/workflows/harness-planning.md` (one slice per story) |
| Implement the next slice of an approved sliced-lane feature | `.agents/workflows/sliced-lane-generator.md` |
| Resolve sliced-lane evaluator findings; tracker status `To be fixed` | `.agents/workflows/harness-fix.md` |
| Independent review of a bug fix, a triggered Standard change, or an ad-hoc change | `.agents/agents/evaluator.md` (Independent review), run by a fresh `evaluator` |
| Independent review of an implemented sliced-lane slice | `.agents/workflows/harness-evaluation.md` |
| Plan and execute post-merge feature acceptance | `.agents/workflows/feature-acceptance.md` |
| Explore an installed mobile app or run temporary QA scenarios/captures | `.agents/skills/exploratory-qa/SKILL.md`; use `.agents/skills/dogfood/SKILL.md` for UI-only exploration |
| Harness instructions, gates, templates, fixtures, or evidence repair | `.agents/skills/harness-retrospective/SKILL.md` |
| Product documentation or requirements edits without implementation | `.agents/skills/documentation-and-adrs/SKILL.md` and rule `PRODUCT-DOCS`; return to the owning planning stage if an approved change contract is affected |
| Run existing checks without changing source | Use the named checks from `AGENTS.md` or the active contract; for static-analysis checks consult the app's `android-code-quality-checks` / `ios-code-quality-checks` skill |
| Explore a product idea, start a fresh app, define or reconsider the roadmap or overall scope, or explore a significant product or architecture decision before delivery | `.agents/skills/product-explore/SKILL.md` (pre-delivery) |
| Explore options for one feature before committing to delivery | Discuss the feature outcome and trade-offs; choose a mode when the user wants to proceed |

Treat "small" as a scope estimate, not permission to bypass an approval or gate.
Use [Clarify](#clarify) and [Choose the mode](#choose-the-mode) for the route. Fast mode is chosen
only there, never by the word "small", and still needs its record and its gates.

Distinguish app defects from desired behavior changes. A QA failure stays a finding
until fixing it is within the user's scope. Read-only checks and ephemeral QA do not
authorize source repairs or new maintained regression suites. Formal acceptance
retains its own test-plan approval; a generic request to test the app is not acceptance.

## Hand off and execute

Announce the outcome and selected entry point in one sentence, then continue without
an additional route-confirmation pause. Read the selected workflow or direct skill
in full before writing source. Invoke its current-stage skills through the exposed
skill mechanism; if unavailable, read their complete repository `SKILL.md` files
and record the unavailable interface in the stage evidence, as `AGENTS.md` permits.

Use the existing evidence locations rather than introducing a second status system:

| Evidence | Location |
|---|---|
| Living capability behavior | `docs/product/requirements/<capability>.md` |
| Lifecycle of every feature and bug fix, and workspace links | `docs/product/product.md` |
| Specification of a change | `intent.md` (`**Mode**`; in rigorous mode also the user stories) and `specs/<capability>.md`, in its `.scratch/` workspace |
| Plans, slices, reviews, summaries, and evidence | Tracker-linked `.scratch/<YYYY-MM-DD>-<feature-id>/` |
| Temporary QA captures, fixtures, reports, and cleanup | `.qa-artifacts/<run-id>/` |
| Delivered-change audit and reusable knowledge | `docs/changes/` and `docs/knowledge/` |

Resume only from valid evidence. Missing or stale prerequisites return to their
owning stage. Fast mode requires its `intent.md` (Approved for `behavior` and `screen`, otherwise
Approved or `Requested by user`) and `check-quick-change.sh`. Standard mode requires its Approved
`intent.md` and `check-quick-change.sh`. Rigorous mode requires the approved `implementation-plan.md`
(Status Approved, artifact SHA-256 values recorded) and its `tasks.md`, without a duplicate plan. Keep required stage gates,
runtime boundaries, and independent review non-passing when their prerequisites
are unavailable. The router does not create substitute approvals or evidence.

After rigorous-mode slice selection, generate the context index as required by `AGENTS.md`:
`bash harness/scripts/print-context-index.sh --platform <android|ios> --feature-dir "$FEATURE_DIR" --slice "$FEATURE_ID"`.
Load stage-specific rules progressively; reconcile all ten Rule Applicability rows
in requirements, planning, and review through their existing template and skills.

## Re-route when evidence changes

If investigation changes scope, explain the new entry point and carry forward valid
artifacts. Revalidate affected contracts and approvals through their owning stages.
Do not reset the workflow because a gate failed, or shrink the route to bypass it.
`To be fixed` goes to `harness-fix`, rather than starting another generator slice.
When checks reveal a defect, report it and enter bug fixing only within authorized scope.

For instruction-file changes, present the exact protected file list and proposed
changes before editing, and obtain the approval required by `AGENTS.md`. Report
instruction conflicts and repair their authoritative sources through the prescribed
PR process; routing is not permission to rewrite rules automatically.

At a stage handoff, approval stop, blocker, or completion, finish with a brief status
and one concrete next action. Name the responsible party and the artifact or command:

```text
Status: <workflow/direct skill> · <current stage and result>
Done: <completed work supported by evidence>
Next: <user or agent> — <one action, or none when complete>
```

When no user decision is needed and work remains, continue working. Do not end the
turn solely to announce a route or ask permission already recorded for that scope.
