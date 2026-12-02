#!/usr/bin/env bash
# harness/scripts/codex-harness-generator.sh
#
# Picks the next available harness task and launches OpenAI Codex CLI (codex)
# to implement it via the sliced-lane-generator workflow.
#
# Usage:
#   bash harness/scripts/codex-harness-generator.sh            # auto-pick + launch codex (interactive TUI, YOLO mode)
#   bash harness/scripts/codex-harness-generator.sh --check    # dry-run: print selected task + prompt, no mutations
#   bash harness/scripts/codex-harness-generator.sh --headless # use codex exec (non-interactive) instead of TUI
#
# Exit codes:
#   0 — task found; codex launched (or --check printed the task)
#   1 — configuration error (codex missing, lifecycle invalid, JSON parse error, etc.)
#   2 — no pending task found (safe for background scheduling; codex not launched)
#
# Background scheduling (every 2 hours via launchd):
#   sed "s|__PROJECT_ROOT__|$(pwd)|g" \
#     harness/scripts/com.mobile.harness-generator.plist.template \
#     > ~/Library/LaunchAgents/com.mobile.harness-generator.plist
#   launchctl load ~/Library/LaunchAgents/com.mobile.harness-generator.plist
#   # Edit the plist to point at codex-harness-generator.sh instead of agy-.
#
# Notes:
# - Requires python3 (ships with macOS Sonoma+) for JSON parsing.
# - Requires codex (OpenAI Codex CLI) on PATH unless --check is used.
#   Install: npm install -g @openai/codex
#   Docs:    https://developers.openai.com/codex
# - Never bypasses approvals or the sandbox: lib/codex-launch.sh runs Codex in the
#   workspace-write sandbox with .codex/hooks.json and .codex/rules/ applied; headless runs
#   are unattended (hooks deny instead of ask) and capped by $HARNESS_CODEX_MAX_SECONDS.
# - Trust the project hooks once with /hooks in an interactive Codex session.

set -euo pipefail

# --- agent configuration (read by harness-generator-common.sh) ----------------
AGENT_NAME="codex"
AGENT_BIN="codex"
AGENT_INSTALL_CMD="npm install -g @openai/codex"
AGENT_INSTALL_URL="https://developers.openai.com/codex"
# codex takes the prompt as a positional arg; codex exec = non-interactive (see lib/codex-launch.sh).
source "$(dirname "$0")/lib/codex-launch.sh"
AGENT_INTERACTIVE_CMD="$CODEX_INTERACTIVE_CMD"
AGENT_HEADLESS_CMD="$CODEX_HEADLESS_CMD"
AGENT_BG_CMD="$CODEX_BG_CMD"

source "$(dirname "$0")/harness-generator-common.sh"
