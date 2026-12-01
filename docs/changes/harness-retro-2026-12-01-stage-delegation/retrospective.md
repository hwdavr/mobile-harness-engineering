# Harness Retrospective — One Subagent per Stage, Short Reports (2026-12-01)

## Incident

- **Trigger:** measuring the sample-tabs single-lane feature (both apps, planning to done) from its
  session logs showed roughly 395M tokens processed over about 1,080 tool calls, about 99% of them
  cache reads. Every call re-sends the whole context, so cost grows with calls × context size.
- **Observed evidence** (`python3 harness/scripts/session-report.py <rollout>` on the Codex sessions
  of 2026-11-30):

  | Subagent | Stages | Tool calls | Tokens |
  |---|---|---|---|
  | Peirce `/root/planner` | Specify & Clarify, UX Design, Implementation Plan & Analyze | 310 | 79.1M |
  | Dirac `/root/implement_tabs` | — | 101 | 22.6M |
  | Poincare `/root/test_tabs` | Implementation Plan & Analyze | 189 | 46.4M |

  - **Planner:** one planner ran all three planning stages; its late calls carried about 417k
    tokens of context (window 475k).
  - **Orchestrators:** the two Codex orchestrator threads used another 76M.
  - **Claude Code:** the final Claude Code verification session (177M) used no subagents.
- **Affected stages:** every delegated stage in `harness-planning`, `single-lane-generator`,
  `sliced-lane-generator`, `harness-fix`, `feature-review`, `harness-evaluation`, and
  `feature-acceptance`.

## Classification and root cause

