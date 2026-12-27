# Review Template

One `review.md` per workspace holds every review of the change, in up to three parts. Write each
part's top-level heading exactly as shown; `check-evaluation-fix-contract.sh` splits the file on them.

| Part | Written by | Owning skill |
|---|---|---|
| `# Evaluation` | evaluator, rigorous mode | `harness-evaluation` workflow |
| `# Code Review` | independent reviewer or evaluator | `code-review-and-quality`, platform `*-code-review` |
| `# Test Review` | independent reviewer or evaluator | platform `*-test-review` |

The parts below are the canonical checklists; the skills supply routing, review order, and evidence
rules. Mark a row `N/A` with a reason rather than deleting it.

- **Standard**: an independent review writes Code Review and Test Review; `intent.md` `## Result`
  cites `Review: independent: review.md — …`. A self-review writes no file.
- **Rigorous**: each evaluation rewrites all three parts for the current commit; the verdict follows
  blocking findings and hard gates, never a score.
- **Fix pass**: adds fix statuses to the existing parts (`harness-fix`); never a second report.

---

````markdown
# Evaluation

There is no score. The verdict follows the findings:

- **Accept** (tracker: To be human reviewed) only when the Code Review has no numbered Required
  Findings, no row in either review reads `REVISION REQUIRED` or `FAIL`, neither review verdict is
  `REVISION REQUIRED`, and every hard-gate item below is `Yes` or `N/A`.
- **Revise** or **Block** (tracker: To be fixed) otherwise; it cites at least one of those.
- Non-blocking items (naming, optional refactors, accepted risks) go under each review's
  `## Optional Findings`. They never block; the user decides them at human review.

## Platform Hard Gate

- Platform Capability Matrix present in the plan's platform contract: Yes / No / N/A
- Minimum, target, and important API boundaries explicitly tested: Yes / No / N/A
- Unsupported environment policy is `fail_loudly`: Yes / No / N/A
- Real instrumented platform-boundary test passed: Yes / No / N/A
- Platform proof includes real-boundary evidence, not only fake or JVM tests: Yes / No / N/A

A feature that is not platform-bound answers `N/A` to every item. Any required `No` requires
`Revise` or `Block`. Missing devices, models, locales,
permissions, or services are failed or blocked evidence, never passing skips.

## Rule Applicability Hard Gate

- Complete approved matrix exists in the feature specification: Yes / No
- The Code Review part includes all ten reconciliation rows: Yes / No
- The Test Review part includes all ten reconciliation rows: Yes / No
- Every `Not applicable` / exception decision is supported by the diff and cited approval: Yes / No

If any required answer is `No`, the evaluator MUST use `Revise`.

## Visual Verification Hard Gate *(when the slice owns the conformance review: Visual verification Yes in the plan's `## Slices`)*

- Every `UI_contract.md` state has a review capture rendered at its Viewport (Pen frame size and density): Yes / No / N/A
- Every state's structural check (test identifiers present, ordered, bounds within tolerance) passes: Yes / No / N/A
- The user approved every state side by side with its approved design in `ui_verification.json`: Yes / No / N/A
- `ui_verification.json` passes `check-ui-verification-artifact.sh`; no screenshot golden was recorded or compared: Yes / No / N/A
- Reused registered components are called from the changed UI files, and the UI-framework "Registered design-system components" rule passes: Yes / No / N/A
- `check-visual-evidence-contract.sh "$FEATURE_DIR" --evaluate` exits 0: Yes / No / N/A
- Rich-text/inline-formatting appearance claims assert the rendered AnnotatedString span styles: Yes / No / N/A

If any required answer is `No`, the evaluator MUST use `Revise`.

## Evidence Contract

Static-quality evidence includes `bash harness/scripts/check-full-source-rules.sh` on the full tree.
Before changing the tracker status, run:

```bash
bash harness/scripts/check-evaluation-fix-contract.sh --platform <android|ios> "$FEATURE_DIR" --evaluation
```

## Verdict

