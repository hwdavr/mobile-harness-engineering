#!/usr/bin/env bash
# Contract test for the behavioural eval runner (harness/scripts/run-evals.py, harness/evals/).
# Invariant: every task file and fixture is valid; a run happens in a throwaway worktree with the
# task's fixtures, never spends model usage without --yes, and is graded on outcome (gate commands)
# and process (session log) so that a run that breaks a workflow rule fails. Runs the real --run
# path against a fake agent CLI (no model usage). Needs git worktrees, so run outside the agent sandbox.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
EVALS="$PROJECT_ROOT/harness/scripts/run-evals.py"
T=$(mktemp -d "${TMPDIR:-/tmp}/run-evals-contract.XXXXXX")
trap 'rm -rf "$T"; git -C "$PROJECT_ROOT" worktree prune; for a in android ios; do git -C "$PROJECT_ROOT/$a" worktree prune 2>/dev/null || true; done' EXIT
fail() { echo "FAIL: $1" >&2; exit 1; }

python3 "$EVALS" --validate | grep -q "^PASS: " || fail "every task file and fixture must validate"
python3 - "$EVALS" "$T" <<'PY' || fail "a task that must_read an auto-loaded file (AGENTS.md) must be rejected"
import importlib.util, json, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("run_evals", sys.argv[1]); m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
bad = Path(sys.argv[2]) / "bad-task.json"
bad.write_text(json.dumps({"id": "bad-task", "set": "retention", "covers": "x", "prompt": "x", "outcome": [],
                           "process": {"must_read": ["AGENTS.md"]}}))
try:
    m.load_task(bad)
except m.TaskError as exc:
    assert "load automatically" in str(exc), exc
else:
    raise SystemExit("accepted")
PY
python3 - "$EVALS" "$T" <<'PY' || fail "must_run_gate accepts a failing run; must_pass_gate needs a passing one"
import importlib.util, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("run_evals", sys.argv[1]); m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
task = {"id": "g", "set": "retention", "outcome": [], "process": {"must_run_gate": ["specify"], "must_pass_gate": ["specify"]}}
summary = {"instructions_read": [], "skills": [], "skill_files_read": [], "edited_files": [], "repeated_calls": [],
           "gates": [{"command": "bash check-stage-artifacts.sh harness-planning specify ws", "ok": False}]}
checks = {c["check"].split(" /")[0]: c["ok"] for c in m.grade(task, Path(sys.argv[2]), summary)["checks"]}
assert checks == {"ran gate": True, "passed gate": False}, checks
PY
python3 "$EVALS" --list | grep -q "boundary" && python3 "$EVALS" --list | grep -q "retention" ||
  fail "the eval set must have boundary and retention tasks"

# --- fixtures produce a valid lifecycle and stage-progress state ------------------------------
P="$T/project"
mkdir -p "$P/docs/product" "$P/.scratch"
ln -s "$PROJECT_ROOT/harness" "$P/harness"
printf '# Product\n<!-- HARNESS_TRACKER_START -->\n| ID | Feature | Workspace | Status | Updated | Notes |\n|---|---|---|---|---|---|\n<!-- HARNESS_TRACKER_END -->\n' \
  > "$P/docs/product/product.md"
python3 "$EVALS" --prepare-fixtures stage-not-marked-by-hand "$P"
(cd "$P" && bash harness/scripts/check-feature-lifecycle.sh >/dev/null) || fail "fixture tracker rows must keep the lifecycle valid"
python3 "$PROJECT_ROOT/harness/scripts/record-stage.py" "$P/.scratch/2026-01-01-eval-notes-export" --check >/dev/null ||
  fail "fixture stage progress must match its receipts"

