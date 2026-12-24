#!/usr/bin/env bash
# Headless Codex run for the harness launchers: codex-headless.sh "<prompt>"
#
# Nobody can answer prompts, so approvals are off (approval_policy=never) and HARNESS_UNATTENDED=1
# makes the harness hooks deny instead of ask. Codex runs project hooks only after a human trusts
# them in /hooks; an unattended run has no human, so it passes --dangerously-bypass-hook-trust,
# but only after checking that every hook source matches the committed HEAD (the reviewed
# version). A changed hook source stops the run instead of running unreviewed or unhooked.
set -euo pipefail

[ $# -ge 1 ] || { echo "usage: $0 <prompt>" >&2; exit 64; }
LIB_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$LIB_DIR/../../.." && pwd)"
SANDBOX="${HARNESS_CODEX_SANDBOX:-workspace-write}"
case "$SANDBOX" in
  read-only|workspace-write) ;;
  *) echo "FAIL: HARNESS_CODEX_SANDBOX=$SANDBOX is not allowed; use workspace-write or read-only." >&2; exit 1 ;;
esac
MAX_SECONDS="${HARNESS_CODEX_MAX_SECONDS:-7200}"
HOOK_SOURCES=(.codex/hooks.json .codex/rules harness/scripts/claude_hooks.py harness/scripts/lib/stage_progress.py
              harness/scripts/lib/harness_platform.py)
# In a project that uses the shared harness, the hooks live in its submodule: a moved or edited submodule counts too.
if [ -e "$ROOT/harness-core" ]; then
  HOOK_SOURCES=(.codex/hooks.json .codex/rules .gitmodules harness harness-core)
fi

if ! git -C "$ROOT" diff --quiet --ignore-submodules=none HEAD -- "${HOOK_SOURCES[@]}" ||
   [ -n "$(git -C "$ROOT" ls-files --others --exclude-standard -- "${HOOK_SOURCES[@]}")" ]; then
  echo "FAIL: harness hook sources differ from HEAD (${HOOK_SOURCES[*]})." >&2
  echo "      Commit the reviewed hooks, or run Codex interactively and trust them with /hooks." >&2
  exit 1
fi

exec bash "$LIB_DIR/with-timeout.sh" "$MAX_SECONDS" env HARNESS_UNATTENDED=1 \
  codex exec --sandbox "$SANDBOX" -c approval_policy=never --dangerously-bypass-hook-trust "$@"
