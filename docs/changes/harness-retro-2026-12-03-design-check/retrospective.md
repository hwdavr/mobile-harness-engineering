# Harness retrospective: one-call design check

Date: 2026-12-03

## Incident

- **Trigger:** the user saw the OpenPencil design stage use a lot of tokens.
- **Evidence:** the home-content Codex planner subagent (`rollout-2026-12-02T20-47-01-…`) used 26.3M tokens over 174 calls in UX Design, averaging 151k context per call.
  - 86 of those calls were an edit → export → lint → diff → view loop: 35 `openpencil eval`, 39 `export`, 12 `lint` and 11 `diff`, with identical commands repeated up to 11 times. Together they used about 13M tokens.
  - Images were cheap: 13 views added about 12k tokens.
- **Second defect:** piping `openpencil lint --json` cuts the output at exactly 65,535 bytes, which produces invalid JSON.
- **Affected stage:** harness-planning Stage 2 (UX Design), through the `ui-design-tool` adapters.

## Classification and root cause

`HARNESS_ENVIRONMENT`. The adapters list four separate verification commands (reopen, export each frame, lint, diff) and the agent interprets each result. That turns every design iteration into four to six calls, each re-sending the whole context. Nothing combined the checks or reduced their output to a verdict.

## Invariant

One call reopens a design candidate, exports each state frame, lints it and diffs it against the source, using only the configured tool on its own files.
- A step that cannot run is UNAVAILABLE and fails the check.
- Structural changes stay REVIEW until an allowlist names every hunk.
- pen.dev text that rendered without its fonts fails the check instead of passing.

## Harness change

**Validator:** `harness/scripts/design_adapters/design_check.py`
- Picks the tool from `UX/design-tool.json` (or `--tool`) and refuses files of the other tool's format.
- Prints one line per step (`PASS` / `FAIL` / `UNAVAILABLE` / `REVIEW`) and writes the details to `--out`.
- Exit codes: 0 pass, 3 review, 1 fail, 2 usage error.

| Step | OpenPencil | pen.dev |
|---|---|---|
| Reopen | `openpencil info` | the `pen interactive --in` session that runs the export |
| Export | `openpencil export --node -s 1` per frame | one `execute` call: `Export(ids, "png", dir, {scale: 1})` |
| Lint | `openpencil lint --json` written to a file; only new findings in the checked frames count | UNAVAILABLE (pen.dev has no lint command) |
| Diff | `openpencil diff files --json`; with `--allowlist`, `check-openpencil-preservation.py` | JSON compare of the two `.pen` node trees by id; with `--allowlist`, every hunk must be listed |

**pen.dev facts confirmed live today** (pen 0.3.11). These were previously recorded as not yet verified.
- **Scripting:** a script can drive headless `pen interactive` by piping in commands.
- **Plain JSON:** `.pen` files are plain JSON.
- **Exit codes:** `pen` exits 0 even when a call fails, so the script reads the log. It counts `Failed to open document`, `Error loading scene graph` and `Failed to execute` as failures. It ignores the usage-gate `EPERM` warning and font-fetch errors, which are reported separately.
- **Fonts:** pen.dev downloads fonts from fonts.gstatic.com with Node's `fetch`, which ignores the sandbox proxy. Inside the Claude sandbox, text therefore does not render, and the check fails with that reason.
- **Variables:** a `const` declared inside `execute` does not carry over to the next call.

**Regression fixture:** `harness/scripts/tests/design-check-contract-test.py` has 10 cases.
- **OpenPencil** (real CLI, `.fig` converted from a `.pen` fixture):
  - an unchanged candidate passes;
  - an edit is REVIEW, then PASS with the reviewed hunk, then FAIL with a wrong allowlist;
  - a new default-named frame is a new lint finding and fails;
  - an unknown node fails;
  - a `.pen` source under `--tool openpencil` is refused.
- **pen.dev** (stub `pen` on PATH, so no quota or network is used):
  - an unchanged candidate exports, but lint is UNAVAILABLE;
  - missing fonts fail the export;
  - the JSON diff reports changed, added and removed nodes, and enforces the allowlist;
  - an unreadable `.pen` fails reopen;
  - a missing CLI fails loudly.

**Gate:** `.agents/gates/ci-checks.md` § 5 Design tooling now lists the new test.

**Instruction files** (approved by the user, 2026-12-03): `.agents/skills/ui-design-tool/references/openpencil.md` (§ Verify, first bullet) and `references/pen-dev.md` (§ Verify before saving the final file) now name `design_check.py` as the one call per iteration.

## Verification

- `python3 harness/scripts/tests/design-check-contract-test.py` → `Ran 10 tests … OK`.
- **Live OpenPencil run** on a copy of `UX/NotesApp.fig`, frames `0:5` and `0:274`:
  - unchanged → `RESULT PASS`;
  - after changing the "Personal" title → `diff REVIEW 1 hunk(s)`;
  - with that hunk allowlisted → `PASS`;
  - with a wrong allowlist → `FAIL: unexpected or missing diff hunks`.
- **Live pen.dev run** on three screens copied from `UX/NotesApp.fig` into a `.pen`, with one node moved:
  - `reopen PASS`;
  - `export FAIL fonts did not load (Inter, Noto Sans, Roboto)` (sandboxed);
  - `lint UNAVAILABLE`;
  - `diff REVIEW 1 hunk(s)` (`@@ /Personal - Folder View/status #Okdt1`, `x: 0 → 5`).
- A broken `.pen` candidate gives `reopen FAIL`.
- No app source changed, so the app build, unit, coverage and lint gates are not relevant.

## Routed items

- **Decision for the user:** `openpencil lint` also reads `.pen` files and would give pen.dev a real lint, but it contradicts the `ui-design-tool` rule "Never call one tool's commands on the other tool's file", so it is not done here. `openpencil diff files` adds nothing for `.pen`: on the same edit (one text change, one moved frame) it found the same two nodes as the built-in JSON diff.

## Remaining risk

- **pen.dev fonts:** a pen.dev export with fonts has not been seen to pass, because inside the sandbox it can only fail on fonts. A run outside the sandbox is needed to see a rendered pass.
- **pen.dev log text:** the pen.dev checks rely on pen's log wording, which may change between CLI versions. A changed wording on a missing PNG still fails, because every expected PNG must exist.
- **Token savings not measured:** the saving is an estimate until a UX Design stage runs with the new command and its session report is compared with the 26.3M baseline.
