#!/usr/bin/env bash
# End-to-end contract test for check-stage-artifacts.sh on dated workspaces:
# single-change plans: non-UI API update, UI API update (registered components), and bug fix;
# a sliced feature planned in implementation-plan.md (## Slices) with no test-plan.md.
set -euo pipefail
# Ported from the ios app: exercises the common gate with --platform ios.
COMMON_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../../.." && pwd)"
APP_ROOT="$COMMON_ROOT/ios"
export HARNESS_PLATFORM=ios
# iOS target names come from ios/harness/platform_adapter.py; this test never hardcodes them.
APP_TARGET="$(python3 "$COMMON_ROOT/harness/scripts/lib/harness_platform.py" ios get APP_TARGET)"
UNIT_TEST_TARGET="$(python3 "$COMMON_ROOT/harness/scripts/lib/harness_platform.py" ios get UNIT_TEST_TARGET)"
UI_TEST_TARGET="$(python3 "$COMMON_ROOT/harness/scripts/lib/harness_platform.py" ios get UI_TEST_TARGET)"
: "${APP_TARGET:?}" "${UNIT_TEST_TARGET:?}" "${UI_TEST_TARGET:?}"
export APP_TARGET UNIT_TEST_TARGET UI_TEST_TARGET
. "$COMMON_ROOT/harness/scripts/lib/platform.sh"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GATE="$COMMON_ROOT/harness/scripts/check-stage-artifacts.sh"
ROOT=$(mktemp -d "${TMPDIR:-/tmp}/stage-lanes-test.XXXXXX")
trap 'rm -rf "$ROOT"' EXIT
export HARNESS_PROJECT_ROOT="$ROOT"

fail_test() { echo "FAIL: $1" >&2; exit 1; }
gate() { (cd "$ROOT" && bash "$GATE" "$@"); }
expect_pass() {
  local out
  out=$(gate "$@" 2>&1) || { echo "$out" >&2; fail_test "gate rejected: $*"; }
}
expect_fail() {
  local expected="$1" out
  shift
  if out=$(gate "$@" 2>&1); then fail_test "gate accepted: $* (expected: $expected)"; fi
  printf '%s\n' "$out" | grep -Fq -- "$expected" || { echo "$out" >&2; fail_test "missing report: $expected"; }
}

png() {  # path width height
  python3 - "$@" <<'PY'
import struct, sys, zlib
path, w, h = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
raw = b"".join(b"\x00" + b"\xff\xff\xff" * w for _ in range(h))
open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                       + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
PY
}

write_change() {  # intent.md and specs/note-sharing.md for share-expiry
  mkdir -p "$W/specs"
  cat > "$W/intent.md" <<'MD'
# share-expiry — Expiring invitations

**Status**: Approved — user, 2026-11-09
**UI scope**: Yes — Share Invite

## Problem

Invitations never expire.

## Proposed Outcome

- Owners choose an invitation expiry.
MD
  cat > "$W/specs/note-sharing.md" <<'MD'
## ADDED Requirements

### Requirement: FR-002 Invitation expiry
The app SHALL let users choose an invitation expiry.

#### Scenario: AC-002 Choose an expiry
- **GIVEN** the invite screen
- **WHEN** the owner picks 7 days
- **THEN** the row shows the expiry
MD
}

rules() {  # SUI decision
  cat <<MD
## Rule Applicability

| Rule ID | Rule document | Decision | Feature-specific trigger or reason | Planned work and evidence |
|---|---|---|---|---|
| ARCH | \`android-architecture.md\` | Required | layers | review |
| IMPL | \`implementation-rules.md\` | Required | behavior | tests |
| TEST | \`testing-strategy.md\` | Required | tests | acceptance tests |
| SUI | \`compose-rules.md\` | $1 | picker | review capture |
| L10N | \`localization-rules.md\` | Not applicable — no copy change | | |
| NAV | \`navigation-rules.md\` | Not applicable — no route change | | |
| API | \`api-contract-rules.md\` | Not applicable — no API change | | |
| OBS | \`observability.md\` | Not applicable — no async boundary | | |
| ANL | \`analytics-rules.md\` | Not applicable — analytics: none | | |
| SEC | \`android-security.md\` | Not applicable — no security boundary | | |
MD
}

rule_mapping() {
  cat <<'MD'
## Rule Applicability Test Mapping

Canonical decisions: [`implementation-plan.md#rule-applicability`](implementation-plan.md#rule-applicability).

| Required Rule ID | Planned verification |
|---|---|
| ARCH | review |
| IMPL | TC-01 |
| TEST | TC-01 |
| SUI | UI-01 review capture |
MD
}

