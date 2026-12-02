# Harness Retrospective — Stage Progress from Gate Receipts (2026-11-30)

## Incident

- **Trigger:** the `sample-tabs` workspace summary disagreed with itself and with the tracker:
  - the header said `**Status**: Planning` while the tracker row said `In Progress`;
  - the Stage Progress table marked UX Design `In Progress` while every later stage was `Complete`.
- **Observed evidence:**
  - The workflows told the agent to "update the summary to mark the stage ✅" after each stage,
    and nothing checked that it did.
  - The single lane kept stage status in `summary.md`; the sliced lane kept it in
    `summary_<slice>.md` plus a row in `summary.md`; the fix pass kept a third table in the slice
    summary.
- **Affected stages:** every stage of `harness-planning`, `single-lane-generator`,
  `sliced-lane-generator`, `harness-fix`, `bug-fixing`, and `api-contract-update`.

## Classification and root cause

`HARNESS_INSTRUCTIONS` and `HARNESS_ENVIRONMENT`: stage status was a hand-maintained copy of facts
the gates already establish. A passing gate left no record, so the copy could be forgotten or
contradict the evidence, and the two lanes stored it in different files.

## Invariant

Every lane keeps one `summary.md` per workspace. Its Stage Progress table and Status line are
generated from `evidence/stage-receipts.jsonl`. A receipt exists only when:
- a stage gate passed; or
- a wrapped command exited 0; or
- an existing evidence path was given; or
- an explicit N/A or Blocked reason was given.

A hand edit, a stage left open before a completed one, or a stage missing a platform is detected,
and a dirty session cannot stop while one remains.

## Harness change

- **Recorder:** `harness/scripts/record-stage.py` (CLI) and `harness/scripts/lib/stage_progress.py`
  (module).
  - Record: `-- <command>` (only on exit 0; exit status passed through), `--evidence`, `--na`,
    `--blocked`; scope with `--slice <ID>` or `--fix`; per `--platform`.
  - `--render` regenerates the table and Status line. The first render of a hand-written table
    imports its completed rows as `Complete (legacy)` receipts.
  - `--check [--require-complete [--through <Stage>]]` fails on hand edits, order gaps, or open
    stages; `--status` prints one line.
  - Rows come from `harness/templates/summary-profiles/`: planning + single lane, or planning +
    the sliced-lane rows once per slice in `feature_list.json`; `bug-fixing` or
    `api-contract-update` by `**Type**`; `harness-fix` rows once a fix pass records a stage.
  - A stage is `Complete` only when every platform seen in the workspace has a passing receipt
    (otherwise `Partial`).
- **Gates record themselves:** `check-stage-artifacts.sh` writes the receipt when it passes:
  - `specify`, `ux-design`, `analyze`, `implementation-plan` (as Approval), `testing`,
    `ui-verification`, the `bug-fixing` stages, `android-analysis`, and `orient` (per slice);
  - N/A when a UI stage has no UI scope;
  - a receipt that cannot be written fails the gate.
- **Fix gate:** `check-evaluation-fix-contract.sh --fix` reads `summary.md` and requires fix
  receipts through `Fix Re-verify` (the old check required all six hand-marked rows, including the
  two that run after it).
- **Hooks:** `harness/scripts/claude_hooks.py`
  - `post-edit`: exit 2 when the generated table or Status line was edited by hand; a progress
    line after editing `summary.md`, `feature_list.json`, or receipts.
  - `stop`: `record-stage.py --check` for every tracker row not `Complete` that has a
    `summary.md`.
  - `session-start`: a progress line per feature
    (`stages 10/10 · next: … · slices 2/5 passing`).
- **Templates:**
  - `summary-template.md`: generated section, `## Slice <ID>` and `## Fix Pass` sections; no
    per-slice files.
  - Profiles: `Approval` row added to `bug-fixing` and `api-contract-update`; new `harness-fix`
    and `android-to-ios-migration` profiles.
  - `implementation-plan`, `test-plan`, and `evaluator-rubric` templates reference the slice
    section.
