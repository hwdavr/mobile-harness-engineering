# Retrospective — Home folder titles and note counts

## Incident

During manual Home testing, folder names that wrapped made some cards taller. After the cards were given a fixed height, the Android count labels were clipped, including ordinary counts such as “3 notes.” A separate question during fix planning exposed that the original requirements had no display policy for large counts.

## Classification and cause

Primary classification: **SPEC_GAP**. The requirements described the data and expected a visible count, but left the behavior of two variable-length labels inside a small card unspecified. The Android clipping also violated the existing visibility requirement and needed a rendering assertion that could detect it.

| Stage | What the record shows | What was missing |
|---|---|---|
| Requirements | `.scratch/2026-12-04-home-recent-previews/specs/home-tab.md`, FR-007, AC-013, AC-024 and AC-025 require actual folder names, visible localized counts including zero, and deduplicated counting through subfolders. | No rule for what happens when a name or count does not fit. No decision on title wrapping versus truncation, compact count thresholds, or which full values accessibility should expose. |
| UX design | `.scratch/2026-12-04-home-recent-previews/UI_contract.md`, UI-02 and “Folder counts,” specify placement, typography, and the fixture “Ideas 3 notes, Work 1 note, Travel 0 notes, Personal 0 notes.” The state gives general guidance on wrapping and scrolling with font scaling. | The contract does not resolve how wrapping or enlarged text should interact with equal card heights. The fixture covers zero, singular, and plural but never forces the title and count to compete for space. |
| Test design | `.scratch/2026-12-04-home-recent-previews/test-plan.md` maps recursive counts and zero to unit tests and maps UI-02 to populated captures and structure checks. | No planned case pairs a wrapping title with a count that must fit inside the same card. The plan does not require a text overflow assertion for the count or an explicit large-count boundary. A count can be correct in the data and present in the UI tree while its text is clipped. |
| Implementation and follow-up | `.scratch/2026-12-05-fix-home-preview-rendering/implementation-plan.md` records a minimum height with wrapping titles. `evidence/implementation-report.md` in that workspace records the Android count clipping after the height correction. | Fixing outer geometry alone did not reserve enough room for the count. The follow-up test measured the label layout itself. |

The feature specification skill already calls for a separate acceptance scenario for each boundary outcome. The approval artifacts show that this boundary was omitted. They do not establish why a particular reviewer missed it or that a specific automated check falsely passed.

## Reproduction evidence

The fix plan records the iOS title height mismatch, 18 points for two titles and 36 points for the wrapped “My Family.” The Android emulator regression under `.scratch/2026-12-05-fix-home-preview-rendering/evidence/android-folder-count-fix/red.log` reports “Folder note count 0 is vertically truncated” for “3 notes,” with both width and height overflow. The paired `green.log` records the passing instrumented test after the layout fix. This is a regression in the app, with an earlier requirements and test design escape. No new harness failure was reproduced.

## Prevention proposal

**Invariant proposed for specification.** When a component must fit variable user or localized text into a constrained space, the feature spec states what the user sees and what accessibility exposes when that text is too long.

Use the boundary-scenario step already in `.agents/skills/feature-specification/SKILL.md` and record the outcome in the feature's existing spec delta. One acceptance scenario can pair a long folder title with a large count. For Home, the subsequently approved fix gives the expected outcome: cards have equal height, long titles truncate on one line, counts use localized compact notation from 1,000, and accessibility exposes the full name and exact count. The design can use its existing populated state. A separate design state or review gate is unnecessary for this case.

During test planning, map that scenario to a rendering assertion on each affected platform. Use the existing fixture to exercise ordinary counts, the 999/1,000 threshold, and a long title paired with a compact count. Assert that the count fits, card heights match, and the full title and exact count remain accessible. Include a longer locale or larger font scale when the spec promises support for that condition.

## Verification and remaining risk

The lifecycle validator passed during this investigation. App evidence is cited from the existing fix runs. This retrospective adds no app source, product requirement, workflow, or validator changes. The proposed invariant has no enforcement yet. The cited regression results establish the tested configurations. They do not establish coverage of all font scales or locales.