setup_project() {
  rm -rf "$ROOT"/{docs,.scratch,app,UX}
  mkdir -p "$ROOT/docs/product/requirements" "$ROOT/UX/design-system" "$ROOT/.scratch" "$ROOT/${UNIT_TEST_TARGET}"
  echo "# Design System" > "$ROOT/UX/design-system/README.md"
  cat > "$ROOT/UX/design-system/components.md" <<MD
# Design System

## Component Contracts

### iOS Component Registry

| Component | Pen component | SwiftUI view | Required accessibilityIdentifier | Wraps SwiftUI |
|---|---|---|---|---|
| TopActionBar | comp/top-bar | ${APP_TARGET}/Views/Components/TopActionBar.swift | top_action_bar | TopAppBar, CenterAlignedTopAppBar |
| NoteCard | comp/note-card | ${APP_TARGET}/Views/Components/NoteCard.swift | note_card | Card, ElevatedCard |
MD
  cat > "$ROOT/docs/product/requirements/note-sharing.md" <<'MD'
# Note Sharing

## Requirements

### Requirement: FR-001 Open sharing
The app SHALL open Shared Users when Share is selected on an editable note.

#### Scenario: AC-001 Share an editable note
- **GIVEN** an editable note
- **WHEN** Share is selected
- **THEN** Shared Users opens
MD
  cat > "$ROOT/docs/product/product.md" <<'MD'
# Product

<!-- HARNESS_TRACKER_START -->
| ID | Feature | Workspace | Status | Updated | Notes |
|---|---|---|---|---|---|
| share-expiry | Expiring invitations | [.scratch/2026-11-09-share-expiry/](../../.scratch/2026-11-09-share-expiry/) | Planning | 2026-11-09 | single lane |
| fix-share-crash | Share crash | [.scratch/2026-11-09-fix-share-crash/](../../.scratch/2026-11-09-fix-share-crash/) | Planning | 2026-11-09 | bug |
<!-- HARNESS_TRACKER_END -->
MD
  W="$ROOT/.scratch/2026-11-09-share-expiry"
  B="$ROOT/.scratch/2026-11-09-fix-share-crash"
  mkdir -p "$W/design" "$W/evidence" "$B"
  printf '# Summary\n\n**Type**: bugfix\n' > "$W/summary.md"  # a legacy single-change plan with test-plan.md (features are sliced)
  write_change
}

