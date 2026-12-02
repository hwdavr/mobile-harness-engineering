# Harness Retrospective — Codex Hooks, Rules, and Launchers (2026-11-30)

## Incident

- **Trigger:** the Claude Code hooks, permission rules, and launcher limits added earlier today
  (`harness-retro-2026-11-30-claude-hooks`, `harness-retro-2026-11-30-stage-receipts`) applied
  only to Claude Code.
- **Observed evidence:**
  - Codex read no harness hooks or rules. `.codex/` held only agent definitions.
  - `codex-harness-generator.sh` and `auto-harness-generator.sh` launched Codex with `--yolo`
    (`--dangerously-bypass-approvals-and-sandbox`) in every mode, with no time limit.
  - The auto launcher's quota probe also ran `codex exec --yolo ping`.
  - The user's global Codex config sets `approvals_reviewer = "auto_review"`, so even sandbox
    approval prompts were answered by a model, not the user.
- **Affected stages:** the same as the Claude Code change: instruction-file edits, source edits
  before approval, secrets, and stage completion, for every Codex-run workflow.

## Classification and root cause

`HARNESS_ENVIRONMENT`: enforcement was wired to one agent's configuration format. Codex has
equivalent mechanisms (hooks, exec-policy rules, sandbox and approval settings), but nothing
configured them, and its launchers disabled them.

## Invariant

A Codex session gets the same AGENTS.md enforcement as a Claude Code session:
- instruction-file and unapproved source edits cannot pass without a human decision;
- secrets files are never read or edited by the agent;
- destructive git and deletion commands are forbidden;
- a dirty session cannot stop with failing gates;
- no launcher bypasses approvals, the sandbox, or reviewed hooks.

## Harness change

- **One hook script for both agents:** `harness/scripts/claude_hooks.py` now accepts
  `--agent codex`, and its project root can come from `HARNESS_PROJECT_DIR`.
  - Codex edits arrive as `apply_patch` patch text. Every `Add` / `Update` / `Delete` /
    `Move to` path is checked, and the strictest decision wins.
  - Codex hooks cannot answer "ask", so instruction and unapproved source edits are denied. The
    user approves instruction files for a Codex session by launching it with
    `HARNESS_APPROVED_INSTRUCTION_FILES="<path>,<path>"`, naming exactly the approved files. This
    is never honoured when unattended.
  - Secrets files (`local.properties`, `Secrets.xcconfig`, `*.local.xcconfig`, `.env*`) are
    denied in edits for both agents. A new `pre-shell` hook (Codex `Bash`) denies commands that
    name them.
  - `post-edit`, `stop`, and `session-start` behave the same on both agents.
- **`.codex/hooks.json`:** wires SessionStart, PreToolUse (`^apply_patch$` → pre-edit,
  `^Bash$` → pre-shell), PostToolUse, Stop, and SubagentStop. The command locates the harness root
  with `git rev-parse --show-superproject-working-tree --show-toplevel`, so it also works from
  inside the `android/` or `ios/` submodule.
- **`.codex/rules/harness.rules`:** exec-policy rules forbid `git push`, `git reset --hard`,
  `git clean`, and `rm -rf` / `-fr`, with inline match and not_match examples.
- **Launchers:**
  - `harness/scripts/lib/codex-launch.sh` is shared by both launchers.
    - Interactive and background: `--sandbox workspace-write --ask-for-approval on-request
      -c approvals_reviewer=user`.
    - `HARNESS_CODEX_SANDBOX` may be only `workspace-write` or `read-only`.
  - `harness/scripts/lib/codex-headless.sh` runs headless sessions:
    - `codex exec --sandbox workspace-write -c approval_policy=never`, with `HARNESS_UNATTENDED=1`;
    - a wall clock of `HARNESS_CODEX_MAX_SECONDS` (default 7200) via `with-timeout.sh`;
    - `--dangerously-bypass-hook-trust` is passed only after checking that every hook source
      matches the committed HEAD. Otherwise it refuses to run.
  - The quota probe now runs `codex exec --sandbox read-only -c approval_policy=never ping`.
- **Regression fixtures:**
  - `harness/scripts/tests/codex-hooks-contract-test.sh` (new). It requires the codex CLI and
    fails loudly without it.
  - `auto-harness-generator-contract-test.sh` now expects sandboxed Codex arguments, recognises the
    probe by its final `ping` argument, and runs in a committed fixture.
- **Instruction files:** none changed.

## Verification

| Command | Result |
|---|---|
| `bash harness/scripts/tests/codex-hooks-contract-test.sh` | `PASS: Codex hooks enforce instruction approval, source authorization, secrets, edit feedback, and completion gates; rules forbid destructive commands; launchers never bypass approvals, the sandbox, or reviewed hooks.` |
| `codex execpolicy check --rules .codex/rules/harness.rules -- git push origin x` | `"decision": "forbidden"` (codex-cli 0.172.0) |
| `claude-hooks`, `stage-progress`, `auto-harness-generator`, `generator-lane-selection`, `agent-routing`, `instruction-budget`, `instruction-change-approval` contract tests | PASS. The last five were run outside the agent sandbox because they write to the system temp folder. |
| `bash harness/scripts/check-feature-lifecycle.sh`; `git diff --check` | valid; clean |

## Remaining risk

- **Not observed in a live Codex session.** Hooks were verified by replaying the documented
  payload shape: `apply_patch` patch text in `tool_input.command`, `permission_mode`,
  `stop_hook_active`. A Codex version that sends a different shape would let edits through
  ungated. Run one interactive Codex session to confirm.
- **Project hooks need trust.** In Codex, run `/hooks` once and trust the harness hooks. Until
  then an interactive session runs without them; Codex prints a startup warning pointing to
  `/hooks`. Headless runs bypass trust only for hook sources that match HEAD.
- **No spend cap on Codex:** the wall clock is the only budget.
- **Secret reads are a guardrail, not a boundary.** `pre-shell` matches file names in the command
  text, so a command that builds the path indirectly is not caught. Codex's Beta permission
  profiles (`[permissions.<name>.filesystem]` "deny") could enforce this, but a project config
  cannot be confirmed to select them, and they cannot be combined with the user's global
  `sandbox_mode`. Not configured; `codex doctor` reports `denied-read rules 0`.
- **Interactive instruction approval is per launch:** approving another file means relaunching
  with an updated `HARNESS_APPROVED_INSTRUCTION_FILES`.
- **agy is unchanged:** `auto-harness-generator.sh` still launches agy with
  `--dangerously-skip-permissions`.
