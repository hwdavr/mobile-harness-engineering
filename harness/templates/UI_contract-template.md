# UI Contract — <feature>

**Project design system**: `UX/design-system/README.md`
**Related spec**: `intent.md` (UI scope, stories, flow) and `specs/<capability>.md` in this workspace
**Reference status**: Inventory / Pen design in progress / Awaiting approval / Approved — <user, YYYY-MM-DD> (the approval record; no separate approval file)

**Screen list**: Awaiting confirmation / Confirmed — <user, YYYY-MM-DD> / Not required — <reason> (confirmed before any frame is drawn)

## Research Decisions

- Existing runtime screens, controls, and transitions inspected: <paths and observations>
- Product questions resolved before design: <decisions or linked requirements>
- Editable input inventory: <stable tags and IME coverage, or confirmed no editable inputs>
- Design-system exceptions: None / <explicit user approval>
- Reused registered components: <from the design-system Component Registry, per state below>

## Screen States

Create and validate this inventory after requirements clarification and before Pen generation.
UI_contract.md is the UI state contract for both ad-hoc and complex workflows. The actual visual
design lives in the Pen file. This table is the change's only visual reference inventory.
Use one row per distinct reference after the scenario grouping pass in
[`ux-design`](../../.agents/skills/ux-design/SKILL.md#define-the-contract-before-design).

For a cross-platform change, optionally add a first `Platform` column with `both`, `android`, or
`ios`. Record equivalent states once as `both`; use platform-specific rows only for visible
differences. Add the same column to IME State Coverage when keyboard states differ. Each platform
gate checks its own rows and shared rows, and requires its own runtime evidence.

For each reference, define its viewport, visible regions, named controls, reused registered
components, one representative runtime fixture, and plan stage. The Viewport is the Pen frame's
logical size in dp. The review capture uses that size and density. Record additional scenario
fixtures and assertions under State Details. Use globally unique State IDs for complex runtime
targets.

Set all four design-reference fields to `Pending` for a state whose Pen reference is not yet
created. The inventory gate allows only those fields to be deferred. As each Pen screen is
rendered and inspected, replace them with the canonical source, unique top-level node ID,
`screen-frame` role, and full-viewport PNG. A supplied approved image can use `external` and
`external-screen`. A control-only crop is not a full-screen reference.

The **Design image** is a review aid. Each state's design reference is `<Design image stem>.layout.json`
(`design-layout-template.json`), extracted from the design source by the tool adapter
(`ui-design-tool`); `check-ui-contract.py` rejects a missing, stale, or mismatched layout.

For Claude Design, the source is the stored copy `UX/claude-design/<Screen>.dc.html`, never the canvas, and the node ID
is `<Screen>`. Screens take colors from design-system variables; the gate rejects any other color unless the user
approved it on its own line under Research Decisions:
`- Raw color allowed in <file>: <color> — approved by <user>, <YYYY-MM-DD>: <reason>`

**Reused components** lists the design-system Component Registry entries the state uses (taken from
the component instances in the Pen design), or `None — <reason>` when no registered common component
applies. Screen-specific elements need no registry entry or exception. Follow the common-component
reuse rule in `ux-design`. This field may stay `Pending` only at the inventory gate.

| Screen | State ID | Design source | Design node ID | Design node role | Design image | Viewport | Required regions | State controls | Reused components | Runtime fixture | Plan stage |
|---|---|---|---|---|---|---|---|---|---|---|---|
| <screen> | <screen-state> | Pending | Pending | Pending | Pending | 390x844 | primary-content; state-controls; persistent-controls | <named controls, selection/disabled status, toolbar or sheet when present> | `TopActionBar`, `NoteCard` | <fixture ID> | UI-01 |

## Variant States

Optional. After grouping scenarios, list a separately required reference here when its frame is
generated from a designed base state's frame
(OpenPencil, `design_adapters/make_variants.py`) instead of designed separately. It stays a full
Screen States row with its own frame, image, and layout file. Changes are `;`-separated and limited
to `text <layer path>=<value>` (an existing text layer) and `hide <layer path>` (an existing layer
whose parent uses auto-layout). A layer path is layer names joined by `/` and must match exactly one
layer in the base frame. Any other change, or a base that is itself a variant, needs a full design.
Delete this section when no state is a variant.

| State ID | Base state | Changes |
|---|---|---|
| <variant-state> | <screen-state> | hide <layer path>; text <layer path>=<value> |

## Frame Plan

Settle this before drawing: it tells the user how many frames will be drawn. One row per Screen States
row. **Design** is exactly one of `New frame`, `Generated from <base State ID>` (also a Variant States
row), or `Reused from <approved design>`. For a changed runtime fixture in an unchanged shared shell,
use `Reused from shared shell <approved design>` and complete Shared Shell Reuse below. **Also covers** names the scenarios that share the
reference and get no frame of their own.

| State ID | Design | Also covers |
|---|---|---|
| <screen-state> | New frame / Generated from <base State ID> / Reused from <approved design> | <scenarios, or None> |

**Total**: <n> new, <n> generated, <n> reused

## Shared Shell Reuse

Required only for a Frame Plan row marked `Reused from shared shell <approved design>`. Delete this
section otherwise. Keep the approved full-screen source and node in Screen States; the runtime
fixture may contain new content. Name the actual existing shared implementation on every applicable
platform, the prior approval date and evidence, the unchanged viewport, controls and content-flow
rules, and the new fixture with assertions. The runtime fixture must match Screen States; verify the
new content's render, controls and behavior on every applicable platform. No new drawing or duplicate
component is needed when the approved shell covers those rules; a changed shell is not eligible.

| State ID | Shared implementation | Prior approval | Unchanged shell | Runtime fixture | Content assertions |
|---|---|---|---|---|---|
| <screen-state> | <existing component per platform> | <YYYY-MM-DD and approval evidence> | <why the existing viewport, controls and content-flow rules apply> | <same fixture as Screen States> | <new content and expected behavior assertions> |

## Data Needs

Check that every state can get its data before drawing it. One row per state and data item shown or
submitted, including sort order, counts, paging, and error codes the state depends on. **Source** is a
`sharedContracts/openapi.yaml` operation and field, a local store, or a derivation from named fields.
**Gap** is `None` or what the source lacks. Name the need here; the plan designs the API change. When
no state shows or submits data, replace the table with `None — <reason>`.

| State ID | Data shown or submitted | Source | Gap |
|---|---|---|---|
| <screen-state> | <data item> | <operation and field / local store / derived from …> | None / <missing field, order, or error> |

- Feasibility: None / <technical unknown that decides whether the UI is possible → finding>

## System Chrome

State the status bar height measured from the design frames (dp) and whether any state shows a dialog or
sheet that dims the screen. The review captures simulate both, apply the status-bar inset through the app
Scaffold, and label the chrome as review-only. Screens must consume the inset (`parentPadding`).

- Status bar height: <dp, measured from the first content row of the design frames>
- Dim scrim states: <state IDs, or None>

## IME State Coverage

Required for each editable input on an in-scope screen, including unchanged inputs. Omit this
section only after recording that no editable input exists. A Search button or read-only text
alone is not editable input.

Closed, open, and dismissed states use the same full-window viewport. Add `system-ime` to the
open state's Required regions. Dismissed may reuse closed when identical. Required visible tags
includes the focused input and all content/actions that must remain reachable above the IME.

Every editable input needs a designed keyboard-open state: `instrumented-only` is rejected in every
state column. Compose the open frame at the same full-window viewport as the closed frame, scaling the
supplied keyboard asset to the frame width (never resizing the frame to the asset). `system-ime` marks
that keyboard as a reference image, not app UI. Expected positions of the required visible tags in the
open state are relative to the top edge of the real IME, so the structural check does not depend on one
device's keyboard height. The IME Production Boundary test still opens the real keyboard for the input.

Keyboard behavior is exactly one of:
- `screen-no-toolbar`: screen input with no bottom toolbar.
- `screen-toolbar-dismissed`: screen bottom toolbar is dismissed while the keyboard is visible.
- `screen-toolbar-stays-visible`: screen bottom toolbar stays visible above the keyboard
  (`adjustResize`/`imePadding`), never behind it and never overlapping the focused field; the results
  region stays scrollable. Valid only with a reason line below the table:
  `- Toolbar stays visible (<input tag>): <documented reason>`.
- `sheet-stays-open`: the modal bottom sheet remains open while typing; it covers the screen toolbar.

| Screen | Input tag | Window viewport | Keyboard closed state | Keyboard open state | Dismissed state | Layout policy | Keyboard behavior | Required visible tags |
|---|---|---|---|---|---|---|---|---|
| <screen> | <input test identifier (`testTag` / `accessibilityIdentifier`)> | 430x932 | <closed ID> | <open ID> | <closed or dismissed ID> | resize / pan / overlay | screen-no-toolbar / screen-toolbar-dismissed / screen-toolbar-stays-visible / sheet-stays-open | <input tag; submit tag; results tag> |

## State Details

### UI-01 — <screen-state>

- Requirements: <FR/AC references in the clarified spec, and each UI-scope INV-# of intent.md this state shows>
- Shared scenario checks, when several scenarios use this reference: <scenario and fixture → observable outcome, including entry, controls, or content that varies>
- Entry/exit and selected controls: <actions and navigation boundaries>
- Primary content and deterministic values: <image, canvas, list, document, or other content>
- State controls: <buttons, menus, labels, selection, disabled/validation/error behavior>
- Persistent controls: <navigation, actions, or toolbars and their states>
- Exact copy and interactions: <labels and observable effects>
- Accessibility/responsive behavior: <focus order, descriptions, touch targets, text size, constraints>
- Visual anchors and icon identities: <relationships to verify against the Pen design>
- Design-system exception: None / <explicit approval>
- Pen export check: Pending / <render viewed, icon identities checked, no missing glyphs>

For example, one saved-card reference can cover page title and description, title only, host with
description, and host only. Name the fixtures and expected content for each outcome. When the
description is absent, verify that its row collapses and the address and action reflow without a
gap. Give the card one visual reference and keep the scenario-specific checks.

## Planning Handoff

This file owns the states, their Plan stage IDs and reused components; the plan does not repeat them.
No plan names the tests of a state: the tests are tagged
`state:<State ID>` (`harness/scripts/lib/test_tags.py`), one review capture and at least one layout
check per state (iOS: a `#Preview` named by the state ID is the capture).

## Verification Quickstart

1. Before Pen: run the `ui-contract` stage gate (`--inventory` checks the state contract), then get the
   Frame Plan and Data Needs confirmed and record it in **Screen list**.
2. Generate/edit Pen frames from those rows following `ux-design` common-component reuse, render and inspect them,
   then complete the reference fields and Reused components.
3. Run the `ux-design` gate (validates components against the registry) and obtain design approval.
4. After implementation: render each state at its Viewport, place it beside the approved design,
   run the structural checks, and record the user's approval in `ui_verification.json`. No
   screenshot golden is recorded or compared.
