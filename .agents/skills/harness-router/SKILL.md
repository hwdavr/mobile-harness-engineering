---
name: harness-router
description: Route work in this Android and iOS notes project (fixes, enhancements, UI changes, reviews, QA, harness upkeep, resuming, next step) to its harness workflow or direct skill. Skip general questions.
---

# Harness Router

Identify the user's outcome, select the existing project entry point, and continue at
the first incomplete stage supported by evidence. Keep routing thin: workflows own
stage order, role assignments, gates, approval stops, and completion criteria.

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
- For new features, enhancements, UI changes, bugs, or changed scope, clarify
  below, then choose the mode in [Choose the mode](#choose-the-mode). This router is the only place a
  mode is chosen; workflows assume it. A clearly worded outcome alone is insufficient. A routing
  decision does not grant implementation or acceptance approval.

## Check for a continuation

When the request resumes earlier work or asks what comes next, inspect the Harness Feature
Tracker in `docs/product/product.md`. Follow the workspace linked by the tracker, then inspect
its `intent.md` (`**Mode**` and Status) and, in rigorous mode, `summary.md`,
`implementation-plan.md`, `feature_list.json`, `tasks.md`, slice summaries, and review reports.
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
`standard-change` and `feature-specification` for their open questions. For unchanged approved
work, reuse the recorded scope instead of repeating discovery.

| Scope fact | Establish from the request, conversation, and focused repository inspection |
|---|---|
| Outcome and boundaries | What must the user be able to do end to end? What is excluded? |
| Journeys and states | Which existing or new flows and important states change? |
| Data and external dependencies | Does this affect persistence, migration, APIs, sync, permissions, or platform services? |
| Delivery dependencies | Is this one cohesive change, or does it need ordered, independently deliverable behaviors? |
| Verification | What observable result proves success, and which test/runtime boundaries are involved? |

1. **Facts first.** Mark each scope fact known (with its source) or open. Settle technical facts by
   inspecting the requirements and code (a read-only subagent for a broad search), never by asking the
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

Modes are chosen by risk and uncertainty, never by changed-file count or the number of apps.
For a UI request, inspect current-state evidence (the screen and its code) first:
an unexpected defect is a bug, not an `appearance` change. After [Clarify](#clarify), apply these in order and stop at
the first match:

1. **Defect needing a device to reproduce** — observed behavior contradicts an existing requirement
   and reproducing it needs a device, UI, navigation, IME, lifecycle, or Exploratory QA →
   `bug-fixing`.
2. **Rigorous** → `harness-planning` (planning, then the sliced lane; a defect → `bug-fixing`):
   - rule `SEC` would be `Required`: authentication or authorization, session or token handling,
     sensitive storage, exported components or IPC, network/TLS, WebView, AI/model, or an SDK;
   - a destructive or data-rewriting database migration, or a breaking API or public contract change;
   - root, auth-gating, or start-destination navigation, a new navigation host, or a deep link;
   - complex concurrency, or a major architecture change;
   - two or more independently deliverable user stories, or product behavior still too uncertain to
     write acceptance criteria for.
3. **Standard** → `standard-change`: new or changed product behavior beyond the fast limits below —
   a new screen or route (`NAV`), an API integration (`API`), an additive database change, a
   permission, platform service, dependency, build configuration, or new analytics event, a new
   reusable design-system component or token, or a medium bug fix.
4. **Fast** → `quick-change` with exactly one kind from its
   [Kinds table](../../workflows/quick-change.md#kinds): `refactor`, `behavior`, `bug-fix` (a
   logic defect an off-device unit test reproduces), `test-only`, `appearance`, or `screen`. A fast
   change may touch one app or both apps for the same bounded change (each app within the kind's
   limits). If it exceeds the kind's layer, scenario, or file limits, it is Standard.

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
| App bug, crash, regression, or unexpected behavior (unless [Choose the mode](#choose-the-mode) picks a fast `bug-fix` or Standard) | `.agents/skills/bug-fixing/SKILL.md` |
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
| Explore an idea or compare options before committing to delivery | Clarify the outcome and discuss options; start a mode only when the user wants to proceed |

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
| Specification of a change | `intent.md` (`**Mode**`), `specs/<capability>.md`, and in rigorous mode `design.md`, in its `.scratch/` workspace |
| Plans, slices, reviews, summaries, and evidence | Tracker-linked `.scratch/<YYYY-MM-DD>-<feature-id>/` |
| Temporary QA captures, fixtures, reports, and cleanup | `.qa-artifacts/<run-id>/` |
| Delivered-change audit and reusable knowledge | `docs/changes/` and `docs/knowledge/` |

Resume only from valid evidence. Missing or stale prerequisites return to their
owning stage. Fast mode requires its `intent.md` (Approved for `behavior` and `screen`, otherwise
Approved or `Requested by user`) and `check-quick-change.sh`. Standard mode requires its Approved
`intent.md` and `check-quick-change.sh`. Rigorous mode requires the approved `implementation-plan.md`
and `test-plan.md` (Status Approved, artifact SHA-256 values recorded) plus the approved `tasks.md`
and `feature_list.json`, without a duplicate plan. Keep required stage gates,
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
