---
name: ux-design
description: Define UI_contract states, reuse applicable registered common components, and get design approval.
---

# Skill — UX Design

## Purpose and entry

This skill has two parts, separated by the user's confirmation of the screen list:

- **Contract** (steps 1–2): after the requirements are clarified and before they are approved. It
  writes `UI_contract.md` and draws nothing.
- **Drawing** (steps 3–4): after the confirmation and before the implementation plan.

Use the `intent.md` UI scope, user stories, and navigation, the `specs/` scenarios, supplied visual
inputs, and the design system with its Component Registry. UI_contract.md owns the UI state inventory and behavior-to-reference mapping; the design-tool source file owns the actual visual design.
Do not write visual design or states into `intent.md`; it only declares the UI scope.

## Artifact ownership

Do not create, version, or edit `intent.md`, the `specs/` deltas, or the summary during visual iteration.
UX owns `UI_contract.md`, design-tool candidates, and review exports in `$FEATURE_DIR`.

Spacing, hierarchy, color, typography, icons, and copy preserving approved meaning stay within UX.
A behavior, scope, data, navigation, or required state-inventory change returns to Specify &
Clarify; reconcile only the affected spec or design sections and contract rows. Record summary/progress
evidence at stage completion, approval, or blockers. Design approval does not authorize app code.

## Load

- `intent.md` (UI scope, stories, navigation), the `specs/` scenarios, and supplied visual inputs
- `UX/design-system/README.md` (precedence, exceptions) and its layers:
  - `visual-rules.md`: colors, typography, spacing, touch, accessibility
  - `components.md`: Component Registry and page templates
  - `business-knowledge.md`: which pattern to use when, and how it must behave
  - `assets/README.md`: when the keyboard or other system UI is visible
- `harness/templates/UI_contract-template.md`
- `harness/templates/visual-target-template.json` only when generating mockups with `visual-target-prompt.sh`
- `skills/ux-design/references/quick-reference.md` and `references/pro-rules.md` as needed
- `ui-design-tool` (it reads `UX/design-tool.json` and loads the pen.dev, OpenPencil or Claude Design adapter) after the inventory gate passes

## Execute

### 1. Define the contract before design

Create `UI_contract.md` from the template in `$FEATURE_DIR`.
Inspect relevant screens/controls on each affected platform and the clarified requirements. Enumerate every required
screen/state before creating or editing design frames: loading, empty, ready, error, selected,
disabled, overlay, and keyboard variants where applicable.

Review approved UI contracts and design frames for the affected screens before deciding what to draw.
Group scenarios under one state row when they share the same viewport, visible content and controls,
and visual outcome. List the covered scenarios in State Details and keep their behavior checks.
Multiple inputs may reference the same keyboard-closed or dismissed state when that screen is
visually equivalent. Give distinct visual outcomes their own review reference.

A theme such as Dark that only changes token values is not a distinct visual outcome. Do not draw dark
frames: record in `UI_contract.md` that those states follow the design system's Dark values. If a role has no
Dark value, add it to the design system for approval. Draw a dark frame only when the dark screen needs a
different layout or artwork, or the user asks.

For equivalent Android and iOS states, use one shared state and design reference by default.
Create platform-specific states only for visible differences, such as a different layout or control; a native keyboard alone is not one. Verify
the shared state on each affected platform; shared artwork does not replace runtime evidence.

For every row, settle its stable state ID, viewport, primary content, state-specific and persistent
controls, reused registered components (or `Pending`), deterministic runtime fixture, and plan
stage ID. The viewport is the design frame's logical dp size; the later review capture renders at it. Fill State Details
with entry/exit behavior, exact copy, interactions, accessibility, responsive constraints, visual
anchors, and explicit approved design-system exceptions. Keep design source, node ID, node role,
and image all `Pending` until that state's visual reference exists. These four fields and Reused
components are the only deferred fields; user behavior and keyboard coverage cannot be deferred.

Mark a state as a variant in `## Variant States` when its frame is its base state's frame with only
text changes and hidden layers whose parent uses auto-layout. Loading, empty, error, overlay,
keyboard, selection, and any state that adds, moves, or resizes layers, or uses another viewport, is
a full design. A variant's base must be a designed state, not another variant.

Inventory every editable input in `## IME State Coverage`, including closed, open, and dismissed
states at the same full-window viewport. Declare resize/pan/overlay and the keyboard behavior:
`screen-no-toolbar`, `screen-toolbar-dismissed`, `screen-toolbar-stays-visible`, or `sheet-stays-open`.
Show the focused field, required controls, and real IME together; a bottom sheet remains open while
typing and a screen's bottom toolbar is dismissed, or, only with a documented reason line
(`- Toolbar stays visible (<input tag>): <reason>`), stays visible above the keyboard. A keyboard-open state is one shared frame for both platforms, using one authentic keyboard asset scaled to the frame width; the real keyboard on each platform is verified relative to its top edge by the IME Production Boundary test. Every editable input needs a designed keyboard-open state (no `instrumented-only`); see the IME State Coverage rules in the UI contract template.

Classify supplied images as approved references or defect evidence. Preserve approved inputs
unchanged and keep defect evidence separate. Existing approved references can fill completed rows.
Do not create an implementation screenshot baseline.

#### Frame plan and data needs

Fill `## Frame Plan` with how each state gets its design (new, generated, or reused) and the total, and
`## Data Needs` with the source of everything each state shows or submits, checked against
`sharedContracts/openapi.yaml` and the local stores. Research any technical unknown that decides whether
the UI is possible and record it under Feasibility. Resolve each gap by kind:

- It changes behavior, scope, or the state inventory: return to the specification before continuing.
- It needs only an API, schema, or mapping change: list it in the Gap column. The implementation plan
  (rigorous) or `## Impact` Contracts in `intent.md` (standard) resolves it.

### 2. Validate the inventory before generating visuals

Run the calling workflow's pre-design gate:

- `bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> harness-planning ui-contract "$FEATURE_DIR"`

The gate checks complete state behavior, one-to-one spec/state mappings when supplied, unique
fixtures/stage IDs, viewports, controls, and IME coverage. It accepts `Pending` only for the four
design-reference fields and Reused components. Resolve missing states or product questions before design generation.
This gate does not approve a visual design or satisfy a planning/runtime gate.

When generating mockups, optionally derive a `visual-target.json` from this inventory (same state
IDs and viewports) and run `visual-target-prompt.sh --target <manifest> --state <state_id>` per state.
It is a generation aid only; nothing compares the implementation against it pixel for pixel.

#### Confirm the screen list

Show the user the Frame Plan with its total, the Data Needs gaps, and the feasibility findings. ⛔ Draw
nothing until the user confirms; they may merge, add, or remove frames. Then set `**Screen list**:
Confirmed — <user>, <YYYY-MM-DD>` in `UI_contract.md`. Where the confirmation happens:

- **Rigorous**: together with the specification approval that ends Stage 1, for any number of stories.
- **Standard**: its own short stop, only when the plan has a new or generated frame. Otherwise record
  `Not required — every state reuses an approved design`.
- **Other callers**: follow the caller's approval stops and record `Not required — <caller>`.

A frame added or removed after the confirmation needs a new confirmation of the changed rows.

### 3. Complete the design references

#### Reuse approved design references

For each affected state, check whether an existing approved reference covers its viewport,
controls, and fixture. Record the prior approval and verify the source, frame ID and role,
exported PNG, layout, and reused components. Re-extract from the approved frame when its
export or layout is stale, and verify that the frame still matches the approved state.
Complete the inventory and run the full UX gate with those references. App captures can
support later comparison. Use the approved design for conformance review.

#### Generate frames for states without approved coverage

Invoke `ui-design-tool` through the available skill mechanism with `UI_contract.md` as the
input for states without approved coverage. If the Skill tool is unavailable, read the repository skill and record the
interface note once at the stage boundary. Follow its headless candidate, structural preservation,
fresh-reopen, and visual inspection requirements. Preserve the existing design unless the user
authorizes a change to it.

For a changed state, start from the closest existing screen layout and focus edits on the affected
region. Create each distinct layout once as a complete top-level screen frame using the declared
viewport, content, controls, and keyboard behavior. Design and inspect each base state first, then generate
every variant frame in one call with the design tool's variant step (OpenPencil: `make_variants.py`). Claude Design has no variant step: design every state in full.
A refused or failed variant becomes a full design; never edit a generated frame by hand. Reuse registered common components as design-tool instances
where applicable. Screen-specific elements may remain local without registration or an exception.
Propose a new registry entry when an element is intended to be a common component; approve that entry
with the design. Deviations from an applicable registered component require an approved exception.
Record each state's reused components in the contract. Update only that row's design source, node ID, node role,
and exported PNG after rendering and inspecting it. A control-only crop cannot replace a complete
screen reference. The design source (`.pen`, `.fig` or stored `.dc.html`) contains the actual visual design; the PNG is its review export.

Capture complete export logs. For pen.dev, run `bash harness/scripts/check-pen-export-log.sh <log>`; for OpenPencil and Claude Design, keep the export output.
Keep only the final export log per state, at a fixed path that each re-export overwrites; earlier
iterations' logs and candidate exports are not kept.
Font/asset failures and missing glyphs fail the reference gate. Inspect alignment, clipping,
typography, icon identity, contrast, and required controls.

Before placing new frames, inspect the occupied bounds of the destination page and place the frames
with room for their canvas labels. After saving and reopening, check each new frame against existing
artboards and the other new frames for overlap. Record the result in the design evidence alongside
the per-frame exports and layout checks.


### 4. Gate, approve, and finalize

Run the caller's full UX gate after every reference is completed:

- `bash harness/scripts/check-stage-artifacts.sh --platform <android|ios> harness-planning ux-design "$FEATURE_DIR"`

The full gate rejects pending references and components, verifies source/node/image mappings, and
checks every reused component against the Component Registry.

Two or more stories: present the contract and verified design exports for explicit design approval. One
story: continue to the implementation plan; the design is approved with the plan in one review. Standard:
the design is approved with `intent.md`. Visual feedback
updates the design and affected contract references within this stage. On approval, set `UI_contract.md` `**Reference status**: Approved — <user>, <YYYY-MM-DD>`; that
line is the approval record, so write no separate approval file. Then follow
the design-tool adapter's finalization contract and retain approved review images. Record stage evidence
once, then return to planning when implementation is requested.

## Output and completion

- `UI_contract.md` defines every UI state before design generation and links the clarified spec and design system.
- The actual design is retained in the canonical design-tool source file, with verified review PNGs mapped per state.
- Every editable input has complete IME coverage and explicit keyboard behavior.
- Every state names the registered components it reuses; new shared components are approved registry entries.
- The Frame Plan total and Data Needs are confirmed before the first frame is drawn.
- Inventory and full UX gates pass at their respective phases; design approval precedes implementation.
