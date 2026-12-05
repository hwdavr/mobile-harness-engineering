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
intent.md (+ specs/, + UI_contract.md) ⛔ one approval → implement and verify in any order → completion checklist → close
```

**Workspace**: `CHANGE_DIR=.scratch/<YYYY-MM-DD>-<change-id>/` (not versioned). **Platforms**: one or
both apps; the record lists them and every platform item below applies to each.

Load once: root `AGENTS.md`, each affected platform `AGENTS.md`, rules `ARCH` and `TEST`, and the
affected capability files under `docs/product/requirements/`. Load any other rule when its Rule
Applicability row is `Required`, and the design system and `ui-verification` skill when `SUI` is
`Required`. Skills (`*-implementation`, `*-ui-layer`, `*-testing`, `ux-design`, `api-contract-update`,
`*-code-review`, `*-test-review`) are capabilities to use when they fit, not stages; when the runtime
has no skill tool, read the `SKILL.md` and apply it.

## Contract and approval ⛔

1. Write `$CHANGE_DIR/intent.md` from
   [`standard-change-intent-template.md`](../../harness/templates/standard-change-intent-template.md).
   Behavior changes add `specs/<capability>.md` deltas
   ([`spec-delta-template.md`](../../harness/templates/spec-delta-template.md)); the living capability
   files stay the authoritative behavior. A new screen or new screen state gets its design through the
   `ux-design` skill (`UI_contract.md`, frame) before approval.
2. Resolve every open question through the router's
   [Clarify](../skills/harness-router/SKILL.md#clarify) protocol: look up technical facts, ask product
   decisions in rounds with a recommended answer each, and re-check the mode after every round. Until
   approval the mode is provisional; if the answers make the change Fast or Rigorous, record why and
   continue in that mode's workflow, carrying `intent.md` forward (Fast moves it onto the quick-change
   template).
3. Show the user `intent.md`, the deltas, and any `UI_contract.md` together. ⛔ STOP for approval. Then
   set `**Status**: Approved — <user, YYYY-MM-DD>` and add a tracker row in `docs/product/product.md`
   at `In Progress` (run `check-feature-lifecycle.sh`).

Gate: `bash harness/scripts/check-quick-change.sh --platform <app> "$CHANGE_DIR"` exits 0 for each
affected app.

After approval, do not ask for approval of implementation order, task breakdown, ordinary tests,
debugging, refactoring within scope, or repairs of failing tests and gates. Ask again only for a
change of agreed behavior or scope, a breaking API or significant architecture change, a security
exception, or a destructive operation.

## Completion checklist

The change is complete only when every item holds on every affected platform. Each item is met by
executed evidence recorded under `## Result`; a confidence statement, an unexecuted plan, or a
screenshot without assertions meets nothing.

1. **Tests**: every `AC-###` under Acceptance Criteria has an executed test on each affected
   platform, mapped in `## Verification`; new behavior tests fail first, then pass. Rule `IMPL`: no
   stubs, TODOs, or no-op branches.
2. **Gates**: from each app root, `bash harness/scripts/check-full-source-rules.sh` and the platform
   build, unit-test (non-zero executed count), and lint commands in its `AGENTS.md`; the coverage gate
   when a ViewModel or use case is added; every gate a `Required` row triggers (L10N checker, API
   contract checks, analytics validator, `check-journey-registry.sh` for a new route).
3. **Runtime evidence**: when `SUI` is `Required`, the `ui-verification` conformance review for each
   new or changed state with the user's approval per state; a platform-bound behavior gets its real
   on-device boundary test (rule `RUNTIME-EVIDENCE`). A missing build, device, or capture is Blocked,
   never passed.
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
   the living requirements and archives `intent.md`.
7. **Install**: a change to a screen is installed on each affected platform (Android
   `./gradlew installDebug`; iOS `xcrun simctl install booted <App.app>`), device IDs recorded; no
   device → Blocked.

Close: record `Self-check: pass` after re-reading the final diff against the Rule Applicability rows,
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
- A trigger of Rigorous mode found during the work: set `**Mode**: rigorous`, record why, and continue
  in `harness-planning` reusing `intent.md` and the deltas. After approval, never lower the mode.

```text
Status: standard-change · <item and result>
Done: <evidence>
Next: <user or agent> — <one action, or none>
```
