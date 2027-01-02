---
description: Implement an approved complex Android and/or iOS feature slice through sliced-lane-generator stages.
---

# Workflow: Sliced-Lane Generator

The orchestrator (the main session) runs each slice; the Role column of the
[stage profile](../../harness/templates/summary-profiles/sliced-lane-generator.md) names it for every
stage. Orient and Verify Baseline fix the starting point, the slice is then built in any order, and
the exit gates prove the finished source. The orchestrator may hand self-contained parts of the build to
`implementer` or `tester` subagents and follows [delegation](../agents/delegation.md) when it does. An
`evaluator` reviews completed evidence through [harness-evaluation](harness-evaluation.md); the build
never replaces that independent review.

**One slice per session.** Run each slice in a session that has not already run planning or another
slice. If this one has, stop before Orient and ask the user to open a new session with
`Continue <feature-id> with sliced-lane-generator`. Continue here only if the user says so. The
receipts, `tasks.md`, and `summary.md` carry all the state.

Invoke [product-docs-start](../skills/product-docs-start/SKILL.md). Load affected living capability
requirements before scoping or reviewing this change. Dated complex-change contracts and evidence
belong under `.scratch/`.

## When to use

The next slice of a sliced-lane feature whose package the user approved at `harness-planning`
Stage 3, in one dated `.scratch/<YYYY-MM-DD>-<feature-id>/` workspace: `intent.md`,
`specs/` deltas for behavior changes, `implementation-plan.md`, and `tasks.md`. That approval authorizes the slice; never
generate or request approval for a duplicate plan. The slice's row in the plan's `## Slices` table,
the plan's Verification Strategy (its Acceptance Coverage rows), its `## US-n` section in `tasks.md`,
and the design are the plan of record. The Test stage writes the slice's test rows in its
`summary.md` section; they need no re-approval. Slice status is derived from
stage receipts (`python3 harness/scripts/lib/slice_plan.py status "$FEATURE_DIR"`); never edit it.
A legacy workspace that has `feature_list.json` keeps its `test-plan.md` and `feature_list.json`.
Carry the approved Rule Applicability decisions
into the slice evidence, and each Required row into its implementation and verification records.

If the tracker status is `To be fixed`, stop: follow [harness-fix](harness-fix.md) instead.

## Stage recording and gates

`summary.md`'s Stage Progress table is generated from receipts with the
[stage profile](../../harness/templates/summary-profiles/sliced-lane-generator.md); never edit it.
A stage gate records its stage when it passes; record every other stage with
`python3 harness/scripts/record-stage.py "$FEATURE_DIR" --slice "$FEATURE_ID" --stage "<Stage>"
--platform <android|ios> -- <verifying command>` (recorded only on exit 0), or `--evidence <path>`,
`--na "<reason>"`, `--blocked "<reason>"`. Write each stage's evidence lines under
`## Slice $FEATURE_ID` in `summary.md`.

Every required stage gate is a hard stop. A gate advances only after its command exits `0` and its
evidence is recorded. Any failure or unavailable prerequisite is recorded `⚠️ Blocked` or
non-passing, and the workflow must stop before the next stage.

```text
Orient → Setup → Verify Baseline ⛔ → Build the slice (any order) → Exit gates ⛔ (Implement → Test → Code Quality Fix) → Update State → Clean Exit
```

---

### Stage 1 — Orient

**INVOKE** `feature-orient`. Run `bash harness/scripts/check-feature-lifecycle.sh`, select the
approved workspace from the Harness Feature Tracker by status, and run
`bash harness/scripts/print-context-index.sh --platform <android|ios> --feature-dir "$FEATURE_DIR" --slice "$FEATURE_ID"`.
It prints the slice's Required and excepted rules in full, then the index: read all of it.
`implementation-plan.md` and the slice's `tasks.md` section are the change-scope and execution
authorities; linked capability requirements give product intent. Load only the slice's
`## Slice $FEATURE_ID` section of `summary.md`; it records their paths and hashes as Context
Provenance and does not duplicate scope, acceptance criteria, or the Rule Applicability matrix.
Platform-bound features (`platform_validation.required: true`) read the plan's Platform Capability
Matrix. When the index reports `affects_ui: true`, read `UX/design-system/README.md`, `UI_contract.md`, and each
state's `design/*.layout.json` (`check-ui-contract.py` rejects a stale one); PNG exports are a
review aid only.
Answer the four `### Slice Check` lines (`feature-orient`) before anything is built. With no problem
found, continue without asking.
Gate: `bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> sliced-lane-generator orient "$FEATURE_DIR" "$FEATURE_ID"`
(records Orient; it requires the `## Slice $FEATURE_ID` section and its Slice Check). On failure record
`--stage Orient --blocked "<reason>"`.

**Stop and amend.** From Orient to the exit gates, a slice that cannot keep an `INV-#` of `intent.md`,
or no longer fits the approved plan, stops: record the current stage (`Implement` during the build)
`--blocked "<INV-# or plan row>: <conflict>"` and tell the user. The approved artifact is amended and
re-approved through `feature-specification` (intent, specs) or `implementation-plan` (plan) before the
slice continues. Never weaken, reword, or work around an invariant in code or tests.