`WORKFLOW_GAP`.
- **Role, not stage:** workflows assigned work to roles, not to stages ("Use `planner` for Specify,
  UX Design, and Implementation Plan"), so one subagent served several stages.
- **No handoff contract:** nothing defined what a subagent is briefed with or what it reports back.
- **Duplication:** the fail-closed delegation paragraph was copied into all seven workflows.

## Invariant

Each delegated stage gets a fresh subagent briefed with paths, not content. It returns a report of at
most 15 lines, and the session report flags any harness-role subagent that touched more than one
stage or returned a longer report.

## Harness change

- **Contract:** new `.agents/agents/delegation.md`, the single owner of how stages are delegated (one
  fresh subagent per stage, the brief, fail-closed and model evidence, evaluator independence) and
  of the report format (`## Report`, at most 15 lines).
- **Workflows (approved by the user, 2026-12-01):**
  - All seven delegating workflows keep their role line and replace the copied paragraph with
    "Delegate one fresh subagent per stage and follow [delegation](../agents/delegation.md)."
  - `harness-planning` now reads "Use a fresh `planner` for each of Specify, UX Design, and
    Implementation Plan."
- **Role files:**
  - `.agents/agents/{planner,generator,tester,evaluator}.md` link `delegation.md#report`.
  - `.claude/agents/*.md` and `.codex/agents/*.toml` point to it, so both Claude Code and Codex
    subagents see the format on launch.
- **Measurement:** `harness/scripts/lib/session_log.py` and `session-report.py`.
  - **Gate stages:** `stages` lists the summary stages named by executed gates. Gate slugs are
    mapped through `check-stage-artifacts.sh`'s `RECEIPT_STAGE` cases, read at runtime, so a gate
    and its receipt count once.
  - **Subagent discovery:**
    - Claude Code: `subagents/agent-*.jsonl`, with `.meta.json` `agentType`.
    - Codex: rollouts whose `session_meta` names the parent thread. Approval "guardian" reviewers
      are excluded; the role is inferred from `agent_path`.
  - **Subagent table:** one row per subagent with role, stages, tool calls, tokens, report lines,
    and flags.
  - **Forked history:** a forked Codex subagent is measured only from
    `subagent_history_start_ordinal`, so the parent history it inherits is not credited to it.
- **Regression fixtures:**
  - **New:** `harness/scripts/tests/agent-delegation-contract-test.sh`. It checks that role
    definitions point to the report and that the 15-line limit agrees between the contract and the
    code. Claude and Codex fixtures cover stage flags, report-length flags, unflagged helper
    subagents, excluded forked history, and excluded guardians.
  - **Updated:** `agent-routing-contract-test.sh` now requires each workflow to link the contract
    and not restate it, and requires the contract itself to hold the fail-closed, model-evidence,
    and independence rules. Its negative fixtures were moved accordingly.

## Verification

| Command | Result |
|---|---|
| `bash harness/scripts/tests/agent-delegation-contract-test.sh` | `PASS: one delegation contract is linked from every delegating workflow and role definition, and session-report measures each subagent's stages, tokens, and report length …` |
| `bash harness/scripts/tests/agent-routing-contract-test.sh` (outside the sandbox: `mktemp`) | `PASS: seven workflows directly name required roles and link the one delegation contract …` |
| `session-report`, `run-evals`, `claude-hooks`, `codex-hooks`, `stage-progress`, `agent-skills-registration` contract tests | PASS |
| All 35 `harness/scripts/tests/*.sh` (outside the sandbox) | 34 PASS. `run-platform-gate-tests.sh` fails only on `platform/android/journey-registry-contract-test.sh`, which predates this change (fix on branch `claude/brave-cori-2907bf`). |
| `session-report.py` on the sample-tabs Codex rollouts | Planner flagged `touched 3 stages`; implementer and tester rows no longer inherit the parent's planning gates |
| `check-feature-lifecycle.sh`, `check-product-docs.py`, `git diff --check` | valid; PASS; clean |

No app source changed, so app build, test, and lint gates were not relevant.

## Remaining risk

- **Codex subagents fork the parent's context.** Each sample-tabs Codex subagent rollout starts with
  `forked_from_id` and a copy of the parent history; Dirac's first call already carried about 165k
  tokens. Even a per-stage Codex subagent pays for the parent's context unless it is spawned without
  history. Whether Codex's spawn tool offers that was not verified here; check the Codex
  multi-agent docs before relying on per-stage subagents to cut Codex cost.
- **Not enforced at run time.** No hook can make an orchestrator spawn a fresh subagent per stage or
  keep a report short; the session report flags violations afterwards. A boundary eval could check it
  per run, at model cost.
- **Stage detection relies on gates.** A subagent that does a stage's work without running its gate
  shows no stage, so it cannot be flagged for touching several.
- **Codex role names are inferred** from orchestrator-chosen `agent_path` names; an unrecognised
  name is shown as-is and is not flagged.

## Follow-up: stage roles in the generator lanes (2026-12-01)

- **Gap:**
  - **Intro contradicted the role line:** `sliced-lane-generator` said "Use `tester` for Test", but
    its intro ("acting as the **Generator** (Implementer) agent") read as one implementer running
    every stage.
  - **Unowned stages:** seven of its nine stages had no owner.
  - **No fix loop:** the hooks deny testers production edits, so a production-code test failure
    had no defined route.
  - **Single lane:** had the same gaps.

  The sample-tabs Claude Code session ran Testing and UI Verification itself, with no tester.
- **Invariant:** every generator stage has exactly one owner (a role, or `orchestrator`), stated
  once in its stage profile. A tester never fixes production code: fixes go through a fresh
  implementer and then a fresh tester.
- **Change (approved by the user, 2026-12-01):**
  - **Stage profiles:** `harness/templates/summary-profiles/{harness-planning,single-lane-generator,
    sliced-lane-generator}.md` gain a `Role` column. `stage_progress.profile_roles()` reads it; the
    Stage Progress table is unchanged.
  - **Sliced lane:** `sliced-lane-generator.md` and `single-lane-generator.md` name the orchestrator
    as the runner and link the profile. Sliced: `implementer` for Implement and Code Quality Fix,
    `tester` for Test.
  - **Single lane:** `implementer` for Implementation and Code Quality Fix, `tester` for Testing and
    UI Verification.
  - **Test-fix loop:** both lanes send production-code test failures to the new Test-fix loop in
    `delegation.md` (at most 3 rounds unless the workflow sets its own limit; sliced keeps its Strict
    Verification Gate limit).
  - **Delegation contract:** `delegation.md` says profiles own the roles and that each fix round
    uses new subagents.
- **Measurement:** `session-report.py` flags a subagent that ran a stage the profile assigns to
  another role ("Testing run by implementer; profile assigns tester"). Under "Orchestrator stage
  flags" it lists stages the main session ran itself. On the sample-tabs logs this flags the Claude
  Code session ("Testing run by orchestrator; profile assigns tester") and the Codex orchestrator
  re-running the planner's gates.
- **Regression fixture:** `agent-delegation-contract-test.sh` asserts:
  - **Profiles:** every generator stage has a Role.
  - **Workflows:** both lanes link their profile and the Test-fix loop, and neither keeps the
    single-implementer intro.
  - **Flags:** an implementer running the Testing gate, and an orchestrator doing so, are both
    flagged.
- **Remaining risk:**
  - **Re-runs flagged:** an orchestrator re-running a gate only to confirm a subagent's result is
    flagged as running the stage; the contract tells it to use `record-stage.py --status` instead.
  - **After the fact only:** nothing blocks a mismatch while the agent runs.
