# Harness Retrospective — Claude Code Hooks and Launcher Limits (2026-11-30)

## Incident

- **Trigger:** a review of the harness against *AI Agents in Depth* (Bojie Li, v3.0, Ch. 1.2 and
  5.1.4: "executable constraints take precedence over prompt guidance") found that every
  AGENTS.md approval and completion rule was enforced only by the agent remembering it.
- **Observed evidence:**
  - No `.claude/settings.json` and no hooks existed in the common repo or either app.
  - `harness/scripts/claude-harness-generator.sh` launched every mode with
    `--dangerously-skip-permissions`, with no spend or time limit.
  - Instruction-file approval (`.agents/{rules,workflows,skills}/`) was checked only by
    `instruction-change-approval-contract-test.sh`, which asserts the text of the rule, not its
    enforcement.
- **Affected stages:** implementation (source edits before approval), any stage that edits
  instruction files, and stage completion (stopping with failing gates).

## Classification and root cause

`HARNESS_ENVIRONMENT`: the gates exist as scripts, but nothing in the agent loop runs them. Claude
Code owns the loop, so its hooks and permission settings are the only deterministic enforcement
point the harness can use.

## Invariant

Instruction-file edits and app production-source edits without an approved plan or quick-change
intent cannot pass without a human decision, and are denied when no human is present. A session
with uncommitted changes cannot stop while the lifecycle or approved-artifact gates fail, and
retries of that stop are bounded.

## Harness change

- **Hooks:** `harness/scripts/claude_hooks.py` (dependency-free; one entry point per event):
  - `pre-edit` (PreToolUse, Edit/Write/MultiEdit/NotebookEdit):
    - `.agents/{rules,workflows,skills}/` (common, `android/`, `ios/`) → `ask`.
    - Production source under each adapter's `MAIN_SOURCE_DIR` → `ask` unless some `.scratch`
      workspace has an Approved `implementation-plan.md` or an Approved quick-change `intent.md`.
    - Both become `deny` when unattended (`bypassPermissions`, `dontAsk`, or
      `HARNESS_UNATTENDED=1`). Test sources are not gated, because the bug-fix RED reproduction
      precedes approval.
  - `post-edit` (PostToolUse): `bash -n` / Python compile / JSON parse of the edited file, plus
    the app's changed-file source-rule checkers. Only findings naming the edited file are fed back
    (exit 2). A checker that cannot run is reported as "not a pass", never hidden.
  - `stop` (Stop, SubagentStop): when the root or an app has uncommitted changes, runs
    `check-feature-lifecycle.sh`, `check-spec-plan-consistency.py` for active tracker rows that
    have a plan, and `git diff --check`. It blocks with the failures, never re-enters
    (`stop_hook_active`), and releases after `HARNESS_MAX_STOP_BLOCKS` (default 2) blocks, telling
    the agent to report them (circuit breaker).
  - `session-start` (startup/resume/clear/compact): a code-computed status bar showing branch,
    uncommitted paths, tracker validity, per-feature artifacts, plan status, approval-hash drift,
    and which workspaces authorize source edits.
- **Settings:** `.claude/settings.json`
  - Wires the five events above.
  - Allows the harness/build/test/git-read/add/commit commands the workflows run.
  - Denies `git push`, `git reset --hard`, `git clean`, `rm -rf`, and reading or editing the app
    secrets files (`local.properties`, `Config/Secrets.xcconfig`, `*.local.xcconfig`, `.env*`).
- **Launcher:** `harness/scripts/claude-harness-generator.sh`
  - Interactive: `--permission-mode $HARNESS_CLAUDE_PERMISSION_MODE` (default `auto`;
    `bypassPermissions` is refused).
  - Headless: `acceptEdits`, `--permission-prompts none`, `HARNESS_UNATTENDED=1`,
    `--max-budget-usd` (default 25), and a wall-clock cap via `harness/scripts/lib/with-timeout.sh`
    (default 7200 s, exit 142).
- **Regression fixture:** `harness/scripts/tests/claude-hooks-contract-test.sh` builds fixture
  projects and asserts each decision (ask/deny/allow), syntax feedback, stop gating, re-entry
  guard, circuit breaker, status bar, time limit, launcher refusal, and settings wiring.
- **Instruction files:** none changed (`.agents/` untouched; no approval needed).

## Verification

| Command | Result |
|---|---|
| `bash harness/scripts/tests/claude-hooks-contract-test.sh` | `PASS: Claude hooks enforce instruction approval, source-edit authorization, edit feedback, bounded completion gates, and launcher limits.` |
| `bash harness/scripts/tests/auto-harness-generator-contract-test.sh` | PASS (run outside the agent sandbox: its `mktemp` needs the system temp folder) |
| `bash harness/scripts/tests/generator-lane-selection-contract-test.sh` | PASS (outside sandbox, same reason) |
| `bash harness/scripts/tests/agent-routing-contract-test.sh` | PASS (outside sandbox, same reason) |
| `instruction-budget`, `instruction-change-approval`, `feature-lifecycle` contract tests | PASS |
| `bash harness/scripts/check-feature-lifecycle.sh` | `Feature lifecycle tracker valid: 2 feature(s), 1 in progress.` |
| `bash harness/scripts/claude-harness-generator.sh --check` | exit 2, "No pending harness tasks" (unchanged behavior) |
| `git diff --check` | clean |

No app source changed, so the app build, unit, and lint gates were not run.

## Routed items (outside this change)

- **Android full-source baseline:** `bash harness/scripts/check-full-source-rules.sh` exits 1 on
  the current Android checkout (Compose, Navigation, Edge-to-edge checks). Not yet confirmed
  outside the agent sandbox; route to the Android app as a possible `APPLICATION_DEFECT`. The iOS
  bundle also failed, but only because the Swift checker cannot build inside the agent sandbox.
- **Skills not registered with Claude Code:** `.agents/skills/` is not exposed through
  `.claude/skills`, so the Skill tool cannot load them. Changing this touches instruction-file
  routing and needs its own approved change.

## Remaining risk

- **Coarse authorization:** any one Approved plan authorizes production-source edits in either
  app. The gate does not yet check that the edited file is in that plan's file list.
- **App checkers not exercised by the contract test:** the post-edit path that runs them against a
  real violating file is untested. Only the syntax path is covered.
- **Hooks not observed end to end:** they were verified by replaying hook payloads. A live
  `claude -p` session was not run, to avoid spend.
- **Dependency on Claude Code's hook contract:** the payload fields used are `permission_mode`,
  `stop_hook_active`, `tool_input.file_path`, and `session_id`. A CLI upgrade that changes them
  would surface as contract-test failures only if the fixtures are updated to match.