write_feature_plans() {
  cat > "$W/implementation-plan.md" <<MD
# Implementation Plan — Expiring invitations

**Feature ID**: \`share-expiry\`
**Lane**: single

## Product Requirements

$(python3 "$HARNESS_COMMON_SCRIPTS/tests/change_fixture.py" "$W")

$(rules Required)

## Phase 1 — Design

### Project Structure

| Layer | Files affected | Change type |
|---|---|---|
| UI | \`${APP_TARGET}/Views/ShareInviteScreen.swift\` | modify |

### UI State Stages *(UI scope; remove otherwise)*

| Stage ID | Reused registered components | Implementation |
|---|---|---|
| UI-01 | \`TopActionBar\`, \`NoteCard\` | Expiry chip row on Share Invite |

## Delivery

Single lane.
MD
  cat > "$W/test-plan.md" <<MD
# Test Plan — Expiring invitations

$(rule_mapping)

## Acceptance Test Cases

| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |
|---|---|---|---|---|---|---|---|
| TC-01 | AC-002 | JVM integration | \`${UNIT_TEST_TARGET}/ShareInviteTest.swift#expiry\` | N/A — no API | Given invite | Row shows expiry | \`xcodebuild test -project ${APP_TARGET}.xcodeproj -scheme ${APP_TARGET} -only-testing:${UNIT_TEST_TARGET}/ShareInviteTest\` |

## UI State Verification *(UI scope; remove otherwise)*

| Stage ID | Review capture (test#method) | Structural check (test#method) | Command |
|---|---|---|---|
| UI-01 | \`${APP_TARGET}/ReviewPreviews/ShareInviteReviewPreviews.swift#invite-expiry-selected\` | \`${UNIT_TEST_TARGET}/ShareInviteStructureTest.swift#expirySelected\` | \`swiftshot run --project ${APP_TARGET}.xcodeproj --scheme ${APP_TARGET} --devices "iPhone 16e" --previews "invite-expiry-selected" --output Build/ui-review\` and \`xcodebuild test -project ${APP_TARGET}.xcodeproj -scheme ${APP_TARGET} -only-testing:${UNIT_TEST_TARGET}/ShareInviteStructureTest\` |
MD
}

write_ui_contract() {  # $1 = reused components cell, $2 = design fields (Pending or complete)
  local design
  if [ "$2" = "Pending" ]; then
    design="Pending | Pending | Pending | Pending"
  else
    design="design/share-invite.png | external | external-screen | design/share-invite.png"
    png "$W/design/share-invite.png" 780 1688
  fi
  cat > "$W/UI_contract.md" <<MD
# UI Contract — share-expiry

**Project design system**: \`UX/design-system/README.md\`

## Screen States

| Screen | State ID | Design source | Design node ID | Design node role | Design image | Viewport | Required regions | State controls | Reused components | Runtime fixture | Plan stage |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Share Invite | invite-expiry-selected | $design | 390x844 | primary-content; state-controls; persistent-controls | Expiry chips with 7 days selected; Send enabled | $1 | invite-expiry-7d | UI-01 |
MD
}

# ------------------------------------------------------------ feature lane
setup_project
expect_pass harness-planning specify .scratch/2026-11-09-share-expiry
expect_fail "unknown workflow/stage 'feature-delivery/specify'" feature-delivery specify .scratch/2026-11-09-share-expiry
expect_fail "unknown workflow/stage 'harness-generator/orient'" harness-generator orient .scratch/2026-11-09-share-expiry US-1

mkdir -p "$ROOT/.scratch/2026-11-09-untracked"
expect_fail "has no row linking .scratch/2026-11-09-untracked" harness-planning specify .scratch/2026-11-09-untracked

mkdir -p "$ROOT/docs/current"
expect_fail "is not a dated feature workspace under .scratch/" harness-planning specify docs/current

write_ui_contract '`TopActionBar`, `NoteCard`' Pending
expect_pass harness-planning ui-contract .scratch/2026-11-09-share-expiry
expect_fail "has pending design references" harness-planning ux-design .scratch/2026-11-09-share-expiry

write_ui_contract '`TopActionBar`, `NoteCard`' complete
expect_pass harness-planning ux-design .scratch/2026-11-09-share-expiry

write_ui_contract '`TopActionBar`, `FancyChip`' complete
expect_fail "reuses unregistered components ['FancyChip']" harness-planning ux-design .scratch/2026-11-09-share-expiry

write_ui_contract '`TopActionBar`, `NoteCard`' complete
write_feature_plans
expect_pass harness-planning analyze .scratch/2026-11-09-share-expiry
expect_pass harness-planning implementation-plan .scratch/2026-11-09-share-expiry

python3 - "$W/implementation-plan.md" <<'PY'
import sys
p = sys.argv[1]; t = open(p).read()
open(p, "w").write(t.replace("| UI-01 | `TopActionBar`, `NoteCard` |", "| UI-01 | `TopActionBar` |"))
PY
expect_fail "UI plan stage UI-01 reused components differ from UI_contract.md" harness-planning implementation-plan .scratch/2026-11-09-share-expiry

write_feature_plans
python3 - "$W/test-plan.md" <<PY
import sys
p = sys.argv[1]; t = open(p).read()
open(p, "w").write(t.replace("${APP_TARGET}/ReviewPreviews/ShareInviteReviewPreviews.swift", "${APP_TARGET}/ShareInvitePreviews.swift"))
PY
expect_fail "review capture must be ${APP_TARGET}/…/ReviewPreviews/" harness-planning implementation-plan .scratch/2026-11-09-share-expiry

write_feature_plans
expect_pass bug-fixing testing .scratch/2026-11-09-share-expiry

# ------------------------------------------------------------ UI conformance review
mkdir -p "$ROOT/${APP_TARGET}/Views" "$ROOT/${APP_TARGET}/ReviewPreviews" "$ROOT/${UNIT_TEST_TARGET}" "$W/evidence/ui"
printf 'import SwiftUI\n\nstruct ShareInviteScreen: View {\n    var body: some View {\n        TopActionBar(title: "Share")\n        NoteCard(note: note)\n    }\n}\n' \
  > "$ROOT/${APP_TARGET}/Views/ShareInviteScreen.swift"
printf 'import SwiftUI\n\n#if DEBUG\n#Preview("invite-expiry-selected") {\n    ShareInviteScreen()\n}\n#endif\n' \
  > "$ROOT/${APP_TARGET}/ReviewPreviews/ShareInviteReviewPreviews.swift"
printf 'import XCTest\n\nfinal class ShareInviteStructureTest: XCTestCase {}\n' > "$ROOT/${UNIT_TEST_TARGET}/ShareInviteStructureTest.swift"
png "$W/evidence/ui/invite-expiry-selected.png" 780 1688
mkdir -p "$W/evidence/ui/compare"
png "$W/evidence/ui/compare/invite-expiry-selected.png" 1600 1688
touch -t 203001010000 "$W/evidence/ui/compare/invite-expiry-selected.png"  # future mtime: never older than its inputs
printf '### invite-expiry-selected\n\nNone\n' > "$W/evidence/ui/compare/findings.md"
write_report() {  # $1 decision
  cat > "$W/ui_verification.json" <<JSON
{
  "version": 1,
  "capture": {"renderer": "robolectric", "density": "xhdpi", "theme": "light", "locale": "en-US", "font_scale": 1.0},
  "build_and_static_checks": {"assembleDebug": "PASS", "compose_rules": "PASS"},
  "state_results": [{
    "screen": "Share Invite", "state_id": "invite-expiry-selected",
    "design_image": "design/share-invite.png",
    "review_capture": "evidence/ui/invite-expiry-selected.png",
    "comparison_image": "evidence/ui/compare/invite-expiry-selected.png",
    "review_capture_test": "${APP_TARGET}/ReviewPreviews/ShareInviteReviewPreviews.swift#invite-expiry-selected",
    "structural_check": "${UNIT_TEST_TARGET}/ShareInviteStructureTest.swift#expirySelected",
    "structural_result": "PASS", "reused_components": ["TopActionBar", "NoteCard"],
    "review_decision": "$1", "approved_by": "user", "approved_on": "2026-11-09",
    "review_notes": "Font rasterization differs; accepted.", "result": "PASS"
  }]
}
JSON
}
write_report approved
expect_pass bug-fixing ui-verification .scratch/2026-11-09-share-expiry

write_report changes-requested
expect_fail "cannot PASS without an approved review" bug-fixing ui-verification .scratch/2026-11-09-share-expiry

write_report approved
png "$W/evidence/ui/invite-expiry-selected.png" 1080 1080
expect_fail "was not rendered at the contract viewport 390x844" bug-fixing ui-verification .scratch/2026-11-09-share-expiry
png "$W/evidence/ui/invite-expiry-selected.png" 780 1688

printf 'import SwiftUI\n\nstruct ShareInviteScreen: View {\n    var body: some View {\n        TopActionBar(title: "Share")\n    }\n}\n' \
  > "$ROOT/${APP_TARGET}/Views/ShareInviteScreen.swift"
expect_fail "lists NoteCard, but no UI file in the plan's Project Structure calls it" bug-fixing ui-verification .scratch/2026-11-09-share-expiry

# ------------------------------------------------------------ bug lane (current layout)
# A bug fix writes implementation-plan.md (Root Cause & Reproduction with the Reproduction Test, and
# ## Verification) and summary.md only; three gates record its receipts.
mkdir -p "$ROOT/${UNIT_TEST_TARGET}"
printf 'import Testing\n\nstruct ShareCrashTest {\n    @Test\n    func opensShareForNullNote() {}\n}\n' > "$ROOT/${UNIT_TEST_TARGET}/ShareCrashTest.swift"
cat > "$B/implementation-plan.md" <<MD
# Implementation Plan — Share crash

**Feature ID**: \`fix-share-crash\`
**Lane**: single

## Product Requirements

| Artifact | Capability file | Requirement IDs | Approved SHA-256 | Approved by / date |
|---|---|---|---|---|
| none — restores FR-001 | \`docs/product/requirements/note-sharing.md\` | FR-001 | N/A | N/A |

## Root Cause & Reproduction

- **Violated requirement**: \`note-sharing.md#FR-001\` / \`AC-001\`
- **Root cause**: ShareViewModel dereferences a null note.

### Reproduction Test

- File: \`${UNIT_TEST_TARGET}/ShareCrashTest.swift\`
- Test name: \`opensShareForNullNote\`
- Run result: FAILED — crash unwrapping a nil note in ShareViewModel

$(rules "Not applicable — no UI change")

## Verification

- **Reproduction test**: turns GREEN with the fix.
- **Related existing tests**: ShareViewModelTest.
MD
expect_fail "no 'summary.md'" bug-fixing bug-reproduction .scratch/2026-11-09-fix-share-crash
printf '# Summary\n\n**Type**: bugfix\n' > "$B/summary.md"
expect_pass bug-fixing bug-reproduction .scratch/2026-11-09-fix-share-crash
grep -q '"stage": "Root Cause & Reproduction"' "$B/evidence/stage-receipts.jsonl" ||
  fail_test "bug-reproduction must record the Root Cause & Reproduction receipt"
expect_fail "folded into the bug-reproduction gate" bug-fixing bug-context .scratch/2026-11-09-fix-share-crash
expect_pass bug-fixing analyze .scratch/2026-11-09-fix-share-crash
expect_pass bug-fixing implementation-plan .scratch/2026-11-09-fix-share-crash
grep -q '"stage": "Fix Plan Approval"' "$B/evidence/stage-receipts.jsonl" ||
  fail_test "implementation-plan must record the Fix Plan Approval receipt"
expect_pass bug-fixing testing .scratch/2026-11-09-fix-share-crash
[ ! -e "$B/test-plan.md" ] || fail_test "a current-layout bug fix must not need test-plan.md"

python3 - "$B/implementation-plan.md" <<'PY'
import sys
p = sys.argv[1]; t = open(p).read()
open(p, "w").write(t.replace("Run result: FAILED", "Run result: PASSED"))
PY
expect_fail "reproduction result must record FAILED or RED evidence" bug-fixing bug-reproduction .scratch/2026-11-09-fix-share-crash
python3 - "$B/implementation-plan.md" <<'PY'
import sys
p = sys.argv[1]; t = open(p).read()
open(p, "w").write(t.replace("\n## Verification\n", "\n## Notes\n"))
PY
expect_fail "is missing '## Verification'" bug-fixing analyze .scratch/2026-11-09-fix-share-crash

# ------------------------------------------------------------ bug lane (legacy test-plan.md workspace)
rm -f "$B/evidence/stage-receipts.jsonl"
printf '# Summary\n\n| Stage | Status |\n|---|---|\n| Bug Reproduction | RED |\n' > "$B/summary.md"
cat > "$B/test-plan.md" <<MD
# Test Plan — Share crash

## Rule Applicability Test Mapping

Canonical decisions: [\`implementation-plan.md#rule-applicability\`](implementation-plan.md#rule-applicability).

| Required Rule ID | Planned verification |
|---|---|
| ARCH | review |
| IMPL | TC-01 |
| TEST | TC-01 |

## Reproduction Test *(bug-fixing lane only; written in the bug-reproduction stage)*

- File: \`${UNIT_TEST_TARGET}/ShareCrashTest.swift\`
- Test name: \`opensShareForNullNote\`
- Run result: FAILED — crash unwrapping a nil note in ShareViewModel

## Acceptance Test Cases

| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |
|---|---|---|---|---|---|---|---|
| TC-01 | AC-001 | JVM unit | \`${UNIT_TEST_TARGET}/ShareCrashTest.swift#opensShareForNullNote\` | N/A — no API | Given null note | Shared Users opens | \`xcodebuild test -project ${APP_TARGET}.xcodeproj -scheme ${APP_TARGET} -only-testing:${UNIT_TEST_TARGET}/ShareCrashTest\` |
MD
expect_pass bug-fixing bug-context .scratch/2026-11-09-fix-share-crash
expect_pass bug-fixing bug-reproduction .scratch/2026-11-09-fix-share-crash
grep -q '"stage": "Bug Reproduction"' "$B/evidence/stage-receipts.jsonl" ||
  fail_test "a legacy workspace keeps its Bug Reproduction receipt"

# ------------------------------------------------------------ sliced feature, planned on or after 2026-12-08
# The plan owns Slices and the Verification Strategy; tasks.md holds outcome tasks; there is no
# test-plan.md or feature_list.json; slice tests are written later in summary.md.
setup_project
write_ui_contract '`TopActionBar`, `NoteCard`' complete
printf '%s\n' '' '## User Scenarios' '' '### US-1 — Owner sets an expiry (Priority: P1)' '' \
  '**Independent Test**: Invite with a 7-day expiry.' '**Requirements**: note-sharing.md#FR-002' >> "$W/intent.md"
write_feature_plans
rm "$W/test-plan.md"
python3 - "$W/implementation-plan.md" <<'PY'
import sys
p = sys.argv[1]; t = open(p).read()
t = t.replace("**Lane**: single", "**Lane**: sliced")
t = t.replace("## Delivery\n\nSingle lane.\n", """## Slices

| Slice | Title | Priority | Depends on | Independent test | Affects UI | Visual verification | Journey required | Journey reason |
|---|---|---|---|---|---|---|---|---|
| US-1 | Owner sets an expiry | 1 | none | Invite with a 7-day expiry | Yes | Yes | No | Same screen |

## Verification Strategy

### Rule Verification

| Required Rule ID | Planned verification |
|---|---|
| ARCH | review |
| IMPL | acceptance tests |
| TEST | acceptance tests |
| SUI | UI-01 conformance review |

### Acceptance Coverage

| Source requirement | Capability file | Requirement summary | User story | Test layer | Handling |
|---|---|---|---|---|---|
| FR-002 | `note-sharing.md` | Expiry choice | US-1 | JVM integration | In scope |
| AC-002 | `note-sharing.md` | Row shows expiry | US-1 | JVM integration | In scope |

## Platform Capability & Environment Contract

- **Platform-bound**: No — standard UI only
""")
open(p, "w").write(t)
PY
printf '%s\n' '# Tasks — share-expiry' '' '## US-1 — Owner sets an expiry' '' \
  '- [ ] T001 [SUI] Owners pick an invitation expiry (AC-002)' > "$W/tasks.md"
sed -i.bak 's/| share-expiry | Expiring invitations |\(.*\)| single lane |/| share-expiry | Expiring invitations |\1| sliced lane |/' "$ROOT/docs/product/product.md"
rm -f "$ROOT/docs/product/product.md.bak"
expect_pass harness-planning analyze .scratch/2026-11-09-share-expiry
expect_pass harness-planning implementation-plan .scratch/2026-11-09-share-expiry

printf '# Test Plan\n' > "$W/test-plan.md"
expect_fail "remove test-plan.md" harness-planning implementation-plan .scratch/2026-11-09-share-expiry
rm "$W/test-plan.md"
mv "$W/tasks.md" "$W/tasks.keep"
expect_fail "tasks.md" harness-planning implementation-plan .scratch/2026-11-09-share-expiry
mv "$W/tasks.keep" "$W/tasks.md"

expect_fail "has no '## Slice US-1' section" sliced-lane-generator orient .scratch/2026-11-09-share-expiry US-1
printf '\n## Slice US-1\n\nContext Provenance: plan hash recorded at slice start.\n' >> "$W/summary.md"
expect_pass sliced-lane-generator orient .scratch/2026-11-09-share-expiry US-1

echo "PASS: stage artifacts contract (API update, UI API update, bug fix, sliced feature without test-plan.md)"
