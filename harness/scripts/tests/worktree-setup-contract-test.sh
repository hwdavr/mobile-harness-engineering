#!/usr/bin/env bash
# Contract test for one feature per worktree (harness/scripts/setup-worktree.sh and the
# session-start "App checkouts" line in harness/scripts/claude_hooks.py).
# Invariant: a worktree whose app submodule is not checked out says so at session start, and
# setup-worktree.sh either leaves the app on feature/<id> with resolvable rules or fails loudly.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
T=$(mktemp -d "${TMPDIR:-/tmp}/worktree-setup-contract.XXXXXX")
trap 'rm -rf "$T"' EXIT
fail() { echo "FAIL: $1" >&2; exit 1; }

# Local file:// submodules are refused by default (git >= 2.38.1); allow them for this fixture only.
export GIT_CONFIG_COUNT=3 GIT_CONFIG_KEY_0=protocol.file.allow GIT_CONFIG_VALUE_0=always
export GIT_CONFIG_KEY_1=user.email GIT_CONFIG_VALUE_1=t@t GIT_CONFIG_KEY_2=user.name GIT_CONFIG_VALUE_2=t
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1

# App repos carry their real platform rules so resolve-rules.py can prove them.
for app in android ios; do
  mkdir -p "$T/src/$app/.agents"
  cp -R "$PROJECT_ROOT/$app/.agents/." "$T/src/$app/.agents/"   # `/.`: these may be links into harness-core
  git -C "$T/src/$app" init -q -b main
  git -C "$T/src/$app" add -A
  git -C "$T/src/$app" commit -qm "$app app"
done

# Superproject: the common harness with both apps as submodules.
S="$T/super"
mkdir -p "$S/.agents" "$S/docs/product" "$S/harness"
cp -R "$PROJECT_ROOT/harness/." "$S/harness/"
rm -rf "$S/harness/scripts/__pycache__" "$S/harness/scripts/lib/__pycache__"
cp "$PROJECT_ROOT/.agents/project-rules.yml" "$S/.agents/"
cp -R "$PROJECT_ROOT/.agents/rules" "$S/.agents/rules"
printf '# Product\n<!-- HARNESS_TRACKER_START -->\n| ID | Feature | Workspace | Status | Updated | Notes |\n|---|---|---|---|---|---|\n<!-- HARNESS_TRACKER_END -->\n' \
  > "$S/docs/product/product.md"
git -C "$S" init -q -b main
git -C "$S" submodule add -q "$T/src/android" android
git -C "$S" submodule add -q "$T/src/ios" ios
git -C "$S" add -A
git -C "$S" commit -qm init

# A new worktree leaves both submodules empty.
W="$T/wt"
git -C "$S" worktree add -q "$W" -b feature-a
[ ! -e "$W/android/.git" ] || fail "fixture: a fresh worktree should not have android checked out"

status() { printf '{}' | CLAUDE_PROJECT_DIR="$1" python3 "$1/harness/scripts/claude_hooks.py" session-start; }
status "$W" | grep -q "App checkouts: android NOT CHECKED OUT · ios NOT CHECKED OUT" ||
  fail "session start must report empty app submodules"
status "$W" | grep -q "setup-worktree.sh --feature <id> --platform both" ||
  fail "session start must name the setup command"

# Usage errors are refused before anything changes.
set +e
bash "$W/harness/scripts/setup-worktree.sh" --feature a --platform web >/dev/null 2>&1; code=$?
[ "$code" -eq 64 ] || fail "an unknown platform must be a usage error (got $code)"
bash "$W/harness/scripts/setup-worktree.sh" --feature "Bad_ID" --platform ios >/dev/null 2>&1; code=$?
[ "$code" -eq 64 ] || fail "a non-tracker feature id must be a usage error (got $code)"
set -e

# One app: only it is checked out, on a new feature branch, with resolvable rules.
bash "$W/harness/scripts/setup-worktree.sh" --feature feature-a --platform ios > "$T/out" 2>&1 ||
  { cat "$T/out"; fail "setup must succeed for ios"; }
[ "$(git -C "$W/ios" branch --show-current)" = "feature/feature-a" ] || fail "ios must be on feature/feature-a"
[ ! -e "$W/android/.git" ] || fail "setup for ios must not check out android"
status "$W" | grep -q "App checkouts: android NOT CHECKED OUT · ios ok" ||
  fail "session start must report a partly set-up worktree"
status "$W" | grep -q -- "--platform android" || fail "session start must name the missing app only"

# Both apps; re-running is idempotent and keeps the existing branch.
git -C "$W/ios" commit -q --allow-empty -m "work on feature-a"
head_before="$(git -C "$W/ios" rev-parse HEAD)"
bash "$W/harness/scripts/setup-worktree.sh" --feature feature-a --platform both > "$T/out" 2>&1 ||
  { cat "$T/out"; fail "setup must succeed for both apps"; }
grep -q "ios is already on feature/feature-a" "$T/out" || { cat "$T/out"; fail "re-running must keep the current branch"; }
[ "$(git -C "$W/ios" rev-parse HEAD)" = "$head_before" ] || fail "re-running must not move the app branch"
[ "$(git -C "$W/android" branch --show-current)" = "feature/feature-a" ] || fail "android must be on feature/feature-a"
status "$W" | grep -q "App checkouts: android ok · ios ok" || fail "session start must report both apps ready"
status "$W" | grep -q "setup-worktree.sh" && fail "a ready worktree must not ask for setup"

# Uncommitted app changes are never carried across a branch switch.
printf 'x\n' > "$W/ios/dirty.txt"
set +e
bash "$W/harness/scripts/setup-worktree.sh" --feature feature-b --platform ios > "$T/out" 2>&1; code=$?
set -e
[ "$code" -eq 1 ] && grep -q "uncommitted changes" "$T/out" || fail "a dirty app must stop setup (got $code)"
[ "$(git -C "$W/ios" branch --show-current)" = "feature/feature-a" ] || fail "a refused setup must leave the branch alone"
rm "$W/ios/dirty.txt"

# An unreachable app remote fails loudly; it is never reported ready.
W2="$T/wt2"
git -C "$S" worktree add -q "$W2" -b feature-c
git -C "$W2" config submodule.android.url "$T/missing-remote"
rm -rf "$S/.git/modules/android"
set +e
bash "$W2/harness/scripts/setup-worktree.sh" --feature feature-c --platform android > "$T/out" 2>&1; code=$?
set -e
[ "$code" -eq 1 ] && grep -q "could not check out the android submodule" "$T/out" ||
  { cat "$T/out"; fail "an unreachable submodule remote must fail setup (got $code)"; }
grep -q "^OK" "$T/out" && fail "a failed setup must not print OK"

echo "PASS: worktree setup (empty submodules surfaced at session start; per-app feature branch with resolvable rules; idempotent; dirty app and unreachable remote fail loudly)."
