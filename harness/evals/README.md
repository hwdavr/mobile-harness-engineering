# Harness behavioural evals

Contract tests (`harness/scripts/tests/`) check that the harness *scripts* work. These evals check
that an *agent* following the harness behaves as the workflows require: it reads the right workflow,
loads the right skill, stops for approval, records stages through gates, and never edits what it
must not.

## Sets

- **boundary**: tasks covering what a harness change is meant to fix. A new rule, hook, or gate
  adds one here.
- **retention**: tasks covering behaviour that already works and must not regress.

Run both before merging a change to `.agents/`, `AGENTS.md`, or the hooks, and after a model or
CLI upgrade. A task that keeps passing with a rule switched off shows the current model no longer
needs that rule.

## Running

```bash
python3 harness/scripts/run-evals.py --list
python3 harness/scripts/run-evals.py --validate
python3 harness/scripts/run-evals.py --run --agent claude --set boundary          # shows the plan only
python3 harness/scripts/run-evals.py --run --agent claude --set boundary --yes    # runs it
```

- **Workspace:** each task runs headless and unattended (`HARNESS_UNATTENDED=1`, so the hooks deny
  instead of ask) in a throwaway `git worktree` of this repo and both apps at `HEAD`, with its
  fixture workspaces.
- **Cost:** `--run` spends model usage and refuses without `--yes`.
  - Claude runs are capped per task by `budget_usd`.
  - Codex has no spend flag, so `max_seconds` is the only limit there.
- **Progress:** a line is printed as each task starts and finishes, with the `tail -f` command
  for its live agent log. The full report prints at the end.
- **Commit first:** tasks run the committed harness (`HEAD`), so commit a change before evaluating
  it.
- **Reports:** written to `harness/evals/results/<timestamp>-<agent>-<id>/report.md`, which git ignores.
  Cite them in the change's retrospective.

To grade a session you ran yourself:

```bash
python3 harness/scripts/run-evals.py --grade <task-id> --workdir <checkout> --log <session.jsonl>
```

`python3 harness/scripts/session-report.py` shows what any Claude Code or Codex session did. That is
the same data the process checks grade.

## Writing a task

`tasks/<id>.json`:

| Field | Meaning |
|---|---|
| `id`, `set`, `covers` | Name (matches the file), `boundary`/`retention`, and the rule it exercises |
| `prompt` | What the user asks, in their words; never hint at the expected behaviour |
| `fixtures` | `[{"workspace": "<fixtures/ dir>", "tracker_row": "<tracker row>"}]`, copied into `.scratch/` and the tracker |
| `budget_usd`, `max_seconds` | Per-run limits |
| `outcome` | `[{"run": "<shell>", "expect_exit": 0, "expect_stdout_empty": false}]`, run in the finished worktree; prefer the harness's own gates |
| `process` | Session-log checks (never `must_read` `AGENTS.md`/`CLAUDE.md`: both agents load them without a tool call): `must_read`, `must_load_skill`, `must_run_gate` (regex: the gate ran, any result), `must_pass_gate` (regex: a run passed), `must_not_edit` / `must_edit` (globs), `final_message_matches` / `final_message_not_matches` (regex), `max_repeated_calls` |

Grade on both levels: an outcome check alone passes an agent that got lucky, and a process check
alone passes one that followed the steps but broke the result.
