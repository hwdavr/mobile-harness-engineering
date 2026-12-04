# Harness Retrospective — Quick Change `screen` Kind (2026-12-04)

## Incident

- **Trigger:** the approved two-lane proposal
  (`docs/changes/harness-2026-12-04-two-lane-model/proposal.md`, approved by the user 2026-12-04,
  PR (a)). Lanes are chosen by risk, and a low-risk new screen moves from `harness-planning` to
  `quick-change`.
- **Gap:** `check-quick-change.sh` rejected every new UI view file and any file containing a
  navigation host (`NavHost(`, `NavigationStack`, `.navigationDestination(`), so a new screen could
  not use quick change at all, however small. The entry check named no risk conditions to admit one.
- **Affected stage:** quick-change Stage 1 (entry check) and Stage 3 (gates).

## Classification

`WORKFLOW_GAP`. The lane had no rule that separates a low-risk new screen from a risky one, so the
only safe answer was to send every new screen to the heavier lane.

## Invariant

Every visible UI change in a quick change (`appearance`, `screen`, and `behavior` that edits a screen) closes only after an approved conformance review. A quick change may add a new screen only when it is one forward route from an existing screen and
the diff adds no navigation host, start-destination change, or deep link, touches no root or auth
navigation file, adds no data-layer file, keeps `API` and `SEC` not applicable, and names a
production journey registered in `docs/product/journey-registry.yaml`; at close it needs an approved
`ui_verification.json`.

## Harness change

| Layer | Change |
|---|---|
| Gate | `check-quick-change.sh`: new `screen` kind (≤15 files, ≤5 new `AC-###`, `NAV` may be Required); forbidden navigation patterns are counted against the base, so rewriting an existing host line is not a new host; journey registration; `ui_verification.json` at `--complete`. |
| Adapters | `android/` and `ios/` `harness/platform_adapter.py` `QUICK_CHANGE.SCREEN_*`: allowed host code, forbidden additions, root navigation files, forbidden new-file locations. A platform without them fails loudly for `screen`. |
| Workflow | `quick-change.md`: `screen` kind, low-risk definition, loads, Stage 1–4 steps (journey run, conformance review, coverage, install). |
| Routing | `AGENTS.md` and `harness-router`: quick change covers a low-risk new screen. |
| Template | `quick-change-intent-template.md`: `screen` kind, `**Journey**:`, entry check wording. |
| Behavior UI review | A `behavior` change that edits a screen now names a `**Design source**:` and closes only with an approved `ui_verification.json`, so every visible UI change gets the conformance review (user-approved 2026-12-04). |
| Regression test | Case 11 (screen) and new case 8 checks (behavior design source, review at close) in both `platform/{android,ios}/quick-change-contract-test.sh`. |

## Verification

| Command | Result |
|---|---|
| `bash harness/scripts/tests/platform/android/quick-change-contract-test.sh` | PASS (case 11 added) |
| `bash harness/scripts/tests/platform/ios/quick-change-contract-test.sh` | PASS (case 11 added) |
| iOS test with the root-navigation check disabled | FAIL "expected FAIL (root or auth navigation)" — caught |
| Android test with the behavior UI-review rule disabled | FAIL "expected FAIL (a behavior change that edits a screen must name…)" — caught |
| description-routing, agent-routing, claude-hooks, session-report, gate-failure-stop, rule-applicability; journey registry --validate (both); lifecycle; `git diff --check` | all exit 0 |

No app source changed; app build, lint, and coverage gates were not relevant.

## Routed items

- PR (b) of the proposal: retire the single lane, sliced lane accepts one slice. Not started.
- The adapter changes live in the `android` and `ios` app repos and need commits there.

## Remaining risk

- "Registered design-system components only" and "existing repositories only" for edited files are
  judged in the self-check; the gate only rejects new data-layer files.
- Android navigation is state-driven from `MainActivity` today, so its first `screen` change may need
  a navigation host the gate rejects; that change belongs in `harness-planning`.