### Stage 2 — Setup

Record `--stage Setup` per platform with the runtime check as its command (`-- adb devices`,
`-- xcrun simctl list devices booted`), or `--na "<reason>"` when no runtime is required.

### Stage 3 — Verify Baseline

Recording Setup triggers this gate per platform (agent hook; see `harness/scripts/lib/stage_gates.py`):
source rules, build, and unit tests, or reuse of the last green run on unchanged source. If Setup is
recorded but this stage is not, run
`python3 harness/scripts/run-stage-gate.py "$FEATURE_DIR" --stage "Verify Baseline" --platform <android|ios> --slice "$FEATURE_ID"`.
A broken baseline is `Blocked`: fix the existing regressions before the slice starts.

### Stage 4 — Build the slice

Implement and test the slice in whatever order suits it: test-first, implementation-first, or
interleaved, following the rules printed in Orient. A subagent does not inherit
them: its brief names `FEATURE_DIR` so the hook can add them ([delegation](../agents/delegation.md)). Before writing tests, **INVOKE**
`android-testing` / `ios-testing`. Nothing is recorded
during the build. The build is done when every item below holds:

- **Scope**: only the layers and conditional rules the slice selects, including test-target
  infrastructure when the slice owns a deterministic loopback boundary. UI follows
  `UX/design-system/README.md` plus approved exceptions; production ViewModels/repositories stay
  unaware of fixture selection. Rule `IMPL` holds: no stubs, TODOs, or no-op branches.
- **Tests table**: the slice's `### Tests` table in `summary.md`
  ([summary template](../../harness/templates/summary-template.md)) has one primary test per In scope
  `AC-###` that the plan's Acceptance Coverage gives this slice, at the layer it names, plus
  `### Production Journey` when the slice's Journey required is Yes, every row implemented. Rows name
  no test file, method, or command: tag each test with what it covers (`harness/scripts/lib/test_tags.py`).
- **Production entry point**: the primary acceptance test exercises it; an isolated helper or use-case
  test cannot substitute for user-visible or cross-layer behavior. A slice that owns a loopback HTTP
  server drives the shipped app HTTP client path, asserts redacted server receipts, and fails on
  listener/setup failure.
- **Real boundary**: each real boundary test the plan's platform contract lists that is in the slice's
  Tests runs on the required runtime against the real shipped OS boundary — never a fake recognizer,
  off-device intent assertion, or manually emitted callback. An unavailable emulator, device, model,
  locale, permission, or service fails the command and records `Blocked`/`Revise`, never skipped or
  passing. A slice that does not own a real-boundary test is not blocked on a later slice's boundary.
- **Visual**: the slice whose Visual verification is Yes tags each state's tests `state:<State ID>` and
  **INVOKE**s `ui-verification` for every `UI_contract.md` state: capture at the state's Viewport,
  structural check, side-by-side review, and the user's decision in `$FEATURE_DIR/ui_verification.json`.
  No screenshot golden is recorded or compared. Then run
  `bash harness/scripts/check-visual-evidence-contract.sh --platform <android|ios> "$FEATURE_DIR" --evaluate`.
  The implementer builds what a capture needs: the state tags, the review previews or capture fixtures in
  app source, and the capture tests. The tester renders, compares and reports; it cannot edit app source.
- **Rendered output**: an acceptance claim that rich text or an inline mark is visibly rendered needs a
  test that asserts style runs through the semantics/accessibility tree and passes
  `bash harness/scripts/check-rendered-output-contract.sh --platform <android|ios>`; a model assertion
  or screenshot alone is not rendered-output evidence.
- **Device runs on clean code**: before the first device or simulator run, and again after editing
  production or test code, run the Implement gate with `--no-record`
  (`python3 harness/scripts/run-stage-gate.py "$FEATURE_DIR" --stage Implement --platform <android|ios> --slice "$FEATURE_ID" --no-record`)
  and fix its findings. A lint fix after a device run invalidates that run.