- **Instruction files:** approved by the user on 2026-11-30 ("Approve all 16") for exactly these
  files. Each "mark the stage ✅ in `summary_{id}.md`" step became "record the stage", and slice
  evidence moved to `## Slice <ID>` in `summary.md`.
  - `.agents/workflows/harness-planning.md`
  - `.agents/workflows/single-lane-generator.md`
  - `.agents/workflows/sliced-lane-generator.md`
  - `.agents/workflows/harness-fix.md`
  - `.agents/skills/feature-orient/SKILL.md`
  - `.agents/skills/code-quality-fix/SKILL.md`
  - `.agents/skills/knowledge-capture/SKILL.md`
  - `.agents/skills/api-contract-update/SKILL.md`
  - `.agents/skills/feature-specification/SKILL.md`
  - `.agents/skills/implementation-plan/SKILL.md`
  - `.agents/skills/bug-fixing/SKILL.md`
  - `android/.agents/skills/android-implementation/SKILL.md`
  - `android/.agents/skills/android-ui-layer/SKILL.md`
  - `android/.agents/skills/android-test-review/SKILL.md`
  - `ios/.agents/skills/ios-implementation/SKILL.md`
  - `ios/.agents/skills/ios-testing/SKILL.md`
- **Workspaces migrated:**
  - `sample-tabs`: reran `specify`, `ux-design`, `analyze`, `implementation-plan`, `testing`, and
    `ui-verification` on both platforms (all passed). Implementation, Code Quality Fix, Product
    Document Update, and Install are `Complete (legacy)` from the old table's notes. Result: 10/10.
  - `onboarding-authentication`: `specify` passed on both platforms. `ux-design` fails on both
    (`missing or empty design source: UX/NotesApp.onboarding-authentication.candidate.fig`), which
    matches its "awaiting design approval" state.
- **Regression fixtures:**
  - `harness/scripts/tests/stage-progress-contract-test.sh` (new);
  - `sliced-lane-generator-artifacts-contract-test.sh`;
  - `platform/{android,ios}/project-doc-location-contract-test.sh`;
  - `platform/{android,ios}/review-lifecycle-contract-test.sh`.

## Verification

| Command | Result |
|---|---|
| `bash harness/scripts/tests/stage-progress-contract-test.sh` | `PASS: stage progress is generated from receipts for every lane, rejects hand edits and skipped stages, and gates stopping.` |
| `bash harness/scripts/tests/sliced-lane-generator-artifacts-contract-test.sh` | PASS (android, ios) |
| `bash harness/scripts/tests/platform/{android,ios}/review-lifecycle-contract-test.sh` | PASS |
| `bash harness/scripts/tests/platform/{android,ios}/project-doc-location-contract-test.sh` | PASS |
| `python3 harness/scripts/record-stage.py .scratch/2026-11-30-sample-tabs --check` | `PASS: stage progress matches receipts · stages 10/10` |
| `python3 harness/scripts/record-stage.py .scratch/2026-11-30-onboarding-authentication --check` | `PASS … stages 1/10 · next: UX Design (Pending)` |

| All `harness/scripts/tests/**` contract tests | PASS, except `platform/android/journey-registry-contract-test.sh` (below). Six tests that write to the system temp folder passed only outside the agent sandbox. |
| `check-product-docs.py`, `check-feature-lifecycle.sh`, `git diff --check` (root, android, ios) | PASS |

## Routed items (outside this change)

- **`platform/android/journey-registry-contract-test.sh` fails** inside and outside the sandbox.
  `check-journey-registry.sh --run-one` needs
  `app/build/outputs/apk/debug/output-metadata.json`, which the fixture does not create. Neither
  file was touched by this change; route as a separate harness fix.

## Remaining risk

- **Gate-less stages still depend on the agent invoking `record-stage.py`.** These are
  Implementation, Code Quality Fix, Update State, Clean Exit, and Install. Forgetting one is caught
  only once a later stage is recorded (order check) or at `--require-complete`. A final stage that
  is never recorded stays visibly `Pending`.
- **`--evidence` proves a file exists, not that it is correct.** Workflows prefer a verifying
  command where one exists.
- **Lane before planning:** a feature without `feature_list.json` shows the single-lane rows until
  its slices are planned.
- **Legacy rows:** `Complete (legacy)` rows in `sample-tabs` came from the hand-written table, not
  from a rerun.
