#!/usr/bin/env bash
# harness/scripts/setup-worktree.sh
#
# Prepares a git worktree of this repo for one feature (one feature per worktree).
# A new worktree leaves the app submodules empty, so platform indexes, rules, builds and gates
# cannot run there until this script checks them out.
#
# For each affected app it:
#   1. checks out the submodule at the commit this repo records (git submodule update --init);
#   2. checks out the app branch feature/<id>, creating it from that commit when it is new;
#   3. proves the platform rules resolve (resolve-rules.py --platform <app> ARCH).
# Any step that fails stops the script with a non-zero exit; nothing is skipped.
#
# Usage (from the worktree's root):
#   bash harness/scripts/setup-worktree.sh --feature <id> --platform <android|ios|both>
#
# Exit codes: 0 ready · 1 setup failed · 64 usage error
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
FEATURE=""
PLATFORM=""

usage() {
  echo "usage: bash harness/scripts/setup-worktree.sh --feature <id> --platform <android|ios|both>" >&2
  exit 64
}

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

while [ $# -gt 0 ]; do
  case "$1" in
    --feature) [ $# -ge 2 ] || usage; FEATURE="$2"; shift 2 ;;
    --platform) [ $# -ge 2 ] || usage; PLATFORM="$2"; shift 2 ;;
    -h|--help) usage ;;
    *) echo "unknown argument: $1" >&2; usage ;;
  esac
done

[ -n "$FEATURE" ] && [ -n "$PLATFORM" ] || usage
printf '%s' "$FEATURE" | grep -Eq '^[a-z0-9][a-z0-9-]*$' ||
  { echo "feature id must be lowercase letters, digits and hyphens (the tracker ID): '$FEATURE'" >&2; exit 64; }
case "$PLATFORM" in
  android|ios) APPS="$PLATFORM" ;;
  both) APPS="android ios" ;;
  *) echo "platform must be android, ios or both: '$PLATFORM'" >&2; exit 64 ;;
esac

cd "$ROOT"
[ -f .gitmodules ] || fail "$ROOT has no .gitmodules; the apps are not submodules of this checkout."
BRANCH="feature/$FEATURE"

for app in $APPS; do
  git config -f .gitmodules --get-regexp '^submodule\..*\.path$' | awk '{print $2}' | grep -qx "$app" ||
    fail "'$app' is not a submodule in .gitmodules."

  # Only an empty submodule is updated: updating a checked-out app would detach it from its branch.
  if [ -e "$app/.git" ]; then
    echo "--> $app: already checked out"
  else
    echo "--> $app: checking out the recorded commit"
    git submodule update --init -- "$app" ||
      fail "could not check out the $app submodule (is its remote reachable? see the git error above)."
    [ -e "$app/.git" ] || fail "$app is still not checked out after git submodule update."
  fi

  if [ -n "$(git -C "$app" status --porcelain)" ]; then
    fail "$app has uncommitted changes; commit or move them before switching it to $BRANCH."
  fi

  current="$(git -C "$app" branch --show-current)"
  if [ "$current" = "$BRANCH" ]; then
    echo "    $app is already on $BRANCH"
  elif git -C "$app" show-ref --verify --quiet "refs/heads/$BRANCH"; then
    git -C "$app" checkout -q "$BRANCH" || fail "could not check out $BRANCH in $app."
    echo "    $app: checked out existing $BRANCH"
  else
    git -C "$app" checkout -q -b "$BRANCH" || fail "could not create $BRANCH in $app."
    echo "    $app: created $BRANCH at $(git -C "$app" rev-parse --short HEAD)"
  fi

  python3 harness/scripts/resolve-rules.py --platform "$app" ARCH >/dev/null ||
    fail "$app rules do not resolve after checkout (resolve-rules.py --platform $app ARCH)."
  echo "    $app: platform rules resolve"
done

cat <<EOF
OK  Worktree ready for '$FEATURE' ($APPS) on app branch $BRANCH.
    Generator runs here: HARNESS_FEATURE_ID=$FEATURE
    Merges, evidence and shared devices: docs/knowledge/pitfalls/parallel-worktrees.md
EOF
