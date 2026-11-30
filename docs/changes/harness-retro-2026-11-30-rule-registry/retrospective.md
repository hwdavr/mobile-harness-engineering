# Harness Retrospective — Rule Registry (2026-11-30)

## Incident

- **Trigger:** `android/.agents/skills/android-implementation/SKILL.md` cited rules as bare
  `rules/<name>.md`. Rules live in two places (common `.agents/rules/`, app
  `android/.agents/rules/` / `ios/.agents/rules/`), and five rule names exist in both, so an agent
  could not tell which file, or that it needed both.
- **Observed evidence:** 143 path-style rule references in 56 instruction files across three repos,
  in five spellings (`rules/`, `.agents/rules/`, `../rules/`, `../../rules/`, `ios/.agents/rules/`).
  The only mapping was hard-coded in `harness/scripts/print-context-index.sh`, whose default
  (no `--platform`) mode returned paths that do not exist, e.g. `.agents/rules/android-architecture.md`;
  five callers used that mode.
- **Affected stages:** every stage that loads rules (L1 orientation, planning, implementation,
  testing, review).

## Classification and root cause

`WORKFLOW_GAP`: rule locations were defined nowhere as one source. Each document encoded its own
path, and the context index duplicated a third copy. `testing-strategy.md` had drifted into three
near-full copies (deduplicated earlier in this session into a split rule).

## Invariant

Every rule is located only through `.agents/project-rules.yml`: each rule file is registered
exactly once, every registered file exists, and instruction files name rules by registered ID
(rule `IMPL`), never by a `rules/<file>.md` path.

## Harness change

- **Registry:** `.agents/project-rules.yml` — 14 rule IDs (the ten Rule Applicability IDs plus
  `TEST-PRACTICES`, `RUNTIME-EVIDENCE`, `PRODUCT-DOCS`, `RETENTION`), each with `scope`
  (`common` / `platform` / `split`), `load`, and its files.
- **Resolver:** `harness/scripts/resolve-rules.py` — `--platform <p> <ID>...` prints files in
  reading order (common first for split rules); `--list`; `--check`. Fails loudly on an unknown ID,
  a platform/split rule without `--platform`, or a missing file. Dependency-free (no PyYAML here).
- **Context index:** `print-context-index.sh` resolves through the registry and requires
  `--platform`; the non-existent single-repo layout is removed.
- **Instruction files (approved by the user, 2026-11-30, "Approve all 56"):** all 143 references
  rewritten to rule IDs; `AGENTS.md` (common, Android, iOS) index the registry; split-rule app files
  open with "mechanics for split rule `<ID>` (`.agents/project-rules.yml` …)"; five
  `print-context-index.sh` calls gained `--platform`.
- **Regression tests:**
  - new `harness/scripts/tests/rule-registry-contract-test.sh` — real registry vs disk, resolution
    order, loud failures, five defective-registry fixtures, and a path-reference lint over all three
    repos' `AGENTS.md`, `.agents/**/*.md`, and `harness/templates/**/*.md`. It was RED with exactly
    the 143 inventoried references before the rewrite.
  - `context-index-contract-test.sh` asserts real Android and iOS paths and the missing-`--platform` failure.
  - `clean-state-checklist-contract-test.sh` and both apps' `full-source-rules-contract-test.sh`
    assert the ID form; the app tests also assert the registry resolves `SEC` to the app file.

## Verification

- `python3 harness/scripts/resolve-rules.py --check` → `PASS: 14 rules registered; every rule file is registered exactly once.`
- `bash harness/scripts/tests/rule-registry-contract-test.sh` → PASS.
- All contract tests in common, `android/`, `ios/`: 75 pass, 10 fail. The 10 are the same set that
  failed before this change and do not read the changed files: missing `design_layout_fixture` (4)
  and `PIL` (1) modules; Android `journey-registry`; iOS `ast-rule-checker`, `localization-rules`,
  `navigation-rules`; common `feature-lifecycle` (empty tracker).
- `git diff --check` clean in all three repos. No app source changed, so app build, unit, coverage,
  and lint gates were not relevant.

## Routed items (outside this change)

- The 10 failing contract tests above (environment modules and checker fixtures).
- `docs/knowledge/` and `docs/changes/` keep historical path references by design.

## Remaining risk

- `instruction-budget-contract-test.sh` counts only the common `testing-strategy.md` in L1, while
  `TEST` is now split; the app file (~1.7 KB) is loaded but not budgeted. Resolving L1 through the
  registry in that test would close it.
- The `harness-retrospective` skill is not exposed through the Skill tool in this client; its
  `SKILL.md` was read and followed directly.
- The registry lives in the common repo; an app repo checked out alone cannot resolve IDs. Its tests
  fail loudly in that case rather than passing.
