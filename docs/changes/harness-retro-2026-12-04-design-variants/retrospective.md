# Harness retrospective: generate data-only state frames from a base frame

Date: 2026-12-04

## Incident

- **Trigger:** the user noted that OpenPencil design work costs many tokens and asked whether every screen state needs its own designed frame.
- **Evidence:**
  - `ux-design` required "one complete top-level screen frame per contract row", so each state went through the full loop: create, lint, export, design check, inspect.
  - In the home-content design session, three of its four states differed from the loaded state only in data: folder rows removed, the excerpt removed, one count hidden. Each still went through that loop. The 11 diff checks alone in that session were about 1.7M of 26.3M tokens.
- **Affected stage:** UX design (`ux-design` Stage 3, `ui-design-tool` OpenPencil adapter).

## Classification and root cause

`WORKFLOW_GAP`. The harness had one path for every state, a hand-designed frame, so states with no design decisions of their own cost as much as new screens. Nothing defined which states could be derived mechanically, or how.

## Invariant

A variant frame is accepted only when, after reopening, it differs from its designed base frame in nothing but:
- the contract's `text` changes;
- the contract's `hide` changes, on layers whose parent uses auto-layout;
- the positions that reflow from those changes, saved exactly as OpenPencil laid them out.

Anything else is refused or fails, and the state gets a full design.

## Harness change

| File | Change |
|---|---|
| `harness/scripts/lib/design_variants.py` (new) | Reads `## Variant States` (State ID, Base state, Changes), parses `text <path>=<value>` and `hide <path>`, and validates rows: the base must be a designed state, not a variant, with the same viewport and design source. |
| `harness/scripts/design_adapters/make_variants.py` (new) | One `openpencil eval -w` clones each base frame, swaps main components inside it for instances, applies the changes, and re-assigns auto-layout children's computed positions. It then reopens the file and compares each variant with its base: layers, text, visibility, and saved against laid-out geometry. It refuses fixed-position parents, ambiguous or unknown layer paths, non-text targets, and any other change, and writes nothing when it refuses. It prints the `design_check.py` command. |
| `harness/scripts/design_adapters/design_check.py` | `--variant <variant>=<base>`: compares a variant's lint findings with its base frame's findings in the source, so inherited findings don't count as new. Inside variant frames, `no-hidden-layers` is counted separately as expected from hide changes. |
| `harness/scripts/check-ui-contract.py` | Validates `## Variant States` when present (`validate_variants`). |
| `harness/templates/UI_contract-template.md` | Optional `## Variant States` section and its rules. |

**OpenPencil finding:** in OpenPencil 0.16, hiding or removing a child of an auto-layout frame computes the reflow during the write, but saves the new position only for the first sibling that moves. Later siblings keep their old positions, which leaves a gap. This was reproduced on two frames loaded from `UX/NotesApp.fig` ("Tab 1 - Home Notes", "Manage Access Page"). It did not reproduce on frames created fresh in the same session. Re-assigning each auto-layout child's computed position in the same write makes the save complete. `make_variants.py` still checks saved against laid-out geometry, so a future OpenPencil change can't pass silently.

**Instruction files** (approved by the user, 2026-12-04):
- `.agents/skills/ux-design/SKILL.md` § 1 gives the variant rule. Only text changes and auto-layout hides qualify. Loading, empty, error, overlay, keyboard, selection, added, moved or resized layers, and another viewport are full designs. § 3 says to design each base first, generate all variants in one call, and turn a refused variant into a full design.
- `.agents/skills/ui-design-tool/references/openpencil.md` adds a "Variant frames" step, and the one-call verify line names `--variant`. pen.dev is unchanged, so pen.dev variants stay full designs.

**Gate list:** `.agents/gates/ci-checks.md` § 5 lists `design-variants-contract-test.py`.

## Regression fixture

`harness/scripts/tests/design-variants-contract-test.py`, 5 tests:
- change parsing: valid forms, and rejected moves, duplicates, empty paths and empty change lists;
- row validation: unknown variant or base, self-base, a variant of a variant, another viewport, another source, duplicate rows;
- `check-ui-contract.py` reads the section, rejects a non-text/hide change and an empty section, and accepts a contract without the section;
- `compare()` passes only the declared changes, and reports unsaved reflow, undeclared visibility changes and undeclared text changes;
- live OpenPencil, in a temporary copy of `UX/NotesApp.fig`:
  - a built fixture frame: a variant with 2 hides and 1 text change passes, the main component becomes an instance with no duplicate, and later layers reflow up;
  - a rerun without `--replace` is refused, and with it passes;
  - fixed-position parent, non-text target and unknown layer are refused with the file unchanged;
  - the stored Manage Access frame: an owner-only variant passes.

With the position re-assignment removed from `make_variants.py`, the live test fails: "FAIL manage-owner: layer 2.5 'viewerRow' was saved at [16, 270, 358, 42] but laid out at [16, 134, 358, 42]: OpenPencil did not save the reflow". Restoring it passes.

## Verification

- `design-variants-contract-test.py` → `Ran 5 tests … OK` (run outside the sandbox so OpenPencil can load fonts).
- A scratch contract over "Manage Access Page" and "Tab 1 - Home Notes" generated both variants in one call, in about 2.6 s, with exactly two added-frame diff hunks.
- `design_check.py` on them with `--variant`: lint PASS ("139 pre-existing, 4 hidden layer(s) from variant hide changes"), and diff REVIEW (the normal allowlist step). Without `--variant` it reports 143 "new" findings.
- These also pass: `design-check`, `ui-cross-platform`, `session-report`, `description-routing`, `instruction-change-approval`, `instruction-budget`.
- No app source changed, so the app build, unit, coverage and lint gates were not run.

## Routed items

- **pen.dev variants:** not supported; variants there stay full designs until a pen.dev variant step is built and tested.
- **The token saving is not measured** on a real feature yet. home-content's candidate files were removed, so it can't be replayed.

## Remaining risk

- The real-frame regression case depends on `UX/NotesApp.fig` keeping the Manage Access frame (`manageContent`). If it's removed, the test fails with a message saying to pick another stored auto-layout frame.
- The reflow workaround doesn't apply inside component instances, whose positions can't be overridden. A hide inside an instance whose reflow isn't saved fails the geometry check, and that state becomes a full design.
- Reflow can move layers a designer meant to keep in place; on Home, the FAB menu moved with the notes. The variant rule doesn't judge intent, so every variant's PNG is still inspected and approved with its base.
- Layer paths use layer names, so unnamed or duplicate layer names in a base frame make paths ambiguous. The script refuses those changes rather than guessing.