A test that fails because of production code is fixed in the build, then retested. When the build is
delegated, a production-code failure found by a `tester` goes through the
[Test-fix loop](../agents/delegation.md#test-fix-loop). The Strict Verification Gate's 3-retry limit
applies to the same failing acceptance test.

### Stage 5 — Exit gates

Run the gates in this order on the finished source, per platform. Each gate records its stage only when
it passes. A code change after any gate makes it and every later gate stale, and
`check-slice-passing.py` rejects a stale one: rerun from the first stale gate.

1. **Implement** — build, lint, source rules, and the jscpd new-clone check:
   `python3 harness/scripts/run-stage-gate.py "$FEATURE_DIR" --stage Implement --platform <android|ios> --slice "$FEATURE_ID"`.
   Approved clones need `--jscpd-exceptions <manifest>` ([jscpd guide](../../harness/tools/harness-tools.md#jscpd)).
   Without jscpd the receipt records the check as missing, never passed.
2. **Test** — the registered journey gate passes:
   `bash harness/scripts/check-journey-registry.sh --platform <android|ios> --run-affected --feature-dir "$FEATURE_DIR" --slice "$FEATURE_ID"`.
   The gate compares the working tree to the Verify Baseline receipt, selects journeys for mapped
   feature files, and runs all registered journeys when shared or unmapped inputs changed or the
   baseline cannot establish scope. Execute all required acceptance and platform-boundary tests,
   including tests outside the selected registry entries.
   Then `bash harness/scripts/check-acceptance-test-traceability.sh --platform <android|ios> "$FEATURE_DIR" --test "$FEATURE_ID"`
   resolves every selected acceptance row to its source method. Record `--stage Test` per platform with
   the traceability check as its command (or `--blocked "<runtime>"`), and write each executed command
   and exit status in the slice's `### Test Evidence` table, plus the selected journey IDs or
   full-suite fallback reason, platform matrix results, and any blocked runtime.
3. **Code Quality Fix** — recording Test triggers this gate per platform (agent hook; see
   `harness/scripts/lib/stage_gates.py`): lint, the full source-rule bundle
   (`check-full-source-rules.sh`, never a changed-file invocation), and `check-coverage.sh` (80%
   overall). For each new ViewModel or use-case file also run it with `--min-file <path>=90` (rule `TEST`) and record
   the result in the slice's `summary.md` section; the hook does not. When it records `Code Quality Fix` for every affected platform, the gates are done.
   Otherwise **INVOKE** `code-quality-fix`, fix root causes, and rerun from the Implement gate (a fix
   is a code change).

### Stage 6 — Update State

> [!IMPORTANT]
> **Strict Verification Gate**: the slice passes only when `python3 harness/scripts/check-slice-passing.py --platform <android|ios> "$FEATURE_DIR" "$FEATURE_ID"` exits `0` on every affected platform. It also rechecks every slice that already passed: when this slice adds or moves a test for an earlier slice, run it and record it in that slice's `### Test Evidence`. A failing acceptance test gets up to 3 fix retries; unresolved after 3 → record `--stage "Update State" --blocked "<reason>"`.

1. Commit each affected app repository with `python3 harness/scripts/commit-slice.py "$FEATURE_DIR"
   --slice "$FEATURE_ID" --repository <android|ios> --message "feat(<area>): <description>" --path <file>...`
   (the slice's reviewed files, listed individually; the Update State receipt needs its commit record).
2. Run `python3 harness/scripts/update-slice-state.py "$FEATURE_DIR" --slice "$FEATURE_ID"`: it checks off the
   slice's tasks in `tasks.md` with those commit hashes and sets the tracker row (`To be reviewed` once
   every other slice is `passing`, else `In Progress`). **Never** set `To be human reviewed`: only the
   evaluator does, through `harness-evaluation`. Update the slice's `summary.md` section; the Update State
   receipt marks the slice passing, so there is no status to edit.
3. Record the slice's requirement evidence in `summary.md`. Do not edit capability requirements per
   slice. When every slice is `passing`, apply [product-docs-close](../skills/product-docs-close/SKILL.md):
   run `python3 harness/scripts/archive-change.py "$FEATURE_DIR"` once to merge the `specs/` deltas,
   update the capability index and document date, and record the
   `## Product Requirement Reconciliation` table in `summary.md` for affected prior claims.
   Run `python3 harness/scripts/check-product-docs.py --change-dir "$FEATURE_DIR"` after each slice;
   add `--summary "$FEATURE_DIR/summary.md"` at final reconciliation when the table is required.
4. When the slice's Journey required is Yes, register the journey in
   `docs/product/journey-registry.yaml` from the slice's `### Production Journey` table and
   run `bash harness/scripts/check-journey-registry.sh --platform <android|ios> --validate`.
5. Commit the common repo's slice files (`tasks.md`, journey registry, product docs) with
   `commit-slice.py --repository common`, then run `bash harness/scripts/check-feature-lifecycle.sh`;
   do not claim completion if it fails.

Record `--stage "Update State" -- bash harness/scripts/check-feature-lifecycle.sh` (the receipt
stores the commit).

### Stage 7 — Clean Exit

Write `### Completion Checks` in the slice's `summary.md` section from the
[summary template](../../harness/templates/summary-template.md): each check cites fresh exit-gate
evidence, and each conditional check that does not apply gives `N/A — <reason>`. Re-run only
a command invalidated by a later relevant change. The next session resumes from the receipts, the
first unchecked task in `tasks.md`, and this section; there is no handoff file. Record
`--stage "Clean Exit" --evidence "$FEATURE_DIR/summary.md"`. Record evidence paths per rule `TEST`, then run
`python3 harness/scripts/prune-harness-artifacts.py --apply`. A prune failure is reported in the
slice section, not blocking.

Then stop. Tell the user what is next, and that it needs a new session: the next slice, or
[harness-evaluation](harness-evaluation.md) when every slice passes.

