# AGENTS.md
Read this index, then the platform index of each app you change, then the workflow. Keep it under 120 lines.
## Project
Notes app for Android and iOS; treat it as a production product, not a demo. This repo holds the **common** harness.
Apps live in `android/` and `ios/`, each with its own platform index, rules, skills, and gates. A change to both apps loads both indexes and keeps one `.scratch/` workspace here.
## Context Loading — L1 / L2 / L3
| Layer | When | What to load |
|-------|------|-------------|
| **L1 — Always** | Every session | This file + the platform `AGENTS.md` + rules `ARCH` and `TEST` |
| **L2 — Phase-triggered** | Per stage | Stage skill(s); Rule Applicability template for requirements/planning/review; rule `IMPL` during Implementation. Conditional rules only when Required, excepted, or diff-triggered: rule `SEC` for security/AI/WebView/network/manifest/Info.plist; rule `TEST-PRACTICES` for tests/review; rule `RUNTIME-EVIDENCE` for UI/navigation/visual/platform/runtime claims; design system for UI. |
| **L3 — On-demand** | When needed | `docs/knowledge/`, `sharedContracts/openapi.yaml`, feature evidence, newly triggered rule details |

Reconcile all ten triggers in requirements/planning/review; implementation follows approved decisions plus new triggers. Sliced-lane slices run
`bash harness/scripts/print-context-index.sh --platform <android|ios> --feature-dir "$FEATURE_DIR" --slice "$FEATURE_ID"`.

**Rules are named by ID** (rule `IMPL`), never path; `.agents/project-rules.yml` maps IDs to files (split: common first). Resolve: `python3 harness/scripts/resolve-rules.py --platform <android|ios> <ID>...`.
---
## Harness Structure
| Folder | Purpose |
|--------|---------|
| `.agents/workflows/` | **Start here.** Task workflows for both platforms. |
| `.agents/project-rules.yml` | Rule ID → file registry. |
| `.agents/rules/`, `.agents/skills/` | Platform-neutral rules and stage guides; platform ones live in each app's `.agents/`. |
| `.agents/gates/` | CI and review/release checklists. |
| `harness/templates/` | Output formats for plans, reviews, tests. |
| `harness/scripts/` | Common checks and workflow gates (specs, plans, lifecycle, evidence, design, generators); app checks: `<app>/harness/scripts/`. |
| `.scratch/<YYYY-MM-DD>-<feature-id>/` | Dated workspace per feature/bug fix: plans, summary, design, evidence. |
| `docs/product/requirements/` | One file per capability (delivered behavior); a change's spec is its `intent.md`, `design.md`, `specs/`. |
| `docs/knowledge/` | Past bugs, pitfalls, architecture decisions (L3). |
| `docs/changes/` | Audit trail — one directory per delivered change. |
| `docs/product/product.md` | Capabilities and the authoritative Harness Feature Tracker. |

A `harness/scripts/<name>` path is this repo's when the script exists here (run from this root; workflow gates take `--platform <android|ios>`); otherwise it is the app's, run from `<app>/`.
## Agent Roles
Planner, Implementer, Tester, Evaluator; workflows own assignment, stages, approvals, and gates.
When spawning a subagent, use `fork_turns="none"` and include the task, relevant context, constraints, and evidence paths in its handoff.
Claude Code: `.claude/agents/`; other clients use equivalent roles from `.agents/agents/`.
## Workflow Routing — Mandatory Step Before Any Task
Before any task, identify its type and platform(s), read the matching workflow or direct skill **in full**, and follow every stage before writing code.

| Task type | Read this file first |
|-----------|----------------------|
| New feature, or enhancement beyond the quick-change entry check (Specify picks the lane) | `.agents/workflows/harness-planning.md` |
| Bug, crash, regression, or unexpected behavior | `.agents/skills/bug-fixing/SKILL.md` |
| Refactor, logic bug fix, test-only, bounded behavior, appearance-only change, or low-risk new screen passing its entry check (one app) | `.agents/workflows/quick-change.md` |
| Implement an approved single-lane feature | `.agents/workflows/single-lane-generator.md` |
| Next slice of an approved sliced-lane feature | `.agents/workflows/sliced-lane-generator.md` |
| Sliced-lane evaluator findings (`To be fixed`) | `.agents/workflows/harness-fix.md` |
| Independent review: single lane / sliced lane | `.agents/workflows/feature-review.md` / `.agents/workflows/harness-evaluation.md` |
| Plan, approve, and execute feature acceptance | `.agents/workflows/feature-acceptance.md` (then `exploratory-qa`) |
| UI-only mobile exploration | `.agents/skills/dogfood/SKILL.md` |
| App-build QA with scenario reports or network capture/mocks | `.agents/skills/exploratory-qa/SKILL.md` (reuses `dogfood`) |
| Harness documentation, rule, gate, or evidence changes | `.agents/skills/harness-retrospective/SKILL.md` |
| App-side analytics event contracts | `.agents/skills/analytics-event-validator/SKILL.md` |
| Controlled REST/GraphQL responses during mobile QA | `.agents/skills/api-mocking/SKILL.md` (WireMock) |
| Port Android behavior or UI to iOS | `.agents/workflows/android-to-ios-migration.md` |

