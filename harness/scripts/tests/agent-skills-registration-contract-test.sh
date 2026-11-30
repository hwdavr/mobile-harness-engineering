#!/usr/bin/env bash
# Contract test for skill registration (harness/scripts/sync-agent-skills.py) and the app CLAUDE.md files.
# Invariant: every skill in .agents/skills and <app>/.agents/skills is reachable through Claude Code's
# Skill tool (.claude/skills links, no stale or broken ones), each skill's `name:` matches its folder,
# and each app imports its AGENTS.md through CLAUDE.md. Fix a failure with
# `python3 harness/scripts/sync-agent-skills.py`.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
fail() { echo "FAIL: $1" >&2; exit 1; }

python3 "$PROJECT_ROOT/harness/scripts/sync-agent-skills.py" --check >/dev/null ||
  fail "skill links are out of date: run python3 harness/scripts/sync-agent-skills.py"

for skill in "$PROJECT_ROOT"/.claude/skills/*; do
  [ -f "$skill/SKILL.md" ] || fail "$(basename "$skill") does not resolve to a SKILL.md"
  name=$(sed -n 's/^name:[[:space:]]*//p' "$skill/SKILL.md" | head -n 1)
  [ "$name" = "$(basename "$skill")" ] || fail "skill folder $(basename "$skill") declares name '$name'"
done

for app in android ios; do
  [ -d "$PROJECT_ROOT/$app/.agents/skills" ] || fail "$app is not checked out: its skills cannot be verified (not a pass)"
  grep -qx '@AGENTS.md' "$PROJECT_ROOT/$app/CLAUDE.md" 2>/dev/null || fail "$app/CLAUDE.md must import @AGENTS.md"
done

echo "PASS: every common and app skill is registered with Claude Code, names match folders, and each app imports its AGENTS.md."