**Accept** / **Revise** / **Block** — write exactly one, bold, on its own line.

## Required Follow-Up

- Missing evidence:
- Required fixes:
- Next review trigger:

# Code Review

## Review Scope and Evidence Provenance

| Item | Value |
|---|---|
| Change / slice | |
| Current commit; merge base or prior reviewed commit | |
| Baselines reviewed | `intent.md`, `specs/` deltas; rigorous adds `implementation-plan.md` and the slice's `summary.md` Tests; Test Review part |
| Changed production and test files reviewed | |
| Independently executed checks | |
| Recorded / up-to-date / skipped checks | |

## Rule Applicability Reconciliation

Read the approved decisions from the canonical contract (`intent.md`, or rigorous
`implementation-plan.md`) and its planned evidence, then reconcile all ten rules against the diff.
A triggered `Not applicable` rule or an unapproved exception is **REVISION REQUIRED**.

| Rule ID | Approved decision / rationale | Trigger observed | Evidence checked | Result |
|---|---|---|---|---|
| ARCH | | | | PASS / REVISION REQUIRED |
| IMPL | | | | PASS / REVISION REQUIRED |
| TEST | | | | PASS / REVISION REQUIRED |
| SUI | | | | PASS / REVISION REQUIRED / N/A |
| L10N | | | | PASS / REVISION REQUIRED / N/A |
| NAV | | | | PASS / REVISION REQUIRED / N/A |
| API | | | | PASS / REVISION REQUIRED / N/A |
| OBS | | | | PASS / REVISION REQUIRED / N/A |
| ANL | | | | PASS / REVISION REQUIRED / N/A |
| SEC | | | | PASS / REVISION REQUIRED / N/A |

## Requirement-to-Production Traceability

One row per FR, AC, and documented edge case in scope.

| Source ID | Required behavior | Production entry point | Completion / cleanup path | Test evidence | Result |
|---|---|---|---|---|---|
| FR-001 | | | | | PASS / REVISION REQUIRED / N/A |

## State Completion and Reachability Audit

| Changed state, callback, job, or listener | Set / entry point | Production completion or cleanup call site | Test-only substitute? | Result |
|---|---|---|---|---|
| | | | Yes / No | PASS / REVISION REQUIRED |

Flag completion paths called only from tests, stale transition flags, ignored callbacks,
placeholder or no-op branches, and final states with no real production trigger.

## Invariant Audit

Rigorous only: one row per `INV-#` in `intent.md`, over all slices together. Cells cite a test, code
path, or `N/A — <reason>`; missing evidence is **REVISION REQUIRED**.

| Invariant | Across slices | Restart | Offline | Retry | Result |
|---|---|---|---|---|---|
| INV-1 | | | | | PASS / REVISION REQUIRED |

## Runtime Hazard Audit

Rigorous: always. Other independent reviews: when async work, stored data, lifecycle, or build
settings change. Missing evidence is **REVISION REQUIRED**.

`Applies?` is `Yes` or `No — <reason>`; `No` makes the Result `N/A`. In both audits, a numbered Required
Finding names each failed row by its `INV-#` or hazard text; `check-review-audits.py` enforces this.

| Hazard | Applies? | Code path checked | Test or evidence | Result |
|---|---|---|---|---|
| Overlapping calls, late responses, token refresh | | | | PASS / REVISION REQUIRED / N/A |
| Retry after an unknown outcome | | | | PASS / REVISION REQUIRED / N/A |
| Process death, background, resume | | | | PASS / REVISION REQUIRED / N/A |
| Permission revoked during use | | | | PASS / REVISION REQUIRED / N/A |
| Cancellation, leaks, main-thread work | | | | PASS / REVISION REQUIRED / N/A |
| Upgrade with existing data | | | | PASS / REVISION REQUIRED / N/A |
| Build, dependency, or native library change | | | | PASS / REVISION REQUIRED / N/A |

## Build & Test Results