## Skills Index (`.agents/skills/`; platform skills are listed in each platform index)
- **Planning & Requirements**: `spec-driven-development`, `feature-specification`, `implementation-plan`
- **UX & Design**: `ux-design`, `ui-design-tool`, `design-to-ui`
- **Implementation**: `api-contract-update` + platform `*-implementation`, `*-ui-layer`
- **Bug Fixing**: `bug-fixing` (RED reproduction → approved Fix Plan → GREEN verification)
- **Testing & Verification**: `test-design`, `ui-verification`, `shared-json-scenarios` + platform `*-testing`, `*-unit-test`
- **Review & Quality**: `code-quality-fix`, `code-review-and-quality` + platform `*-code-review`, `*-test-review`, `*-code-quality-checks`
- **Session & Knowledge**: `context-management`, `knowledge-capture`, `documentation-and-adrs`, `karpathy-guidelines`

## Non-negotiable Rules
Platform indexes name the concrete APIs.
- **No secrets in source code** — use the platform's untracked secrets config
- **No business logic in UI views**
- **No DTOs outside the data layer**
- **No hardcoded strings** — use platform string resources
- **All UI work follows `docs/product/design_system.md`** — feature designs override it only with an explicit user-approved exception
- **All interactive elements have a stable test identifier**
- **Every new feature must have tests**
- **Platform-bound features** require a capability matrix and a real on-device boundary test per affected platform; fake evidence is supplemental. Missing runtimes/devices/models/locales/permissions/services fail loudly, never PASS.
- **No dummy production code** — every function/branch/callback implements its requirement; follow rule `IMPL`.
- **User approval before implementation** — approved `implementation-plan.md` + `test-plan.md` (intent/design/specs SHA-256 recorded); sliced lane adds `tasks.md` + `feature_list.json`; `sliced-lane-generator` never re-plans; quick change: its Approved `intent.md`.
- **Quick change** — within its entry check; one agent; passes `check-quick-change.sh` (`--complete` at close) with a recorded self-check, no separate review.
- **UI appearance is approved by conformance review, never a screenshot golden** — Pen-frame captures, structure checks, registered components, user approval.
- **Pass every stage gate before advancing**, on every affected platform; a gate an app does not provide is recorded **missing (not run)**, never PASS.
- **Invoke every stage skill through the available skill mechanism** (the Skill tool when exposed); otherwise read the full `SKILL.md`, follow it, and record the missing interface in stage evidence.
- **Every implementation plan has all ten Rule Applicability rows** (`harness/templates/rule-applicability-template.md`): `Required`, `Not applicable — <reason>`, or `Exception — approved by <user/date>`. The approved `implementation-plan.md` is canonical; `test-plan.md` links its `#rule-applicability`; reviews reconcile all ten.
- **Approval evidence lives on disk**, never memory: approved `intent.md`, `design.md`, and `specs/` deltas in the dated `.scratch/` workspace.
- **Validate lifecycle state** — run `bash harness/scripts/check-feature-lifecycle.sh` before selecting tracked work and after each tracker transition.
- **Stage completion requires evidence** — `summary.md` cites an existing artifact path and one-line excerpt per completed stage; do not duplicate matrices or acceptance criteria.
- **Fix root causes; no suppressions** without explicit user approval of a documented false positive.
- **Instruction-file changes require approval** — before editing `.agents/rules/`, `.agents/workflows/`, or `.agents/skills/`, present the exact file list and proposed changes and get explicit user approval. Approval applies only to listed files; ask again if scope changes. This covers the apps' `.agents/` too.
- **Fix instruction mismatches through a PR** to the authoritative source (common here, platform in the app repo). Fix harness bugs immediately; log recurring risks in `docs/knowledge/pitfalls/`.
- **Product docs** — follow rule `PRODUCT-DOCS`; `archive-change.py` merges the `.scratch/` spec after delivery; keep `docs/product/product.md` current.

Build/test commands are in each platform index.
