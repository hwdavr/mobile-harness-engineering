# shellcheck shell=bash
# Codex launch commands shared by codex-harness-generator.sh and auto-harness-generator.sh.
# Sourced; sets CODEX_INTERACTIVE_CMD, CODEX_HEADLESS_CMD, CODEX_BG_CMD.
#
# Never bypasses approvals or the sandbox. .codex/hooks.json and .codex/rules/ apply:
#   interactive  --sandbox $HARNESS_CODEX_SANDBOX (default workspace-write), approval on request,
#                answered by the user (approvals_reviewer=user overrides an auto reviewer)
#   headless     lib/codex-headless.sh: approval_policy=never, HARNESS_UNATTENDED=1 (hooks deny
#                instead of ask), wall clock $HARNESS_CODEX_MAX_SECONDS (default 7200; exit 142);
#                refuses to run when the hook sources differ from HEAD
# Codex has no spend cap flag; the wall clock is the only budget.

CODEX_SANDBOX="${HARNESS_CODEX_SANDBOX:-workspace-write}"
case "$CODEX_SANDBOX" in
  read-only|workspace-write) ;;
  *) echo "FAIL: HARNESS_CODEX_SANDBOX=$CODEX_SANDBOX is not allowed; use workspace-write or read-only." >&2; exit 1 ;;
esac
CODEX_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CODEX_INTERACTIVE_CMD="codex --sandbox $CODEX_SANDBOX --ask-for-approval on-request -c approvals_reviewer=user"
CODEX_HEADLESS_CMD="bash $CODEX_LIB_DIR/codex-headless.sh"
CODEX_BG_CMD="$CODEX_INTERACTIVE_CMD"
