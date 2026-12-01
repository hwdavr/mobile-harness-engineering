# Delegation

How a workflow's orchestrator hands stages to role subagents (planner, implementer, tester,
evaluator), for Claude Code and Codex alike. Workflows name the role for each stage; this file owns
how the work is handed over and reported back.

## One subagent per stage

- The orchestrator starts a **fresh** subagent for each stage the workflow assigns to a role (one
  planner for Specify, a new planner for UX Design, another for Implementation Plan). It never
  hands a finished subagent the next stage; close it once its report is in. A stage that loops
  (UI Verification ↩) stays in one subagent. A two-platform stage may use one subagent per
  platform.
- **Brief**: workflow, stage, `FEATURE_DIR`, platform(s), and the paths to read. Never paste file
  contents, earlier reports, or the conversation; the workspace on disk is the handoff.
- If delegation or the requested model is unavailable, block the stage and report it; never
  silently substitute. Record requested and actual models in stage evidence when available.
- The evaluator is fresh and independent: it neither implemented nor tested the change. If one is
  unavailable, independent review stays pending.

## Report

The subagent writes details to `summary.md` and evidence files, then returns at most 15 lines:

```text
Stage: <stage> — Complete | Blocked | Needs user input
Gate: <command> → exit <n>
Artifacts: <paths written>
Questions / blockers: <one line each, or none>
Next: <the next stage, or what the user must decide>
```

No logs, diffs, file contents, or restated plans. The orchestrator checks the result with
`python3 harness/scripts/record-stage.py "$FEATURE_DIR" --status`, not by re-reading the
artifacts, and relays questions to the user word for word.

`python3 harness/scripts/session-report.py` lists each subagent's stages, tool calls, tokens, and
report length, and flags a subagent that touched more than one stage or returned more than 15 lines.