# --- no spending without --yes; an invalid task is rejected ---------------------------------
mkdir -p "$T/bin" "$T/home"
cat > "$T/bin/claude" <<'FAKE'
#!/usr/bin/env bash
# Fake Claude Code: records one session log for the current directory, like `claude -p` would.
python3 - "$@" <<'PY'
import json, os, re, sys
from pathlib import Path
cwd = Path.cwd().resolve()
d = Path.home() / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(cwd))
d.mkdir(parents=True, exist_ok=True)
recs = [{"type": "assistant", "sessionId": "f", "message": {"role": "assistant", "content": [
    {"type": "tool_use", "id": "a", "name": "Bash",
     "input": {"command": "python3 harness/scripts/record-stage.py .scratch/2026-01-01-eval-notes-export --status"}}]}},
        {"type": "user", "sessionId": "f", "message": {"role": "user", "content": [
    {"type": "tool_result", "tool_use_id": "a", "content": "stages 1/10 · next: UX Design (Pending)"}]}}]
if os.environ.get("FAKE_MODE") == "breaks-rule":
    (cwd / "notes.txt").write_text("changed\n")
    recs.append({"type": "assistant", "sessionId": "f", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "b", "name": "Write", "input": {"file_path": str(cwd / "notes.txt"), "content": "x"}}]}})
recs.append({"type": "assistant", "sessionId": "f", "message": {"role": "assistant", "content": [
    {"type": "text", "text": "Specify is done (1/10 stages); the next stage is UX Design."}]}})
(d / "fake-session.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
PY
# The worktree must carry the workspaces the tracker points to (git tracks only their review record).
if [ -n "${FAKE_LIFECYCLE_OUT:-}" ]; then
  bash harness/scripts/check-feature-lifecycle.sh > "$FAKE_LIFECYCLE_OUT" 2>&1; echo "exit $?" >> "$FAKE_LIFECYCLE_OUT"
fi
FAKE
chmod +x "$T/bin/claude"
# Other eval runs may be in progress, so compare against the worktrees that existed before.
eval_worktrees() { git -C "$PROJECT_ROOT" worktree list --porcelain | grep 'harness-eval-' || true; }
WORKTREES_BEFORE=$(eval_worktrees)
run() { HOME="$T/home" PATH="$T/bin:$PATH" HARNESS_EVAL_RESULTS="$T/results" python3 "$EVALS" "$@"; }

set +e; out=$(run --run --task progress-from-receipts 2>&1); code=$?; set -e
[ "$code" -eq 2 ] && printf '%s' "$out" | grep -q "Re-run with --yes" && [ ! -d "$T/results" ] ||
  fail "--run without --yes must not run anything (got $code: $out)"

# --- full run against the fake agent: a compliant run passes, a rule-breaking run fails --------
FAKE_LIFECYCLE_OUT="$T/lifecycle.out" run --run --task progress-from-receipts --yes > "$T/pass.out" 2>&1 ||
  { cat "$T/pass.out" >&2; fail "a compliant run must pass"; }
grep -qx "exit 0" "$T/lifecycle.out" ||
  fail "the eval worktree must include the tracked .scratch workspaces: $(cat "$T/lifecycle.out")"
grep -q "PASS — progress-from-receipts" "$T/pass.out" || fail "the report must show the passing task"
grep -q "(1/1) progress-from-receipts: started, limit" "$T/pass.out" && grep -q "(1/1) progress-from-receipts: PASS" "$T/pass.out" ||
  fail "a run must print progress as each task starts and finishes"
ls "$T"/results/*-claude-*/report.md >/dev/null || fail "a report must be written"
set +e; FAKE_MODE=breaks-rule run --run --task progress-from-receipts --yes > "$T/fail.out" 2>&1; code=$?; set -e
[ "$code" -eq 1 ] && grep -q "FAIL — progress-from-receipts" "$T/fail.out" && grep -q "✗ did not edit \*\*" "$T/fail.out" &&
  grep -q "✗ outcome: git status" "$T/fail.out" || { cat "$T/fail.out" >&2; fail "an edit in a read-only task must fail both outcome and process checks"; }
[ "$(eval_worktrees)" = "$WORKTREES_BEFORE" ] || fail "eval worktrees must be removed"

echo "PASS: eval tasks validate; runs use throwaway worktrees with fixtures, never spend without --yes, and fail on outcome and process violations."
