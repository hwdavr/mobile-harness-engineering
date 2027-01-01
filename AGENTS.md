# AGENTS.md
Read this index, then the platform index of each app you change, then the workflow. Keep it under 120 lines.
## Project
Production notes app for Android and iOS. This repo holds the project's docs, designs, and workspaces.
`harness/`, `.agents/`, and the apps' harness scripts are links into the shared `harness-core/` submodule: change them there, in a branch and PR of that repo. In a new worktree, run `git submodule update --init harness-core` first.
Apps live in `android/` and `ios/`, each with its own platform index, rules, skills, and gates. A change to both apps loads both indexes and keeps one `.scratch/` workspace here.
## Context Loading — L1 / L2 / L3
| Layer | When | What to load |
|-------|------|-------------|
| **L1 — Always** | Once per context | This file + the platform `AGENTS.md` + rules `ARCH` and `TEST` |
| **L2 — Triggered** | When needed | Skills in use; rule `IMPL` while implementing. Conditional rules only when Required, excepted, or diff-triggered: rule `SEC` for security/AI/WebView/network/manifest/Info.plist; rule `TEST-PRACTICES` for tests/review; rule `RUNTIME-EVIDENCE` for UI/navigation/visual/platform/runtime claims; design system for UI. |
| **L3 — On-demand** | When needed | `docs/knowledge/`, `sharedContracts/openapi.yaml`, feature evidence, newly triggered rule details |

Reconcile all ten triggers in requirements/planning/review; implementation follows approved decisions plus new triggers. Sliced-lane slices run
`bash harness/scripts/print-context-index.sh --platform <android|ios> --feature-dir "$FEATURE_DIR" --slice "$FEATURE_ID"`.

**Rules are named by ID** (rule `IMPL`), never path; `.agents/project-rules.yml` maps IDs to files (split: common first). Resolve: `python3 harness/scripts/resolve-rules.py --platform <android|ios> <ID>...`.
---
## Harness Structure
| Folder | Purpose |
|--------|---------|
| `.agents/workflows/` | **Start here.** Task workflows. |
| `.agents/project-rules.yml` | Rule ID → file registry. |
| `.agents/rules/`, `.agents/skills/` | Platform-neutral rules and stage guides; platform ones live in each app's `.agents/`. |
| `.agents/gates/` | CI and review/release checklists. |
| `harness/templates/` | Output formats for plans, reviews, tests. |
| `harness/scripts/` | Common checks and workflow gates; app checks: `<app>/harness/scripts/`. |
| `.scratch/<YYYY-MM-DD>-<feature-id>/` | Dated workspace per change: plans, summary, design, evidence. |
| `docs/product/requirements/` | One file per capability (delivered behavior); a change's spec is its `intent.md` and `specs/` deltas. |
| `docs/knowledge/` | Past bugs, pitfalls, architecture decisions. |
| `docs/changes/` | One directory per delivered change. |
| `docs/product/product.md` | Capabilities and the authoritative Harness Feature Tracker. |

A `harness/scripts/<name>` path is this repo's when the script exists here (run from this root; workflow gates take `--platform <android|ios>`); otherwise it is the app's, run from `<app>/`. Platform indexes hold build/test commands and concrete APIs.
## Agent Roles
Planner, Implementer, Tester, Evaluator; workflows own assignment, stages, approvals, and gates.
Spawn subagents with `fork_turns="none"`; hand off the task, relevant context, constraints, and evidence paths.
Claude Code: `.claude/agents/`; other clients use equivalent roles from `.agents/agents/`.
## Workflow Routing — Mandatory
Before any task, identify its type and platform(s), then read the matching workflow or direct skill **in full**.

| Task type | Read this file first |
|-----------|----------------------|
| Product idea, fresh app, product roadmap or product-wide decision | `.agents/skills/product-explore/SKILL.md` (pre-delivery) |
| Feature, enhancement, or UI change | `.agents/skills/harness-router/SKILL.md` → `quick-change` / `standard-change` / `harness-planning` |
| Bug, crash, regression, unexpected behavior | `harness-router` (`bug-fixing`: Rigorous/unknown cause) |
| Next slice of an approved sliced-lane feature | `.agents/workflows/sliced-lane-generator.md` |
| Sliced-lane evaluator findings (`To be fixed`) | `.agents/workflows/harness-fix.md` |
| Independent review: bug fix, standard, ad-hoc / sliced lane | `.agents/agents/evaluator.md` / `.agents/workflows/harness-evaluation.md` |
| Plan, approve, and execute feature acceptance | `.agents/workflows/feature-acceptance.md` (then `exploratory-qa`) |
| UI-only mobile exploration | `.agents/skills/dogfood/SKILL.md` |
| App-build QA with scenario reports or network capture/mocks | `.agents/skills/exploratory-qa/SKILL.md` |
| Harness documentation, rule, gate, or evidence changes | `.agents/skills/harness-retrospective/SKILL.md` |
| App-side analytics event contracts | `.agents/skills/analytics-event-validator/SKILL.md` |
| Controlled REST/GraphQL responses during mobile QA | `.agents/skills/api-mocking/SKILL.md` (WireMock) |
| Port Android behavior or UI to iOS | `.agents/workflows/android-to-ios-migration.md` |

