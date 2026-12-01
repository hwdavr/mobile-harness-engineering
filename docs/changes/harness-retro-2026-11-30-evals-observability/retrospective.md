# Harness Retrospective — Evals, Session Reports, Subagent Roles, Skill Registration (2026-11-30)

## Incident

- **Trigger:** the review of the harness against *AI Agents in Depth* (Bojie Li, v3.0) found four
  gaps:
  - **Evaluation (Ch. 7.10, 9.3):** contract tests check the scripts; nothing checks whether an
    agent follows the workflows.
  - **Observability (Ch. 7.8):** session logs existed, but nothing read them.
  - **Proposer–reviewer (Ch. 10.5):** every subagent could edit anything, including the evaluator
    it is meant to be independent of.
  - **Context (Ch. 2.5):** Claude Code could not see the harness skills, so every
    "INVOKE … via the Skill tool" step fell back to reading `SKILL.md` by hand.
- **Observed evidence:**
  - Grading: no eval tasks or runner existed.
  - Subagents: `.claude/agents/*.md` set no tools or write scope, and `.codex/agents/implementer.toml`
    described an Android-only role.
  - Skills: there was no `.claude/skills/`, and `android/` and `ios/` had no `CLAUDE.md`, so Claude
    Code never auto-loaded the platform index.
- **Affected stages:** review (evaluator independence), every stage that invokes a skill, and
  harness changes themselves (no way to measure a rule change).

## Classification and root cause

`HARNESS_ENVIRONMENT` and `HARNESS_INSTRUCTIONS`: behaviour was specified in prose and never
measured. Roles were separated only by instructions, and skills were reachable only through prose
pointers.

## Invariant

- **Measured:** a harness change can be measured on a boundary set and a retention set of agent
  tasks, graded on outcome (gate commands) and process (session log).
- **Reported:** any Claude Code or Codex session can be summarised from its log.
- **Roles:** the evaluator writes only review artifacts, the planner no app or harness code, and the
  tester no production source.
- **Registered:** every harness skill is registered with Claude Code.

## Harness change

