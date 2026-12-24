# Tasks Template

One `tasks.md` format for every mode that has one:

- **Standard**: optional, for a [`standard-change`](../../.agents/workflows/standard-change.md) too large for one pass.
- **Rigorous**: required, written with `implementation-plan.md`.

`tasks.md` records progress so a new session resumes at the first unchecked task. **It is not approved.**
The approved contract is `intent.md` plus `specs/` (and, in rigorous mode, `implementation-plan.md`),
so tasks may be re-split, merged, or reordered while the approved scope stays the same.

Rules:

- **Outcome tasks.** Each `T###` is an outcome that delivers one or more `AC-###`. Name no files or
  methods; those are decided while implementing. A file list here would go stale and force re-planning.
- **IDs.** Number tasks in execution order. Never renumber a checked task.
- **AC coverage.**
  - Standard: every `AC-###` under the intent's Acceptance Criteria belongs to exactly one task.
  - Rigorous: every In scope AC in the plan's Acceptance Coverage belongs to a task in its slice's section.
- **Slices (rigorous).** One `## US-n — <title>` section per row of the plan's `## Slices` table,
  in the same order. Every task sits in a slice section. The first slice holds shared prerequisites;
  the last slice holds the final checks. Standard tasks have no headings.
- **Rule tags (rigorous).** `[RULE]` names a Rule Applicability ID (`SUI`, `L10N`, `NAV`, `API`,
  `OBS`, `ANL`, `SEC`) whose planned work the task carries.
  - Every `Required` rule except the standing `ARCH`, `IMPL`, and `TEST` tags at least one task.
  - A tag names only a rule marked `Required`.
  - A task may carry several tags.
- **Checking a task.**
  - Check a task only when its tests and the build, unit-test, and lint gates are green on each affected app.
  - Commit the work, then record the short commit hash.
  - Never leave the tree failing between tasks.
- **Slice status (rigorous)** is derived from stage receipts, never from this file. A slice cannot
  pass while one of its tasks is unchecked.
- **Scope changes stop the work.** A finding that changes agreed behavior or scope goes to the user;
  it never becomes a task.

Gates that read this file:

- `check-quick-change.sh --complete` (standard): no unchecked task, and every checked task has a commit hash.
- `check-spec-plan-consistency.py` (rigorous): one section per slice, no task outside a section,
  unique IDs, and valid rule tags.
- `check-feature-lifecycle.sh`: a passing slice has every task checked.

---

**Standard mode**

```markdown
# Tasks — <change-id>

Approved scope: [intent.md](intent.md) · Resume at the first unchecked task.

- [x] T001 <outcome the user can observe> (AC-001, AC-002) — commit `a1b2c3d` · gates green
- [ ] T002 <outcome> (AC-003)
- [ ] T003 <outcome> (AC-004, AC-005)
```

**Rigorous mode**

```markdown
# Tasks — <feature-id>

Approved scope: [implementation-plan.md](implementation-plan.md) `## Slices` · Resume at the first
unchecked task of the current slice.

## US-1 — <title>

- [x] T001 <shared prerequisite: e.g. notes can be stored with an archived flag> (AC-001) — commit `a1b2c3d`
- [ ] T002 [SUI] [L10N] <outcome the user can observe> (AC-002, AC-003)
- [ ] T003 [NAV] <outcome> (AC-004)

## US-2 — <title>

- [ ] T004 <outcome> (AC-005)
- [ ] T005 <final checks: code quality gates and Product Document Update (archive-change.py)>
```
