#!/usr/bin/env bash
# harness/scripts/claude-harness-generator.sh
#
# Picks the next available harness task and launches Claude Code (claude)
# to handle it. Task selection, mode (generate / evaluate / fix) and prompt
# building live in harness-generator-common.sh, shared with the codex and agy
# wrappers. Claude Code delegates to the subagents in .claude/agents/.
#
# Usage:
#   bash harness/scripts/claude-harness-generator.sh            # auto-pick + launch claude (interactive TUI)
#   bash harness/scripts/claude-harness-generator.sh --check    # dry-run: print selected task + prompt, no mutations
#   bash harness/scripts/claude-harness-generator.sh --headless # use claude -p (non-interactive) instead of the TUI
#
# Exit codes:
#   0 — task found; claude launched (or --check printed the task)
#   1 — configuration error (claude missing, lifecycle invalid, JSON parse error, etc.)
#   2 — no pending task found (safe for background scheduling; claude not launched)
#
# Notes:
# - Requires python3 for JSON parsing.
# - Requires claude (Claude Code) on PATH unless --check is used.
#   Docs: https://code.claude.com/docs
# - Permissions are never bypassed: .claude/settings.json (allow/deny rules) and the
#   hooks in harness/scripts/claude_hooks.py apply to every launch.
#     interactive  --permission-mode $HARNESS_CLAUDE_PERMISSION_MODE (default: auto)
#     headless     acceptEdits; anything that would prompt is denied (--permission-prompts none);
#                  HARNESS_UNATTENDED=1 makes the hooks deny instead of ask; spend capped by
#                  $HARNESS_CLAUDE_MAX_BUDGET_USD (default 25) and wall clock by
#                  $HARNESS_CLAUDE_MAX_SECONDS (default 7200; exit 142 when reached).
#   Models and effort come from .claude/agents/*.md.

set -euo pipefail

# --- agent configuration (read by harness-generator-common.sh) ----------------
AGENT_NAME="claude"
AGENT_BIN="claude"
AGENT_INSTALL_CMD="curl -fsSL https://claude.ai/install.sh | bash"
AGENT_INSTALL_URL="https://code.claude.com/docs"
CLAUDE_PERMISSION_MODE="${HARNESS_CLAUDE_PERMISSION_MODE:-auto}"
CLAUDE_MAX_BUDGET_USD="${HARNESS_CLAUDE_MAX_BUDGET_USD:-25}"
CLAUDE_MAX_SECONDS="${HARNESS_CLAUDE_MAX_SECONDS:-7200}"
case "$CLAUDE_PERMISSION_MODE" in
  bypassPermissions) echo "FAIL: HARNESS_CLAUDE_PERMISSION_MODE=bypassPermissions is not allowed; it skips the harness gates." >&2; exit 1 ;;
esac
WITH_TIMEOUT="$(cd "$(dirname "$0")" && pwd)/lib/with-timeout.sh"
# claude "<prompt>" = interactive TUI seeded with the prompt; claude -p = non-interactive.
AGENT_INTERACTIVE_CMD="claude --permission-mode $CLAUDE_PERMISSION_MODE"
AGENT_HEADLESS_CMD="bash $WITH_TIMEOUT $CLAUDE_MAX_SECONDS env HARNESS_UNATTENDED=1 claude --permission-mode acceptEdits --permission-prompts none --max-budget-usd $CLAUDE_MAX_BUDGET_USD -p"
AGENT_BG_CMD="claude --permission-mode $CLAUDE_PERMISSION_MODE"

source "$(dirname "$0")/harness-generator-common.sh"