Provenance is `Independently executed`, `Recorded`, `Up-to-date`, or `Not run`. Any non-zero
required gate makes the verdict non-approved, even when its cause is pre-existing.

| Check | Exit code | Commit | Provenance | Result | Failure detail / scope |
|---|---:|---|---|---|---|
| Build (`assembleDebug` / `xcodebuild build`) | | | | PASS / FAIL | |
| Unit + integration tests (`testDebugUnitTest` / `xcodebuild test`) | | | | PASS / FAIL | |
| Coverage overall ≥ 80%, new classes ≥ 90% (`koverLog` / xcresult) | | | | PASS / FAIL | |
| On-device UI tests (`run-android-instrumented-tests.sh` / XCUITest) | | | | PASS / FAIL / Not run | |
| Formatting and static analysis (`ktlintCheck`, `detekt` / `swiftlint`) | | | | PASS / FAIL | |
| Platform lint (`lintDebug` / Xcode warnings-as-errors) | | | | PASS / FAIL | |
| `check-full-source-rules.sh` from each affected app root | | | | PASS / FAIL | Complete source tree |
| Suppression audit | | | | PASS / FAIL | No new suppressions, ignores, baselines, or rule exclusions |

## Rule Detail Findings

- [ ] ARCH (when triggered): business logic, layer boundaries, DTO containment, mappings, state
  and event ownership, and DI scope hold. Structural violations are proven by the checks above.
- [ ] IMPL: every changed function, branch, and callback performs its behavior; no placeholder
  return, `TODO()`, no-op handler, or dummy comment.
- [ ] TEST: the planned test layer proves the behavior, and every acceptance test has passing evidence.
- [ ] No unrelated changes: `<file — description, or None>`
- [ ] UI (when in scope): texts match the design in the runtime UI tree; the conformance review in
  `ui_verification.json` covers every state; remaining differences: `<list or None>`
- [ ] SEC: when a boundary changed, rule `SEC` was loaded and its evidence recorded; no hardcoded
  secrets; no user content or identifiers logged; no sensitive data stored unencrypted.

## Release Risk

**Level**: low / medium / high — `<reason>`. Backward compatible, feature flag, force update,
backend dependency: yes / no each.

## Required Findings

Number every finding that blocks approval; write `None` when there are none. A fix pass adds one
status line under each finding, indented three spaces:

1. `<file:line>` — `<finding, required change>`
   > **Fix Status:** Fixed ✅ — `<change>` (commit `<sha>`; verified: `<command>`, exit 0; YYYY-MM-DD)

Use `Won't fix — <approved reason>` or `Unresolved ⚠️ — <reason>` when not fixed.

## Optional Findings

Non-blocking suggestions, one line each with `<file:line>`; write `None` when there are none. They
never route the feature to a fix pass.

## Verdict

**APPROVED / APPROVED WITH RISKS / REVISION REQUIRED** — `<blocking finding numbers, remaining risks>`

> **Fix Pass:** `<n>/<n>` findings fixed; `<n>` unresolved (YYYY-MM-DD). *(fix pass only)*

# Test Review

## Review Scope and Evidence Provenance

| Item | Value |
|---|---|
| Change / slice; current commit | |
| Baselines reviewed | Approved `specs/` deltas and `intent.md`; rigorous adds the plan's Verification Strategy, `tasks.md`, and the slice's `summary.md` Tests |
| Changed production and test files reviewed | |

| Command | Exit code | Commit | Provenance | Result / failure detail |
|---|---:|---|---|---|
| Android: `./gradlew testDebugUnitTest` and `koverLog` | | | | |
| Android: `harness/scripts/run-android-instrumented-tests.sh --class <suite>#<method>` | | | | |
| iOS: `xcodebuild test … -enableCodeCoverage YES` + `check-coverage.sh <xcresult>` | | | | |
| iOS: `xcodebuild test … -only-testing:<UITarget>/<Class>/<method>` | | | | |

Never label recorded, up-to-date, skipped, or unexecuted evidence as a fresh pass.

