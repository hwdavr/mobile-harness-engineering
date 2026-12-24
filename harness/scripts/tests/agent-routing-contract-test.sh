#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
WORKFLOW_DIR="$PROJECT_ROOT/.agents/workflows"

fail_test() {
  echo "FAIL: $1" >&2
  return 1
}

check_routing_contract() {
  local root="$1"
  local workflow_dir="$root/.agents/workflows"
  local workflow role
  # bug-fixing is intentionally absent: it is a skill and prescribes no delegated roles.
  local -a workflows=(
    feature-acceptance.md
    harness-planning.md
    harness-evaluation.md
    harness-fix.md
    sliced-lane-generator.md
  )
  local required_roles
  local contract="$root/.agents/agents/delegation.md"
  local contract_link='Delegate one fresh subagent per stage and follow [delegation](../agents/delegation.md).'
  # delegation.md wraps its prose, so each rule is matched by single-line fragments.
  local -a stage_contract=('block the stage and report it; never' 'silently substitute.' 'Record requested and actual models in stage evidence when available.')
  local -a evaluator_contract=('The evaluator is fresh and independent: it neither implemented nor tested the change.' 'independent review stays pending.')
  local fragment

  [ -f "$root/AGENTS.md" ] || { fail_test "missing root AGENTS.md"; return 1; }
  [ -f "$contract" ] || { fail_test "missing .agents/agents/delegation.md"; return 1; }
  for fragment in "${stage_contract[@]}"; do
    rg -Fq -- "$fragment" "$contract" \
      || { fail_test "delegation.md is missing the per-stage fail-closed and model-evidence contract"; return 1; }
  done
  for fragment in "${evaluator_contract[@]}"; do
    rg -Fq -- "$fragment" "$contract" \
      || { fail_test "delegation.md is missing the fresh independent evaluator requirement"; return 1; }
  done
  [ ! -e "$workflow_dir/agent-routing.md" ] \
    || { fail_test "obsolete .agents/workflows/agent-routing.md must not exist"; return 1; }

  for workflow in "${workflows[@]}"; do
    [ -f "$workflow_dir/$workflow" ] || { fail_test "missing workflow: $workflow"; return 1; }
    case "$workflow" in
      harness-planning.md)
        required_roles='planner designer' ;;
      feature-acceptance.md)
        required_roles='planner tester' ;;
      harness-evaluation.md)
        required_roles='evaluator' ;;
      sliced-lane-generator.md)
        required_roles='implementer tester evaluator' ;;
      harness-fix.md)
        # Definition-of-done workflow like standard-change: one implementer, no per-stage delegation.
        required_roles='implementer' ;;
    esac
    for role in $required_roles; do
      rg -Fq "\`$role\`" "$workflow_dir/$workflow" \
        || { fail_test "$workflow is missing its direct \`$role\` agent reference"; return 1; }
    done
    rg -Fq 'agent-routing.md' "$workflow_dir/$workflow" \
      && { fail_test "$workflow still depends on agent-routing.md"; return 1; }
    if [ "$workflow" = harness-fix.md ]; then
      rg -Fq "$contract_link" "$workflow_dir/$workflow" \
        && { fail_test "$workflow has no stages and must not require per-stage delegation"; return 1; }
    elif [ "$workflow" = sliced-lane-generator.md ]; then
      # The sliced lane runs every stage in the orchestrator and delegates only parts of the build,
      # so it links the contract without the one-subagent-per-stage sentence.
      rg -Fq 'follows [delegation](../agents/delegation.md) when it does' "$workflow_dir/$workflow" \
        || { fail_test "$workflow does not link the delegation contract"; return 1; }
    else
      rg -Fq "$contract_link" "$workflow_dir/$workflow" \
        || { fail_test "$workflow does not link the delegation contract"; return 1; }
    fi
    rg -Fq 'If required delegation' "$workflow_dir/$workflow" \
      && { fail_test "$workflow restates the delegation contract instead of linking it"; return 1; }
  done

  rg -Fq 'Claude Code: `.claude/agents/`; other clients use equivalent roles from `.agents/agents/`.' "$root/AGENTS.md" \
    || { fail_test "AGENTS.md is missing the portable agent-profile pointer"; return 1; }
}

check_routing_contract "$PROJECT_ROOT"