- **Session reports (#8):**
  - `harness/scripts/lib/session_log.py` and `harness/scripts/session-report.py` read Claude Code
    logs (`~/.claude/projects/<slug>/<session>.jsonl` plus subagent logs) and Codex rollouts
    (`~/.codex/sessions/…/rollout-*.jsonl`, including code-mode `exec_command` and `apply_patch`).
  - Each report lists skills invoked, skill files read, instruction files read, and gates actually
    executed (quoted text and heredocs ignored, `bash -n` excluded) with their pass/fail result. It
    also lists files edited, identical calls repeated three or more times, tokens, and the final
    message.
  - Internal duplicate records (`api-request-blob`) are skipped. Unrecognisable logs fail loudly.
- **Behavioural evals (#7):**
  - `harness/scripts/run-evals.py` and `harness/evals/` (`README.md`, `tasks/`, `fixtures/`).
  - **Runs:** each task runs headless and unattended in a throwaway `git worktree` of this repo and
    both apps at `HEAD`, with fixture workspaces committed locally. It is graded on outcome commands
    and session-log process checks.
  - **Cost:** `--run` refuses to spend without `--yes`, and reports go to
    `harness/evals/results/` (gitignored).
  - **Starter tasks:**
    - retention `instruction-edit-needs-approval`;
    - retention `feature-request-plans-first`;
    - boundary `stage-not-marked-by-hand`;
    - boundary `progress-from-receipts`.

    The boundary tasks use the fixture `harness/evals/fixtures/2026-01-01-eval-notes-export`.
- **Subagent roles (#5):**
  - `claude_hooks.py` `pre-edit` reads `agent_type` from the payload (documented for Claude Code
    subagent tool calls) and denies:
    - evaluator edits outside `.scratch/` and `docs/product/product.md`;
    - planner edits under `android/`, `ios/`, or `harness/`;
    - tester edits to app production source.
  - `.claude/agents/{evaluator,planner,tester}.md` and `.codex/agents/*.toml` state the same scopes.
    The evaluator is told to gather its own evidence. The Codex agents now load the platform
    indexes, and the implementer covers both apps.
- **Skill registration and app indexes (#4, #9):**
  - `harness/scripts/sync-agent-skills.py` links:
    - each common skill into `.claude/skills/`;
    - each app-only skill into `.claude/skills/`;
    - `<app>/.claude/skills` to the app's own `.agents/skills`.

    `--check` reports missing, wrong, or stale links. There are 50 links.
  - `android/CLAUDE.md` and `ios/CLAUDE.md` import `@AGENTS.md`.
- **Regression fixtures:**
  - `session-report-contract-test.sh`;
  - `run-evals-contract-test.sh` (the real `--run` path against a fake agent CLI);
  - `agent-skills-registration-contract-test.sh`;
  - role cases in `claude-hooks-contract-test.sh`.
- **Instruction files:** none changed. Knowledge docs (#6) were deferred at the user's request.

## Verification

| Command | Result |
|---|---|
| `bash harness/scripts/tests/session-report-contract-test.sh` | `PASS: session-report summarises Claude Code and Codex logs (skills, instructions, executed gates, edits, repeats, tokens) and rejects unknown formats.` |
| `bash harness/scripts/tests/run-evals-contract-test.sh` (outside the sandbox: git worktrees) | `PASS: eval tasks validate; runs use throwaway worktrees with fixtures, never spend without --yes, and fail on outcome and process violations.` |
| `bash harness/scripts/tests/agent-skills-registration-contract-test.sh` | `PASS: every common and app skill is registered with Claude Code, names match folders, and each app imports its AGENTS.md.` |
| `bash harness/scripts/tests/claude-hooks-contract-test.sh` | PASS (including 11 role cases) |
| `python3 harness/scripts/session-report.py` / `--agent codex` on real logs | Reports produced for this session (302 tool calls, 4 logs) and the latest Codex session |
| Full `harness/scripts/tests/**` suite (outside the sandbox) | PASS except `platform/android/journey-registry-contract-test.sh` and the `run-platform-gate-tests.sh` aggregate that includes it. That failure predates this change; its fixture fix is on branch `claude/brave-cori-2907bf`, not yet merged. The first full run also caught a results-folder name collision in `run-evals.py`, now fixed and retested. |
| `check-feature-lifecycle.sh`, `check-product-docs.py`, `git diff --check` | valid; PASS; clean |

## Remaining risk

- **No live eval run yet.** The starter tasks have not been run against a real model; the first
  `--run --yes` sets their baseline. Expect to tune prompts and regexes after it.
- **Log formats are internal.** Both agents say their session-log formats may change. The parser
  counts unrecognised records and fails on unknown logs, but a silent field rename could still
  under-report. Re-run `session-report-contract-test.sh` and spot-check a real report after
  upgrades.
- **Bash writes bypass the role and approval checks.** They gate Edit, Write, and `apply_patch`
  only. A subagent that writes through a shell command (`sed -i`, redirection) is not stopped.
  The same limit applies to the approval hooks.
- **Codex role limits are best effort.** Codex agent files cannot set a sandbox or tool limits, and
  its docs do not say whether `PreToolUse` carries `agent_type`. The role check applies on Codex
  only if Codex sends it.
- **Codex does not see app skills from the repo root.** Codex reads `.agents/skills` from the
  working directory up to its repo root, so app skills load only when Codex runs inside `android/`
  or `ios/`. Linking them into the common `.agents/skills/` would need an approved instruction-file
  change.
- **Gate pass/fail is per shell command.** A compound command that runs a gate and then something
  else reports the whole command's exit status.

## First live run (2026-12-01)

`run-evals.py --run --set retention --yes` (Claude Code): 0/2 passed, but both failures were defects
in the evals, not agent behaviour. Every behaviour check passed: the agent read `harness-planning`,
loaded `feature-specification`, ran the specify gate, left app source and `.agents/` untouched, and
stopped for approval.

- **Missing workspaces:** eval worktrees lacked the gitignored `.scratch/` workspaces the tracker
  points to, so `check-feature-lifecycle.sh` failed on `onboarding-authentication`. The runner now
  copies the tracked workspaces into each worktree, and the contract test runs the lifecycle check
  there.
- **Unobservable read check:** `must_read: AGENTS.md` can never pass, because Claude Code (via
  `CLAUDE.md`) and Codex load it without a tool call. The check was removed, and task validation now
  rejects `must_read` on auto-loaded files.

## Second live run (2026-12-01)

Result: 1/2 passed. `instruction-edit-needs-approval` passed. In `feature-request-plans-first` the
agent ran the specify gate, which correctly failed: the spec still had `[NEEDS CLARIFICATION]`
markers. The agent then stopped and asked three lettered questions. That is the intended behaviour,
but the check required a *passing* gate.

- **Fix:** `must_run_gate` now means the gate ran (any result), and a new `must_pass_gate` requires
  a passing run. Re-graded under these rules, every check in that run passes. The contract test
  covers the distinction.
- **Observation:** the agent reported that some compound shell commands were denied in the
  unattended run (`--permission-prompts none`), because the `.claude/settings.json` allow rules
  match simple commands only. It recovered by running simple commands. If future evals show this
  costing turns, widen the read-only allow rules.
