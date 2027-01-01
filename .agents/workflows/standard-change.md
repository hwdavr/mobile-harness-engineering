---
description: Standard mode for ordinary features, new screens, API integrations, and medium bug fixes on one or both apps; one approved intent.md, autonomous implementation, outcome checklist.
---

# Workflow: Standard Change

Standard mode, entered from [`harness-router`](../skills/harness-router/SKILL.md#choose-the-mode),
which chooses it. It defines **what** must be true before the change is complete, not the order in
which the agent gets there. One agent may plan, implement, test, and debug; it may use specialist
subagents or run independent work in parallel when that helps, and it is never blocked because a
subagent mechanism is unavailable.

```text
impact-analysis → intent.md (+ specs/) → [UI_contract.md → ⛔ screen list, if frames are drawn → frames] → ⛔ approval → [tasks.md] implement and verify in any order → completion checklist → close
```

**Workspace**: `CHANGE_DIR=.scratch/<YYYY-MM-DD>-<change-id>/` (its review record is committed). **Platforms**: one or
both apps; the record lists them and every platform item below applies to each.

Load once: root `AGENTS.md`, each affected platform `AGENTS.md`, rules `ARCH` and `TEST`, and the
affected capability files under `docs/product/requirements/`. Invoke
[product-docs-start](../skills/product-docs-start/SKILL.md) for requirements; `product-docs-close` reconciles them at the end.
Load any other rule when its Rule
Applicability row is `Required`, and the design system and `ui-verification` skill when `SUI` is
`Required`. Skills (`impact-analysis` before the contract; `*-testing`, `ux-design`,
`*-code-review`, `*-test-review`) are capabilities to use when they fit, not stages; when the runtime
has no skill tool, read the `SKILL.md` and apply it.

## Contract and approval ⛔

1. Run the [`impact-analysis`](../skills/impact-analysis/SKILL.md) skill first. Then write
   `$CHANGE_DIR/intent.md` from
   [`standard-change-intent-template.md`](../../harness/templates/standard-change-intent-template.md),
   with its findings as `## Impact` and every related `AC-###` it names covered under Verification
   (a regression test, or why the change cannot affect it).
   Behavior changes add `specs/<capability>.md` deltas
   ([`spec-delta-template.md`](../../harness/templates/spec-delta-template.md)); the living capability
   files stay the authoritative behavior. A new screen or new screen state gets its design through the
   `ux-design` skill before approval, once the questions in step 2 are resolved:
   - Write `UI_contract.md` with its Frame Plan and Data Needs, and check it with
     `python3 harness/scripts/check-ui-contract.py --platform <app> "$CHANGE_DIR/UI_contract.md" --inventory`.
     Record each data gap and its resolution under `## Impact` Contracts.
   - When the Frame Plan has a new or generated frame, ⛔ STOP for the user to confirm the screen list and
     its total before drawing. When every state reuses an approved design, skip this stop.
   - Then complete the design references.
2. Resolve every open question through the router's
   [Clarify](../skills/harness-router/SKILL.md#clarify) protocol: look up technical facts, ask product
   decisions in rounds with a recommended answer each, and re-check the mode after every round. Until
   approval the mode is provisional; if the answers make the change Fast or Rigorous, record why and
   continue in that mode's workflow, carrying `intent.md` forward (Fast moves it onto the quick-change
   template).
3. Show the user `intent.md` (including `## Impact`), the deltas, and any `UI_contract.md` together. ⛔ STOP for approval. Then
   set `**Status**: Approved — <user, YYYY-MM-DD>` and add a tracker row in `docs/product/product.md`
   at `In Progress` (run `check-feature-lifecycle.sh`).

Gate: `bash harness/scripts/check-quick-change.sh --platform <app> "$CHANGE_DIR"` exits 0 for each
affected app.

After approval, do not ask for approval of implementation order, task breakdown, ordinary tests,
debugging, refactoring within scope, or repairs of failing tests and gates. Ask again only for a
change of agreed behavior or scope, a breaking API or significant architecture change, a security
exception, or a destructive operation.

Before implementation, capture the common harness and each affected app's HEAD commit for journey
selection and the new-clone gate. Record these commits in `## Result` so work can resume in a new session.

## Large changes

Size alone never makes a change Rigorous. Pick the shape by how it ships:

- **Delivered together, too big for one pass** — after approval, write `$CHANGE_DIR/tasks.md` from
  [`tasks-template.md`](../../harness/templates/tasks-template.md) (standard format; no approval
  needed) and work one task at a time. A task is checked only with its tests and the build, unit-test,
  and lint gates green on each affected app and its work committed, with the commit hash recorded. A
  new session resumes at the first unchecked task. The completion checklist below runs once, after the
  last task.
- **Shipped separately** (each part merges or releases on its own) — one standard change per part. The
  first part's `intent.md` lists the whole chain under Scope, so one approval covers the overall scope;
  each later part records `**Depends on**: <change-id>` and its tracker row stays `Blocked` until that
  change is `Complete`.

## Completion checklist

The change is complete only when every item holds on every affected platform. Each item is met by
executed evidence recorded under `## Result`; a confidence statement, an unexecuted plan, or a
screenshot without assertions meets nothing.

1. **Tests**: every `AC-###` under Acceptance Criteria has an executed test on each affected
   platform, tagged with it (`harness/scripts/lib/test_tags.py`); `## Verification` says what each
   checks and names no test; new behavior tests fail first, then pass. A bug fix records
   its root cause under Intent and a reproduction test at the lowest layer that shows the defect (UI or
   device when needed), run as `RED:` before the fix and `GREEN:` after it. Rule `IMPL`:
   verify semantic behavior; lint owns mechanical stub checks.
2. **Gates**: from each app root, `bash harness/scripts/check-full-source-rules.sh` and the platform
   build, unit-test (non-zero executed count), and lint commands in its `AGENTS.md`. Add
   `-only-testing:<unit-test-target>` to the iOS unit-test command using `UNIT_TEST_TARGET` from
   the iOS platform adapter. Run the coverage gate
   when a ViewModel or use case is added, passing `--min-file <path>=90` for each new ViewModel/use-case
   file per rule `TEST` and recording each threshold in Result; every gate a `Required` row triggers (L10N checker, API
   contract checks, analytics validator, `check-journey-registry.sh` for a new route); the jscpd
   new-clone gate when jscpd is installed
   (`python3 harness/scripts/lib/duplication.py --platform <app> --new-since <app commit before the change>`).
3. **Runtime evidence**: when `SUI` is `Required`, the `ui-verification` conformance review for each
   new or changed state with the user's approval per state; a platform-bound behavior gets its real
   on-device boundary test (rule `RUNTIME-EVIDENCE`). A missing build, device, or capture is Blocked,
   never passed.
   If Impact identifies a registered journey or a shared dependency used by a journey, run
   `bash harness/scripts/check-journey-registry.sh --platform <app> --run-affected --app-base <app commit> --common-base <common commit>`.
   Record the selected journey IDs or the full-suite fallback reason and the result in `## Result`.
   Run new journeys and every required acceptance or runtime test from the change contract, including
   tests that the registry did not select.
4. **Parity**: both apps meet the same `AC-###`, or the difference is a recorded decision.
5. **Review**: one review pass over the final diff and tests with the platform `*-code-review` and
   `*-test-review` skills, recorded as `Review: self-review — …`. It has no score: it passes when no
   blocking finding is open and the non-blocking ones are listed. An **independent review**
   ([evaluator: Independent review](../agents/evaluator.md#independent-review), a separate agent with
   fresh context) is required when a `**Mode override**`
   covers a `SEC` trigger, or when the change adds a database migration or changes a public API;
   record its report path as `Review: independent: <path> — …`. If no separate agent is available,
   the change is Blocked; self-review never substitutes for it.
6. **Product docs**: `python3 harness/scripts/archive-change.py "$CHANGE_DIR"` merges the deltas into
   the living requirements and archives `intent.md`. With no `specs/` delta, the same command only
   archives `intent.md`. Apply the `product-docs-close` skill to keep the capability index current
   and run `python3 harness/scripts/check-product-docs.py`.

Close: every `tasks.md` task is checked with its commit (when the file exists); record `Self-check: pass`
after re-reading the final diff against the Rule Applicability rows,
run `bash harness/scripts/check-quick-change.sh --platform <app> "$CHANGE_DIR" --complete` for each
affected app, move the tracker row to `Complete`, and run `check-feature-lifecycle.sh`. `Complete`
means development is verified and ready for code review; post-merge acceptance is
[`feature-acceptance`](feature-acceptance.md).

## Failures and escalation

- A failing gate or test: find the root cause, repair it within scope, re-run that check and every
  check the repair affects. Nothing restarts.
- Escalate to the user when the same check still fails after three repair attempts, the specification
  turns out wrong, the repair needs a scope expansion, or a required device, service, or tool is
  unavailable. Classify the failure as application defect, harness defect, environment, or
  specification gap; a harness defect goes to `harness-retrospective`.
- Something the impact analysis missed: rerun `impact-analysis` for that area and record it under
  `## Result` as `Found during implementation: …`. Within the approved scope, update `## Impact` (and
  `tasks.md`) and continue; if it changes agreed behavior or scope, stop and ask the user.
- A trigger of Rigorous mode found during the work: set `**Mode**: rigorous`, record why, and continue
  in `harness-planning` reusing `intent.md` and the deltas. After approval, never lower the mode.

```text
Status: standard-change · <item and result>
Done: <evidence>
Next: <user or agent> — <one action, or none>
```