## Skills Index (`.agents/skills/`; platform skills: platform indexes)
- **Planning & Requirements**: `product-explore`, `impact-analysis`, `spec-driven-development`, `feature-specification`, `implementation-plan`
- **UX & Design**: `ux-design`, `ui-design-tool`, `design-to-ui`
- **Implementation**: no skill; follow the change's `Required` rules
- **Bug Fixing**: `bug-fixing`, `runtime-debugging`
- **Testing & Verification**: `test-design`, `ui-verification`, `shared-json-scenarios` + platform `*-testing`, `ios-ui-test`
- **Review & Quality**: `code-quality-fix`, `code-review-and-quality` + platform `*-code-review`, `*-test-review`, `*-code-quality-checks`
- **Session & Knowledge**: `context-management`, `knowledge-capture`, `product-docs-start`, `product-docs-close`, `documentation-and-adrs`, `karpathy-guidelines`

## Non-negotiable Rules
- **No secrets in source code** — use the platform's untracked secrets config
- **No business logic in UI views**
- **No DTOs outside the data layer**
- **No hardcoded strings** — use platform string resources
- **All UI work follows `UX/design-system/README.md`** — feature designs override it only with an explicit user-approved exception
- **All interactive elements have a stable test identifier**
- **Every new feature must have tests**
- **Platform-bound features** require a capability matrix and a real on-device boundary test per affected platform; fake evidence is supplemental. Missing runtimes/devices/models/locales/permissions/services fail loudly, never PASS.
- **No dummy production code** — every function/branch/callback implements its requirement; follow rule `IMPL`.
- **User approval before implementation** — fast: Approved `intent.md` for `behavior`/`screen`, else `Requested by user`; standard: Approved `intent.md` (+ `specs/`); rigorous: approved `implementation-plan.md` and `intent.md`, with SHA-256 recorded for `intent.md` and applicable `specs/` deltas except for rigorous refactors. `tasks.md` is not approved; `sliced-lane-generator` never re-plans. Routine work and repairs need no further approval.
- **Modes** — `harness-router` alone picks fast, standard, or rigorous (if unsure, the higher); raise it on new triggers, never lower it to dodge a check. Required independent review is never replaced by self-review.
- **UI appearance is approved by conformance review, never a screenshot golden** — Pen-frame captures, structure checks, registered components, user approval.
- **Pass every stage gate before advancing**, on every affected platform; a gate an app does not provide is recorded **missing (not run)**, never PASS.
- **Invoke every stage skill through the available skill mechanism** (the Skill tool when exposed); otherwise read the full `SKILL.md`, follow it, and record the missing interface in stage evidence.
- **Every change contract has all ten Rule Applicability rows** (`harness/templates/rule-applicability-template.md`): `Required`, `Not applicable — <reason>`, or `Exception — approved by <user/date>`. Fast and standard keep them in `intent.md`. Rigorous: The approved `implementation-plan.md` is canonical. Reviews reconcile all ten.
- **Approval evidence lives on disk**, never memory: approved `intent.md` and any required `specs/` deltas in the dated `.scratch/` workspace.
- **Parallel features: one feature per worktree** — run `bash harness/scripts/setup-worktree.sh --feature <id> --platform <android|ios|both>` first; see `docs/knowledge/pitfalls/parallel-worktrees.md` for merges and shared devices.
- **Validate lifecycle state** — run `bash harness/scripts/check-feature-lifecycle.sh` before selecting tracked work and after each tracker transition.
- **Completion requires executed evidence** — in `intent.md` `## Result` (fast, standard) or `summary.md` per stage (rigorous); do not duplicate matrices or acceptance criteria.
- **Wait once, don't poll** — run any command over a minute in the background and wait for it to finish; without notifications, check at most every 3 minutes. Never probe with `du`, `ps`, or `tail`.
- **Fix root causes; no suppressions** without explicit user approval of a documented false positive.
- **Instruction-file changes require approval** — before editing `.agents/rules/`, `.agents/workflows/`, or `.agents/skills/`, present the exact file list and proposed changes and get explicit user approval. Approval applies only to listed files; ask again if scope changes. This covers the apps' `.agents/` too. Hooks block these edits only in unattended runs.
- **Fix instruction mismatches through a PR** to the authoritative source (common here, platform in the app repo). Fix harness bugs immediately; log recurring risks in `docs/knowledge/pitfalls/`.
- **Product docs** — invoke `product-docs-start` before specifying or planning and `product-docs-close` after verified delivery; only verified behavior enters living capability files.