fixture_dir="$(mktemp -d "${TMPDIR:-/tmp}/agent-routing.XXXXXX")"
trap 'rm -rf "$fixture_dir"' EXIT
mkdir -p "$fixture_dir/.agents/workflows" "$fixture_dir/.agents/agents"
cp "$PROJECT_ROOT/AGENTS.md" "$fixture_dir/AGENTS.md"
cp "$PROJECT_ROOT/.agents/agents/delegation.md" "$fixture_dir/.agents/agents/"
for workflow in feature-acceptance.md \
  harness-evaluation.md harness-fix.md harness-planning.md \
  sliced-lane-generator.md; do
  cp "$WORKFLOW_DIR/$workflow" "$fixture_dir/.agents/workflows/"
done

# Negative fixture: a missing directly named role must fail.
python3 - "$fixture_dir/.agents/workflows/harness-evaluation.md" <<'PY'
from pathlib import Path
import sys
path = Path(sys.argv[1])
text = path.read_text().replace('`evaluator`', 'evaluator', 1)
path.write_text(text)
PY
if check_routing_contract "$fixture_dir" >"$fixture_dir/missing-role.log" 2>&1; then
  fail_test "negative fixture accepted a workflow with its named role removed"
fi
rg -Fq 'harness-evaluation.md is missing its direct `evaluator` agent reference' "$fixture_dir/missing-role.log" \
  || { cat "$fixture_dir/missing-role.log" >&2; fail_test "missing-role fixture failed for an unintended reason"; }

# Negative fixture: a workflow that does not link the delegation contract must fail.
cp "$WORKFLOW_DIR/harness-evaluation.md" "$fixture_dir/.agents/workflows/harness-evaluation.md"
python3 - "$fixture_dir/.agents/workflows/harness-evaluation.md" <<'PY'
from pathlib import Path
import sys
path = Path(sys.argv[1])
text = path.read_text().replace(
    'Delegate one fresh subagent per stage and follow [delegation](../agents/delegation.md).',
    'Delegate as convenient.', 1,
)
path.write_text(text)
PY
if check_routing_contract "$fixture_dir" >"$fixture_dir/link.log" 2>&1; then
  fail_test "negative fixture accepted a workflow without the delegation contract link"
fi
rg -Fq 'harness-evaluation.md does not link the delegation contract' "$fixture_dir/link.log" \
  || { cat "$fixture_dir/link.log" >&2; fail_test "link fixture failed for an unintended reason"; }
cp "$WORKFLOW_DIR/harness-evaluation.md" "$fixture_dir/.agents/workflows/harness-evaluation.md"

# Negative fixture: a contract without blocked-on-unavailable behavior must fail.
cp "$PROJECT_ROOT/.agents/agents/delegation.md" "$fixture_dir/.agents/agents/delegation.md"
python3 - "$fixture_dir/.agents/agents/delegation.md" <<'PY'
from pathlib import Path
import sys
path = Path(sys.argv[1])
text = path.read_text().replace('block the stage and report it; never', 'continue anyway; never', 1)
path.write_text(text)
PY
if check_routing_contract "$fixture_dir" >"$fixture_dir/fail-closed.log" 2>&1; then
  fail_test "negative fixture accepted a contract without fail-closed delegation"
fi
rg -Fq 'delegation.md is missing the per-stage fail-closed and model-evidence contract' "$fixture_dir/fail-closed.log" \
  || { cat "$fixture_dir/fail-closed.log" >&2; fail_test "fail-closed fixture failed for an unintended reason"; }

# Negative fixture: the contract must require a fresh independent evaluator.
cp "$PROJECT_ROOT/.agents/agents/delegation.md" "$fixture_dir/.agents/agents/delegation.md"
python3 - "$fixture_dir/.agents/agents/delegation.md" <<'PY'
from pathlib import Path
import sys
path = Path(sys.argv[1])
text = path.read_text().replace('The evaluator is fresh and independent:', 'The evaluator reviews the change:', 1)
path.write_text(text)
PY
if check_routing_contract "$fixture_dir" >"$fixture_dir/independence.log" 2>&1; then
  fail_test "negative fixture accepted a contract without independent evaluation"
fi
rg -Fq 'delegation.md is missing the fresh independent evaluator requirement' "$fixture_dir/independence.log" \
  || { cat "$fixture_dir/independence.log" >&2; fail_test "independence fixture failed for an unintended reason"; }

echo "PASS: six workflows directly name required roles and link the one delegation contract, which enforces fail-closed, model-evidence, and independent-evaluation rules."
