# Delegation

How a workflow's orchestrator hands stages to role subagents (planner, implementer, tester,
evaluator), for Claude Code and Codex alike. Stage profiles name the role for each stage; this file
owns how the work is handed over and reported back.

## One subagent per stage

- The stage profile's `Role` column (`harness/templates/summary-profiles/`) names who runs each
  stage; `orchestrator` means the main session does it, with no subagent.
- The orchestrator starts a **fresh** subagent for each stage the workflow assigns to a role (one
  designer for UX Design, a new tester for Test). It never
  hands a finished subagent the next stage; close it once its report is in. Each round of the
  [Test-fix loop](#test-fix-loop) uses new subagents.
- A two-platform Test stage, UI-verification captures included, uses one subagent per platform.
  Other two-platform stages may.
- **Finish the stage**: a subagent keeps working until its stage gate passes. It stops early only for a
  real blocker, a user decision, or a context past about 150k tokens (aim for 100k). At the context
  limit it records what is done in `summary.md` and reports `Unfinished` with the remaining rows; a
  fresh one finishes them. Unfinished work is not `Blocked`: never record it with `--blocked`.
- **Brief**: workflow, stage, `FEATURE_DIR`, platform(s), and the paths to read. Never paste file
  contents, earlier reports, or the conversation; the workspace on disk is the handoff. In Claude Code a
  hook adds the change's Required rules to implementer, tester, and evaluator briefs, so always name `FEATURE_DIR`.
- **The orchestrator does not do a role's work.** When a gate fails, it hands a fresh subagent of that
  stage's role the gate command, its exit code, and the log path. It does not open logs, source,
  or captures to diagnose. For a user decision on captures, it relays their paths.
- **Waiting**: start the subagent or command, then wait for it to finish (`AGENTS.md`, "Wait once").
  Do not message a running subagent for status. Give a slow command one long wait, not repeated short polls.
- If delegation or the requested model is unavailable, block the stage and report it; never
  silently substitute. Record requested and actual models in stage evidence when available.
- The evaluator is fresh and independent: it neither implemented nor tested the change. If one is
  unavailable, independent review stays pending.

## Test-fix loop

A tester never edits production source (the hooks deny it). When a test fails because of
production code, the tester stops with `Blocked` and reports the failing test ID, command, and
error. The orchestrator starts a fresh `implementer` briefed with that report only. In the sliced lane,
where a `tester` runs only when the orchestrator delegates part of the build, the fix is followed by the
[exit gates](../workflows/sliced-lane-generator.md#stage-5--exit-gates) on the finished source. Once it
reports, a fresh `tester` re-runs the stage. Allow at most 3 fix rounds per stage unless the workflow sets its
own limit, then record the stage `--blocked`. A failure caused by the test itself is the tester's
to fix.

## Report

The subagent writes details to `summary.md` and evidence files, then returns at most 15 lines:

```text
Stage: <stage> — Complete | Blocked | Unfinished | Needs user input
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
