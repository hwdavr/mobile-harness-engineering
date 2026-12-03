# Harness retrospective: the harness runs the fixed stage gates

Date: 2026-12-03

## Incident

- **Trigger:** the user asked whether stages that only run fixed commands could be run by hooks to save tokens.
- **Evidence from the session logs** (all Claude and Codex sessions for this project):
  - quality-check commands (`ktlintCheck`, `detekt`, `lintDebug`, `swiftlint`, `check-*-rules`) were run in 210 agent calls across 36 sessions, re-sending about 61M context tokens (290k per call on average). Only 8 failed.
  - Verify Baseline in `.scratch/2026-11-30-onboarding-authentication/evidence/stage-receipts.jsonl`:
    - slice US-1 caught real pre-existing violations ("check-full-source-rules.sh exit 1 on unmodified tree: Compose …");
    - slice US-2 re-ran the build and unit tests on the code US-1 had just finished, which had already passed Test and Code Quality Fix.
- **Affected stages:** Code Quality Fix (single lane, sliced lane, bug-fixing, api-contract-update) and Verify Baseline (sliced lane).

## Classification and root cause

`HARNESS_ENVIRONMENT`. Both stages are fixed commands with a pass/fail result, but the workflows had the agent run them, read the output and record the stage, each call re-sending the whole context. Receipts stored only the app's commit, so nothing could tell that the source a baseline would check had already been proven green (uncommitted edits do not change the commit).

## Invariant

Code Quality Fix and Verify Baseline are recorded complete only after every gate command exits 0 on the current app source, or, for Verify Baseline only, when the app source is byte-identical to the source a complete Test and Code Quality Fix already proved.
- A gate runs only when the stage before it is recorded, and never twice on unchanged source.
- A failing, missing or timed-out command is never a pass.

## Harness change

| File | Change |
|---|---|
| `harness/scripts/lib/stage_progress.py` | `source_fingerprint(app)`: SHA-256 over the app's tracked and untracked, not ignored, files (about 0.05 s for each app). Every per-platform receipt now stores it as `source_sha256`. |
| `harness/scripts/lib/stage_gates.py` (new) | The gate commands, the trigger rule (`due`), baseline reuse (`reusable_baseline`), and `run_gate`, which logs to `<workspace>/evidence/stage-gates/` and records the receipt. |
| `harness/scripts/run-stage-gate.py` (new) | One-call CLI: `--stage "Code Quality Fix"\|"Verify Baseline" --platform … [--slice …]`, or `--due`. |
| `harness/scripts/claude_hooks.py` | New `post-shell` event. After a command that records a stage (`record-stage.py`, `check-stage-artifacts.sh`), it runs the gates that are due. A pass adds one line of context. A failure exits 2 and gives the agent the findings and the rerun command. |
| `.claude/settings.json`, `.codex/hooks.json` | `PostToolUse` on Bash → `post-shell`, timeout 1800 s. |

**Gate commands** (run from the app root; all run even when one fails):

| Gate | Android | iOS |
|---|---|---|
| Code Quality Fix | `./gradlew ktlintCheck detekt lintDebug`, `check-full-source-rules.sh` | `swiftlint lint --quiet`, `check-full-source-rules.sh` |
| Verify Baseline | `check-full-source-rules.sh`, `./gradlew assembleDebug testDebugUnitTest` | `check-full-source-rules.sh`, `xcodebuild <adapter destination> test -only-testing:<unit test target>` |

Android gets `JAVA_HOME` set to Android Studio's bundled JDK when it is unset and that JDK exists, which is what agents exported by hand before.

**Triggers:**
- Code Quality Fix runs when the stage before it in that scope's lane is recorded complete: Test (sliced lane), UI Verification (single lane), Testing (bug-fixing, api-contract-update).
- Verify Baseline runs when Setup is recorded for a slice. It is reused, with a receipt naming the proof, when the platform's newest complete Test and Code Quality Fix receipts both carry the current `source_sha256`.
- A gate whose own last complete receipt has the current `source_sha256` is skipped.

**Results:** a pass records `complete`. A failed baseline records `blocked`, so the slice cannot start. A failed Code Quality Fix records nothing, so the stage stays open until the agent fixes the findings and reruns `run-stage-gate.py`.

**Regression fixture:** `harness/scripts/tests/stage-gate-hook-contract-test.py`, 8 cases, using a git fixture app with stub `gradlew` and `check-full-source-rules.sh`:
- Code Quality Fix runs once after Test, is skipped on unchanged source, and reruns after a source change;
- a failing gate gives exit 2 with the findings and no receipt, and the one-call rerun records it once fixed;
- a missing command (exit 127) is not a pass;
- Implement, Orient and unrelated commands trigger nothing;
- the baseline is reused on unchanged source without rebuilding;
- on changed source (an untracked file counts) the baseline runs, records blocked on failure, and complete after;
- a first slice runs the full baseline;
- in the single lane, Code Quality Fix runs after UI Verification, not after Testing.

The fixture fails against the previous `claude_hooks.py`, which has no `post-shell` event (usage error, exit 64).

**Gate list:** `.agents/gates/ci-checks.md` § 3 lists the new test.

**Instruction files** (approved by the user, 2026-12-03):
- `.agents/workflows/sliced-lane-generator.md`: Stage 3 says recording Setup makes the harness run or reuse the baseline, with `run-stage-gate.py` as the fallback; Stage 6 says the stage is done, with no implementer spawned, when the harness recorded it.
- `.agents/workflows/single-lane-generator.md`: Stage 7, the same for Code Quality Fix after UI Verification.
- `.agents/skills/code-quality-fix/SKILL.md` step 4: stop if the harness already recorded the stage, otherwise record with `run-stage-gate.py`, so every lint and rules check runs before it is recorded.

## Verification

- `python3 harness/scripts/tests/stage-gate-hook-contract-test.py` → `Ran 8 tests … OK`.
- Existing contract tests still pass: `claude-hooks`, `codex-hooks`, `stage-progress`, `single-lane-generator-testing-stage`.
- `stage_gates.due()` on the three real workspaces returns nothing, so installing the hook triggers no gate on existing work.
- No app source changed, so the app build, unit, coverage and lint gates were not run.

## Routed items

- **Single lane has no Verify Baseline:** adding one means a new stage in the `single-lane-generator` profile and workflow, which is a separate decision.

## Remaining risk

- **Not run live:** the real Gradle, SwiftLint and Xcode commands have not been run through the hook. The fixture uses stubs. The first real run should be checked for the JDK, the simulator name in the iOS adapter (`iPhone 16`), and timing within the 1800 s hook timeout.
- **Older receipts:** existing receipts have no `source_sha256`, so the first baseline of an in-flight feature runs in full; reuse starts from the next green Test and Code Quality Fix.
- **Reuse assumes Test ran the full unit suite:** the sliced-lane Test stage requires the coverage targets, which needs the full suite. A Test receipt recorded without that run would let a baseline be reused on the same source without it.
- **Gate commands live in `lib/stage_gates.py`,** not in each app's `platform_adapter.py`. If an app changes its lint or test command, this file must change too.
