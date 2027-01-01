<!-- Loaded by ui-design-tool when UX/design-tool.json selects "openpencil". -->

# OpenPencil adapter

Design source: a Figma-format `.fig` file. All commands come from the installed
[`open-pencil` skill](../../open-pencil/SKILL.md) and `openpencil --help`; treat those as
authoritative for this run and use only commands they confirm.

## Setup

1. Confirm the CLI: `openpencil --help`. If missing, stop and report that `@open-pencil/cli` (and
   `@open-pencil/mcp` for app mode) must be installed with `bun add -g`; do not install it unasked.
2. Use **headless mode** (pass the `.fig` path) for every read, edit, and export. Use app mode (no
   file argument; the running editor) only when the user asks to work in the open OpenPencil app.
3. Work on a candidate copy next to the source (for example `UX/<App>.candidate.fig`); the
   original stays untouched until approval.

## Inspect

```bash
openpencil info  <candidate.fig>
openpencil pages <candidate.fig>
openpencil tree  <candidate.fig> --depth 3
openpencil find  <candidate.fig> --type COMPONENT          # reusable components
openpencil node  <candidate.fig> --id <node-id>            # target details
openpencil export <candidate.fig> --node <node-id> -o <artifact-dir>/<screen>-before.png
```

Map applicable common components in the design system's Component Registry to the file's
`COMPONENT` / `COMPONENT_SET` nodes and reuse their instances as specified by `ux-design`.

## Edit

Make each change with `eval` and the Figma Plugin API, writing to the candidate:

```bash
openpencil eval <candidate.fig> -w -c '<minimal Figma Plugin API change>'
```

- Load every font a text node uses (`figma.loadFontAsync`) before changing its text or styling.
- Change one coherent thing at a time; re-read the node with `openpencil node --id` after each.
- Do not edit a main component unless the user authorizes a shared change; use instance overrides.

## Variant frames

For the states in the contract's `## Variant States`, after their base frames are designed and
recorded, generate every variant in one write (outside the agent sandbox, so fonts load):

```bash
python3 harness/scripts/design_adapters/make_variants.py --contract "$FEATURE_DIR/UI_contract.md" \
  --candidate <candidate.fig> [--replace]
```

It clones each base frame, swaps main components inside it for instances, applies only the `text` and
`hide` changes, saves the reflow, and checks the reopened frames against their bases. A refused or
`FAIL` variant becomes a full design. Then run the `design_check.py` command it prints, view every
PNG, and record each variant's frame ID, image, and layout file in `## Screen States`.

## Verify

- **One call per iteration**: run `python3 harness/scripts/design_adapters/design_check.py --source <source.fig> --candidate <candidate.fig> --node <frame-id>… --out <artifact-dir>` for reopen, export, and diff together; read its summary lines and view the PNGs it lists. Batch each state's edits into one `eval` before rerunning it. The steps below define what it checks.
- **Normalize first**: inserting any node makes `eval -w` re-lay out the whole page (a new page:
  the whole document), so stale stored geometry in the source (e.g. auto-width text stored wider
  than its characters) changes on the first structural edit. Before editing, copy the source,
  `eval -w` add a probe frame, `eval -w` remove it, and confirm a second pass reports
  `changed: false`. If `diff files <source.fig> <baseline.fig>` reports changes, list them as
  pre-existing source normalization, obtain user approval, and promote the baseline to the source
  as its own change before building the candidate. Do not try to "repair" these layers in the
  candidate with `resize` (the next write relays them out again) or by fixing text sizing.
- **Structural**: compare the (normalized) source and freshly reopened candidate using
  `openpencil diff files <source.fig> <candidate.fig> --json`. Inspect each allowed change,
  ensure new nodes have the intended parent, and save the exact reviewed hunk headers as a JSON
  array. Run the archive-based identity check:

  ```bash
  python3 harness/scripts/check-openpencil-preservation.py \
    --before-archive <source.fig> --after-archive <candidate.fig> \
    --diff <diff.json> --allowlist <reviewed-hunks.json>
  ```

  Every pre-existing saved record must retain its GUID, name, type, and parent GUID; the diff
  must show no unrelated changes. Scene-graph IDs may be regenerated, and scene-graph source-ID
  inventories can omit saved component records; neither proves archive preservation. If the
  archive check, structural diff, or their interpretation is unavailable, fail the check.
  Resolve unique, valid candidate screen node IDs after fresh reopen and record them in the UI
  contract.
- **Visual**: `openpencil export <candidate.fig> --node <frame-id> -o <png>`, then view the PNG.
  Export at scale 1 so the PNG matches the frame's dp size (the Viewport in `UI_contract.md`).
- Re-read the candidate in a fresh command (for example `openpencil info <candidate.fig>`) to prove
  it still opens.

## Extract layout

```bash
python3 harness/scripts/design_adapters/openpencil_layout.py --source <source.fig> --node <frame-id> \
  --out <feature>/design/mockup_<screen_state>.layout.json
```

Read-only; fails if the CLI is missing or the node is not a top-level frame. Text box widths of
auto-width text may be stale in the source (see Verify → Normalize first); use text size, line
height, gaps, and paddings. Each node's `style` holds its resolved fills, strokes, corner radius,
opacity, and shadows; a text node's `text.color`, letter spacing, and alignment. Values are hex and
numbers; map them to the design system.

## Promote after approval

Outside `harness-planning`, follow the owning workflow's approval stop, replace the canonical source
with the exact approved candidate, then reopen it, re-export the final frames, and re-extract their layouts.

For `harness-planning`, use the handoff below.

At design review, record the canonical source path and its baseline SHA-256, the reviewed candidate
path and SHA-256, and the applicable platforms in the feature evidence. Present that exact candidate
for approval. On approval, record the approver and date in `UI_contract.md` and use the recorded
hashes from review:

```bash
python3 harness/scripts/design_adapters/promote_openpencil.py "$FEATURE_DIR" \
  --source UX/<App>.fig --source-sha256 <baseline-sha256> \
  --candidate UX/<App>.candidate.fig --candidate-sha256 <reviewed-sha256> \
  --platform android --platform ios
```

Pass `--platform` once per affected platform. The runner checks the hashes, promotes the exact
archive, reopens it, regenerates the canonical state exports and layouts, and runs the UX gates.
It returns a short result and keeps complete command logs under `evidence/openpencil-promotion/`.
The export log records which final PNGs exactly match the reviewed PNG bytes. Reuse the existing
visual inspection for matching images and inspect each differing or missing reference before
continuing. After successful review and gates, delete only the run's own candidate and temporary files.

If the baseline or candidate changed, review the mismatch before attempting promotion again.
If the runner stops after replacing the canonical file, fix the reported export, layout or gate
failure and rerun with the same paths and hashes. A resume requires the canonical bytes to match
the approved candidate exactly. The candidate is kept for retry.

## Not yet verified for this project

`openpencil convert` from the app's existing `UX/NotesApp.pen` to `.fig` has not been tested. Before
switching the project to OpenPencil, convert a copy, compare its `tree` and exports with the pen.dev
screens, and record the result; do not overwrite the `.pen` source.