## Rule Applicability Test Reconciliation

Reconcile all ten rules against the diff and the planned verification (rigorous: the plan's
`### Rule Verification`; bug fix: each row's "Planned work and evidence" cell). Confirm the planned test, static, or review
evidence exists, uses a real production trigger, and is still valid. A triggered `Not applicable`
rule or an unapproved exception is **REVISION REQUIRED**; do not invent logging or analytics tests
when the trigger is absent.

| Rule ID | Approved decision / rationale | Trigger or planned evidence checked | Test / static-check evidence | Result |
|---|---|---|---|---|
| ARCH | | | | PASS / REVISION REQUIRED |
| IMPL | | | | PASS / REVISION REQUIRED |
| TEST | | | | PASS / REVISION REQUIRED |
| SUI | | | | PASS / REVISION REQUIRED / N/A |
| L10N | | | | PASS / REVISION REQUIRED / N/A |
| NAV | | | | PASS / REVISION REQUIRED / N/A |
| API | | | | PASS / REVISION REQUIRED / N/A |
| OBS | | | | PASS / REVISION REQUIRED / N/A |
| ANL | | | | PASS / REVISION REQUIRED / N/A |
| SEC | | | | PASS / REVISION REQUIRED / N/A |

## Requirement-to-Test Traceability

One row per FR, AC, and documented edge case in scope, plus each outcome derived from FR/AC text
(Test ID `derived`).

| Source ID | Acceptance Test ID | Required behavior | Test file + method | Production trigger exercised | Observable assertion | Evidence status | Result |
|---|---|---|---|---|---|---|---|
| FR-001 | TC-US-1-01 | | | | | | PASS / REVISION REQUIRED / N/A |

## Test Quality Findings

- [ ] Names describe the real Given / When / Then behavior.
- [ ] Each mapped test drives a production trigger, not only a setter, reducer, helper, or preloaded final state.
- [ ] Each mapped test has a direct observable assertion; no unused captures, tautologies, empty verifies, or assertion-free interaction tests.
- [ ] Test isolation fits its layer; API tests use shared JSON scenarios where applicable.
- [ ] Loopback-boundary tests drive the shipped client and record redacted request receipts; direct fixture-helper calls are not the sole evidence.
- [ ] Import hygiene passes.

| Conditional category | In scope? | Coverage / N/A reason | Result |
|---|---|---|---|
| Runtime permissions | | | PASS / REVISION REQUIRED / N/A |
| Asynchronous callbacks and animation | | | PASS / REVISION REQUIRED / N/A |
| Lifecycle and navigation cleanup | | | PASS / REVISION REQUIRED / N/A |
| Error, retry, and API/data error matrix | | | PASS / REVISION REQUIRED / N/A |
| UI conformance review | | Every state: review capture at its Viewport, passing structural check, user approval in `ui_verification.json`; no screenshot golden | PASS / REVISION REQUIRED / N/A |

## Coverage and Regression

| Item | Evidence | Result |
|---|---|---|
| Overall project coverage | | PASS / REVISION REQUIRED |
| New ViewModel / use case coverage | | PASS / REVISION REQUIRED / N/A |
| Reproduction test red before the fix, green after (bug fixes) | | PASS / REVISION REQUIRED / N/A |
| No uncontrolled timing or threading | | PASS / REVISION REQUIRED / N/A |

## Optional Findings

Non-blocking test suggestions, one line each; write `None` when there are none.

## Fix Status Overlay *(fix pass only)*

| Source ID / finding | Fix Status | Re-verification |
|---|---|---|
| AC-001 | Fixed ✅ / PASS (unchanged) / Won't fix — `<approved reason>` | `<command, exit 0>` |

## Fix Pass Summary *(fix pass only)*

**Fixed:** `<n>/<n>`. **Unresolved:** `<n>`.

## Verdict

**APPROVED / REVISION REQUIRED** — List every unverified required traceability row and its next
owner and stage. Approval requires every in-scope row to pass.
````
