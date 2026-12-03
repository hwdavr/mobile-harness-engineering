# Harness retrospective — session report picks the running agent

Date: 2026-12-03

## Incident

- **Trigger:** the user reported that Codex cannot generate a session report.
- **Observed evidence:**
  - `harness/scripts/session-report.py` declared `--agent` with `default="claude"`.
  - The command documented in `.agents/agents/delegation.md` is `python3 harness/scripts/session-report.py`, with no flag.
  - So inside Codex the report read Claude's logs. Where those are unreadable it failed with: `FAIL: no claude session log found for …/mobile-harness-engineering`. Reproduced with `HOME` pointed at an empty directory.
  - The same run with `--agent codex` reported the latest Codex session correctly.
- **Two further defects in the same lookup:**
  - `latest_codex()` read `~/.codex/sessions` directly, ignoring `CODEX_HOME`. `session_log.codex_sessions_root()` already honoured it.
  - `latest_codex()` took the newest rollout whose cwd was the project. That can be a subagent rollout written after its parent.
- **Affected stage:** session reporting and retrospectives. It is not a feature workflow stage.

## Classification and root cause

`HARNESS_ENVIRONMENT`. The reporter had a Claude-only default and no detection of the agent running it. The documented command therefore produced a wrong or failed report under Codex.

## Invariant

With no log path and no `--agent`, the session report covers the agent that runs the command. It never reports a Codex subagent rollout as the session, and it fails with a usage error when it cannot tell which agent is running.

## Harness change

**Validator:**
- `harness/scripts/lib/session_log.py`:
  - `AGENT_MARKERS` lists the variables each agent exports to its commands: `CLAUDECODE` for Claude Code, and `CODEX_THREAD_ID`, `CODEX_SANDBOX` and `CODEX_SANDBOX_NETWORK_DISABLED` for Codex. `CODEX_HOME` is user config, so it is not a marker.
  - New `running_agents(env)` and `is_codex_subagent(meta)`.
- `harness/scripts/session-report.py`:
  - `--agent` is now an override with no default. `choose_agent()` picks the running agent.
  - Outside both agents, it picks the agent with the newest session for the project.
  - Markers for both agents fail with exit 2: `pass --agent claude or --agent codex`.
  - A missing log fails with exit 1 and suggests the other agent.
  - `latest_codex()` uses `codex_sessions_root()` and skips subagent and guardian rollouts.

**Regression fixture:** `harness/scripts/tests/session-report-contract-test.sh` now builds a fake `HOME` and `CODEX_HOME` for a project, then asserts:
- `CLAUDECODE` selects Claude;
- `CODEX_THREAD_ID` selects Codex, and the parent session rather than its newer subagent rollout;
- no markers selects the newest session;
- both markers fail with exit 2;
- a missing Codex log fails with exit 1 and names `--agent claude`.

**Instruction files:** none changed. The documented command in `.agents/agents/delegation.md` is now correct as written for both agents.

## Verification

- `bash harness/scripts/tests/session-report-contract-test.sh` → `PASS: … with no log it reports the agent that runs it.`
- **Same test against the unfixed script:** `FAIL: CODEX_THREAD_ID must select the Codex session, not --agent claude by default`. This confirms the new fixture reproduces the old behaviour.
- **Real logs:**
  - Under Claude Code, `python3 harness/scripts/session-report.py --json` → `"agent": "claude"`.
  - With `env -u CLAUDECODE CODEX_THREAD_ID=x`, the same command → `"agent": "codex"`, 1 subagent.
- `bash harness/scripts/tests/agent-delegation-contract-test.sh` → PASS.
- No app source changed, so the app build, unit, coverage and lint gates are not relevant.

## Routed items

None.

## Remaining risk

- **Codex markers:** detection relies on Codex exporting `CODEX_THREAD_ID` or `CODEX_SANDBOX*` to shell commands. Both names were found in the Codex 0.172.0 binary, but Codex hasn't run the report yet. A future Codex that drops them falls back to the newest-session rule. That still picks Codex while a Codex session is the most recent one.
- **Plain terminal:** outside both agents, the newest-session rule can pick the other agent if both were used recently. `--agent` overrides it.
