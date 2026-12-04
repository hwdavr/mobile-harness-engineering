# Harness retrospective: UX Design runs as a `designer` on Sonnet at medium effort

Date: 2026-12-04

## Incident

- **Trigger:** the user noted that UI design costs many tokens and asked whether it could run as its own role on a smaller model.
- **Evidence:** `harness-planning` ran UX Design as a `planner` (`.claude/agents/planner.md`: `model: sonnet`, `effort: high`), the same role and effort as specification and plan writing. The home-content design session used 26.3M tokens. No workspace records which model ran its UX Design.
- **Affected stage:** `harness-planning` Stage 2 — UX Design.

## Classification and root cause

`WORKFLOW_GAP`. Design shared the planner's role, so its model, effort, and write scope could not be set apart from planning, and the session report could not show design cost on its own.

## Invariant

UX Design is run by a fresh `designer` subagent that can write only under `.scratch/` and `UX/`. A UX Design stage recorded by any other role is flagged by `session-report.py`.

## Harness change

| File | Change |
|---|---|
| `.agents/agents/designer.md` (new) | Role: Stage 2 only, invoke `ux-design`, variants first, write only `.scratch/` and `UX/`, route spec changes to the planner. |
| `.claude/agents/designer.md` (new) | `model: sonnet`, `effort: medium`. |
| `.codex/agents/designer.toml` (new) | `gpt-6.1-terra`, the planner's Codex model; no reasoning-effort key, since no other Codex role sets one. |
| `.agents/workflows/harness-planning.md` | "Use a fresh `planner` for each of Specify and Implementation Plan, and a fresh `designer` for UX Design." |
| `harness/templates/summary-profiles/harness-planning.md` | The UX Design row's role is `designer`. |
| `harness/scripts/claude_hooks.py` | `role_decision`: a `designer` edit outside `.scratch/` and `UX/` is denied. |
| `harness/scripts/lib/session_log.py` | `designer` is a harness role, matched by "design" in a subagent's name. |

**Instruction files** approved by the user on 2026-12-04 ("Approve", replying to the proposal that listed every file above and the tests).

**Model choice:** Haiku was not chosen. Creating a frame means writing multi-step OpenPencil scripts and judging rendered images, where retries re-send the whole context. The mechanical steps are already scripts (`make_variants.py`, `design_check.py`).

## Regression fixture

- `agent-delegation-contract-test.sh`:
  - the workflow sentence;
  - the profile row `| UX Design | … | designer |`;
  - `model: sonnet` and `effort: medium`;
  - `designer.md` links the delegation report.
  - Its session-report fixture, a planner that records UX Design, now gets the flag "UX Design run by planner; profile assigns designer".
- `claude-hooks-contract-test.sh`:
  - the designer is denied `android/…`, `harness/…` and `docs/product/requirements/…`;
  - it is allowed `.scratch/…/UI_contract.md` and `UX/NotesApp.candidate.fig`.
- `role-profile-contract-test.sh`: `designer.md` links `harness-planning.md` and `ux-design`.
- `agent-routing-contract-test.sh`: harness-planning names both `planner` and `designer`.

## Verification

- PASS: `role-profile`, `agent-routing`, `agent-delegation`, `claude-hooks`, `codex-hooks`, `stage-gate-hook`, `stage-progress`, `session-report`, `instruction-budget`, `instruction-change-approval`, `description-routing`, `context-index`.
- `check-feature-lifecycle.sh`: valid. `.scratch/2026-12-04-home-recent-previews` was re-rendered; its summary shows no role column, so its content did not change.
- No app source changed, so the app build, unit, coverage and lint gates were not run.

## Routed items

- **Measure the saving.** Compare the next UX Design run's `session-report.py` line for `designer` with home-content's 26.3M tokens.

## Remaining risk

- Medium effort may lower first-pass design quality. The user's design approval still gates it, and raising `effort` is a one-line change.
- If `ux-design` ever needs to edit a file outside `.scratch/` and `UX/` (for example registering a component in `docs/product/design_system.md`), the hook denies it and the designer must report it instead.
- Codex's designer runs at the model's default reasoning effort, so the saving there comes from a fresh, narrower context only.
