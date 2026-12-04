# Proposal — Two Feature Lanes: Quick Change and Sliced (2026-12-04)

**Status**: Draft, awaiting approval. No instruction file has changed.
**Branch**: `harness/quick-change-risk-lane`

## Goal

Feature work gets two lanes, chosen by **risk, not size**:

| Lane | Takes | Controls |
|---|---|---|
| **Quick change** | Low-risk work, now including low-risk new screens | One go-ahead, mechanical gates, self-check, one agent |
| **Sliced lane** (one or more slices) | Anything with a risk trigger below | Planner, evaluator, real-device evidence, `check-slice-passing.py` |

`harness-planning` loses its single-lane path and always produces a sliced package.
`single-lane-generator` is retired.

## 1. Risk triggers: any one of these sends work to the sliced lane

- Local data model change: Room entity/DAO, database, migration, SwiftData schema
- API contract: DTO, Retrofit/OpenAPI, `sharedContracts/` change
- Permission, platform service, hardware, OS SDK boundary (`platform_validation.required`)
- Security surface: auth/session, WebView, AI/LLM input, secrets, IPC, manifest/Info.plist
- Navigation structure: start destination, auth gating, deep links, nested graphs, back-stack rewrites
- New dependency or build configuration change
- A new reusable design-system component, or a token/theme change (unless approved as an exception)
- More than one capability's requirements changed, or more than one user story

Everything else may use quick change, inside the kind's limits.

## 2. Quick change gains a `screen` kind

A **low-risk new screen** meets all of these:

- Reached by **one forward route** from one existing screen, with standard back; no deep link,
  no start-destination or auth-gating change, no back-stack rewrite.
- Built only from **registered design-system components and tokens**, from a design frame the user
  names (through the `design-to-ui` design-source steps) or from the design system alone.
- Reads and writes only through **existing** repositories and use cases (it may add a ViewModel and
  use-case logic; no new storage, DTO, or API).
- No permission, platform service, analytics event, or security surface.

| Kind | Scenario Affected | `specs/` | Prod source files |
|---|---|---|---|
| `screen` (new) | `<capability>.md#AC-###` | one delta: ≤1 ADDED requirement, MODIFIED allowed, ≤5 new `AC-###` | ≤15, new UI view files allowed |

Extra evidence a `screen` must produce (this is what keeps it low risk, not the agent's word):

1. `NAV` may be `Required` for this kind only; `API` and `SEC` stay `Not applicable`.
2. A **production journey test** reaching the screen from its entry point through real UI, registered
   in `docs/product/journey-registry.yaml` and passing `check-journey-registry.sh --run-one`.
3. The **`ui-verification` conformance review** with the user's approval per state (as `appearance` does).
4. The platform **coverage gate** (new ViewModel / use case).
5. Install on device at close.

`check-quick-change.sh` enforces mechanically: the kind's file limit; that new files are only UI views,
ViewModels, use cases, string resources, and tests; that no path matches a risk-trigger pattern
(entities/DAOs/migrations, DTOs/API, manifest/Info.plist, Gradle/SPM, nav-graph start or deep-link
declarations); the journey registry entry; and `ui_verification.json` at `--complete`.

## 3. Sliced lane accepts one slice

- `feature-specification` no longer chooses single vs sliced: a feature with one story is a sliced
  package with one `US-1`.
- A **one-slice feature gets one approval** after Stage 3 (spec + design + plans together), the way the
  single lane did. Two or more slices keep the three approval points.
- Execution is `sliced-lane-generator`; review is `harness-evaluation`.

## 4. What stays (bug-fixing depends on it)

- `implementation-plan`'s single-change plan format: `bug-fixing` Stage 3 uses it for the Fix Plan.
  It stays, renamed from "single lane" to "single-change plan" in that skill.
- `feature-review.md`: `bug-fixing` Stage 7 and the `evaluator` use it for ad-hoc changes.
  It stays, described as the review for bug fixes and ad-hoc changes.
- `check-single-lane-traceability.py` stays while bug-fix plans use the single-change format
  (renamed in the same change).

## 5. Files

Instruction files (need your approval; the `android/` and `ios/` ones go through each app repo):

| File | Change |
|---|---|
| `AGENTS.md` | Routing table: drop the single-lane generator row; quick change covers low-risk features and new screens; review row names `feature-review` for bug fixes |
| `.agents/workflows/quick-change.md` | Add the `screen` kind, risk triggers, its evidence, journey + conformance steps; allow `NAV` for `screen` |
| `.agents/workflows/harness-planning.md` | Remove the single-lane path and table; one-slice single approval |
| `.agents/workflows/single-lane-generator.md` | Delete |
| `.agents/workflows/feature-review.md` | Scope: bug fixes and ad-hoc changes |
| `.agents/skills/feature-specification/SKILL.md` | No lane choice; one story → one slice |
| `.agents/skills/implementation-plan/SKILL.md` | Single-lane wording → single-change plan (bug fixes); one-slice approval |
| `.agents/skills/harness-router/SKILL.md` | Route by risk triggers |
| `.agents/skills/bug-fixing/SKILL.md` | "(single lane)" → "(single-change plan)" |
| `.agents/skills/feature-orient/SKILL.md` | Drop the Single lane section |
| `.agents/agents/planner.md`, `.agents/agents/evaluator.md` | Hand-off and review wording |
| `.agents/rules/artifact-retention.md`, `.agents/rules/testing-runtime-evidence.md` | Drop single-lane-generator mentions |
| `android/.agents/skills/` (5) and `ios/.agents/skills/` + `ios/.agents/gates/ci-checks.md` (5) | Single-lane wording (app repo PRs) |

Harness files (no approval gate, changed with tests):

- `harness/scripts/check-quick-change.sh` (+ its contract test): `screen` kind and risk-trigger paths
- `harness/templates/quick-change-intent-template.md`: `screen` kind, entry check wording
- `harness/scripts/check-stage-artifacts.sh`, `check-spec-plan-consistency.py`, `check-feature-lifecycle.sh`,
  `harness-generator-common.sh`, `lib/stage_progress.py`, `lib/harness_platform.py`: drop the
  single-lane generator path, keep the bug-fix single-change path
- `harness/templates/summary-profiles/single-lane-generator.md`: delete;
  `implementation-plan-template.md`, `test-plan-template.md`, `summary-template.md`, fragments: wording
- Contract tests: delete `single-lane-generator-testing-stage`, `single-lane-cross-platform`;
  update `generator-lane-selection`, `stage-artifacts-lanes` (both apps), `agent-delegation`,
  `agent-routing`, `description-routing`, `gate-failure-stop`, `rule-applicability`,
  `spec-plan-consistency`, `stage-progress`, `plan-template-fragments`
- `docs/changes/harness-retro-2026-12-04-two-lane-model/retrospective.md`

No single-lane feature is in flight (`sample-tabs` is not an active tracker row).

## 6. Decisions needed

1. **Both apps in one quick change?** Proposed: yes — one record, `check-quick-change.sh` run per app,
   each app's limits counted separately. Without it, any change to both apps goes to the sliced lane.
2. **Order of work:** proposed in two PRs — (a) quick change gains `screen` + risk triggers;
   (b) remove the single lane. (a) is useful alone and lower risk; (b) depends on it.
