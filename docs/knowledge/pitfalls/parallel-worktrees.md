# Pitfall: Parallel Features in Separate Worktrees

**Applies to**: any session that delivers a feature while another feature is in flight.
**Related**: tracker lifecycle rules in `docs/product/product.md`; `harness/scripts/setup-worktree.sh`;
the `product-docs-start` and `product-docs-close` skills; rule `TEST`; the `api-mocking` skill.
**Recorded**: 2026-12-19 (`docs/changes/harness-retro-2026-12-19-parallel-worktrees/`).

Several tracker rows may be `In Progress` at once when their workspaces and files do not overlap.
Run each one in its own git worktree, one feature per worktree. The traps below are what that
costs.

## 1. A new worktree has no apps

`git worktree add` leaves the `android/` and `ios/` submodules empty. Platform indexes, rule
resolution, builds and every app gate fail there. The session status shows it as
`App checkouts: android NOT CHECKED OUT`.

Fix: from the worktree's root, before anything else:

```bash
bash harness/scripts/setup-worktree.sh --feature <tracker-id> --platform <android|ios|both>
```

It checks out each affected app at the recorded commit, puts it on `feature/<tracker-id>`, and
proves its rules resolve. That app branch lives in this worktree's own app clone: push it
(`git -C <app> push -u origin feature/<tracker-id>`) before you remove the worktree.

## 2. Sessions must not take each other's rows

With two rows `In Progress`, "continue the `In Progress` row" is ambiguous. An interactive
session continues only the row the user gave it. An unattended generator needs the pin
`HARNESS_FEATURE_ID=<tracker-id>`; without it, it refuses to choose between several
`In Progress` sliced-lane rows (exit 1).

## 3. The tracker conflicts on merge

Every feature edits the Harness Feature Tracker table in `docs/product/product.md`, so the
second branch to merge usually conflicts there. Resolve it row by row:

- Keep every row from both sides; rows are keyed by `ID`.
- When both sides changed the same row, keep the side with the later `Updated` date (the later
  transition); never invent a status that neither side recorded.
- Then run `bash harness/scripts/check-feature-lifecycle.sh`; it must pass before the merge commit.

Do not hand-merge `docs/product/requirements/`. Take the target branch's version and re-run
`python3 harness/scripts/archive-change.py <workspace>` for the change being merged, so its
`specs/` deltas apply on top of what the other feature already archived. Then run
`python3 harness/scripts/check-product-docs.py`.

## 4. Removing a worktree deletes untracked evidence

Git tracks only each workspace's review record (`.gitignore` allowlist: Markdown, specs,
`evidence/*.md`, `evidence/stage-receipts.jsonl` and a few JSON records). Raw logs, captures,
recordings and builds under `.scratch/<workspace>/` exist only in that worktree.
`git worktree remove` deletes them.

Keep the worktree until the feature's review no longer cites that output. If something must
outlive it, copy it to the same `.scratch/<workspace>/` path in the checkout that keeps the
feature, then use `harness/scripts/prune-harness-artifacts.py` for cleanup; follow rule `TEST` for evidence.

## 5. Devices and mock servers are shared

Worktrees share the machine's emulators, simulators, the device bridge and WireMock servers.
Two features running device stages at once must not drive the same device:

- Give each worktree its own emulator or simulator, and name it in every device command.
- Give each run its own WireMock session. A shared server needs `--scope-header X-QA-Session`; see
  the `api-mocking` skill. Never reset a server another run is using.
- iOS journey runs are serial by default; leave `HARNESS_IOS_PARALLEL_WORKERS` unset unless both
  features have separate simulators.

A run that cannot get its own device or session waits or reports the stage as not run. It never
passes on another feature's device state.
