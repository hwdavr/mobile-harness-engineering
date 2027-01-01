#!/usr/bin/env bash
# Contract test for the analyze gate (check-spec-plan-consistency.sh): sliced lane (every feature) and
# single-change plans (bug fix, API update).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VALIDATOR="$SCRIPT_DIR/../check-spec-plan-consistency.sh"
FIXTURE_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/spec-plan-consistency-test.XXXXXX")
FEATURE_ID="share-expiry"
FEATURE_DIR="$FIXTURE_ROOT/.scratch/2026-11-09-$FEATURE_ID"
CAPABILITY="$FIXTURE_ROOT/docs/product/requirements/note-sharing.md"
INTENT="$FEATURE_DIR/intent.md"
LEGACY_DESIGN="$FEATURE_DIR/design.md"  # workspaces written before 2026-12-08 only
DELTA="$FEATURE_DIR/specs/note-sharing.md"
trap 'rm -rf "$FIXTURE_ROOT"' EXIT

fail_test() { echo "FAIL: $1" >&2; exit 1; }
run_validator() { bash "$VALIDATOR" "$FEATURE_DIR" --project-root "$FIXTURE_ROOT"; }

expect_success() {
  local output
  output=$(run_validator 2>&1) || { echo "$output" >&2; fail_test "$1"; }
}

expect_failure() {
  local expected="$1" output
  if output=$(run_validator 2>&1); then
    fail_test "validator accepted a fixture that should report: $expected"
  fi
  printf '%s\n' "$output" | grep -Fq -- "$expected" || { echo "$output" >&2; fail_test "missing report: $expected"; }
}

replace() { python3 - "$1" "$2" "$3" <<'PY'
import sys
path, old, new = sys.argv[1:]
text = open(path, encoding="utf-8").read()
assert old in text, f"fixture text not found: {old}"
open(path, "w", encoding="utf-8").write(text.replace(old, new, 1))
PY
}

artifact_hash() {  # $1 = path; intent.md ignores its **Status** line
  python3 - "$SCRIPT_DIR/.." "$1" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import spec_change
print(spec_change.artifact_hash(Path(sys.argv[2])))
PY
}

legacy_design_row() {
  [ -f "$LEGACY_DESIGN" ] || return 0
  printf '| `design.md` | — | — | `%s` | user, 2026-11-09 |\n' "$(artifact_hash "$LEGACY_DESIGN")"
}

rule_rows() {
  cat <<'MD'
## Rule Applicability

| Rule ID | Rule document | Decision | Feature-specific trigger or reason | Planned work and evidence |
|---|---|---|---|---|
| ARCH | `android-architecture.md` | Required | layers | review |
| IMPL | `implementation-rules.md` | Required | behavior | tests |
| TEST | `testing-strategy.md` | Required | tests | acceptance tests |
| SUI | `compose-rules.md` | Required | picker | review capture |
| L10N | `localization-rules.md` | Required | copy | strings |
| NAV | `navigation-rules.md` | Not applicable — no route change | | |
| API | `api-contract-rules.md` | Required | expiry field | contract |
| OBS | `observability.md` | Not applicable — no new async boundary | | |
| ANL | `analytics-rules.md` | Not applicable — analytics: none | | |
| SEC | `android-security.md` | Not applicable — no auth or storage change | | |
MD
}

write_plan() {  # $1 = lane
  cat > "$FEATURE_DIR/implementation-plan.md" <<MD
# Implementation Plan — Expiring share invitations

**Feature ID**: \`$FEATURE_ID\`
**Workflow**: harness-planning
**Lane**: $1

## Product Requirements

| Artifact | Capability file | Requirement IDs | Approved SHA-256 | Approved by / date |
|---|---|---|---|---|
| \`intent.md\` | — | SC-001 | \`$(artifact_hash "$INTENT")\` | user, 2026-11-09 |
$(legacy_design_row)
| \`specs/note-sharing.md\` | \`docs/product/requirements/note-sharing.md\` | ADDED FR-002, FR-003 | \`$(artifact_hash "$DELTA")\` | user, 2026-11-09 |

$(rule_rows)
MD
}

write_capability() {  # $1 = user-scenarios markdown (empty = single lane)
  rm -rf "$FIXTURE_ROOT/docs" "$FIXTURE_ROOT/.scratch"
  mkdir -p "$FEATURE_DIR/specs" "$(dirname "$CAPABILITY")"
  cat > "$CAPABILITY" <<'MD'
# Note Sharing & Access Control

**Capability ID**: `note-sharing`

## Requirements

### Requirement: FR-001 Open sharing for an editable note
The app SHALL open the Shared Users screen when Share is selected.

#### Scenario: AC-001 Share an editable note
- **GIVEN** an editable note
- **WHEN** Share is selected
- **THEN** Shared Users opens
MD
  cat > "$INTENT" <<'MD'
# share-expiry — Expiring share invitations

**Author**: owner
**Status**: Approved — user, 2026-11-09
**Input**: "Let invitations expire"

## Problem

Invitations never expire.

## Proposed Outcome

- Owners choose an invitation expiry.

**Success criteria**
- **SC-001**: An owner sets an expiry in under 10 seconds.
MD
  cat >> "$INTENT" <<MD
$1
## Product Decisions

| Decision | Chosen | Alternatives considered | Reason |
|---|---|---|---|
| Expiry choices | 1, 7, 30 days | free date | fewer taps |
MD
  cat > "$DELTA" <<'MD'
# Note Sharing — delta

## ADDED Requirements

### Requirement: FR-002 Invitation expiry
The app SHALL let users choose an invitation expiry of 1, 7, or 30 days.

#### Scenario: AC-002 Choose an expiry
- **GIVEN** the invite screen
- **WHEN** the owner picks 7 days and sends
- **THEN** the pending row shows the expiry

### Requirement: FR-003 Expired invitation state
The app SHALL show an expired invitation as Expired.

#### Scenario: AC-003 Expired row
- **GIVEN** an invitation past its expiry
- **WHEN** Shared Users loads
- **THEN** the row shows Expired
MD
}

acceptance_header='| Test ID | Covers AC | Test layer | Test file and method | Shared scenario(s) | Setup and action | Required assertions | Exact command |
|---|---|---|---|---|---|---|---|'

write_single() {  # a single-change plan: bug fix (or API update); features are sliced
  write_capability ""
  printf '%s\n' '# Summary' '' '**Type**: bugfix' > "$FEATURE_DIR/summary.md"
  write_plan single
  cat > "$FEATURE_DIR/test-plan.md" <<MD
# Test Plan — Expiring share invitations

## Acceptance Test Cases

$acceptance_header
| TC-01 | AC-002 | JVM integration | \`ShareInviteIntegrationTest.kt#expiry\` | N/A — no API | Given invite | Row shows expiry | \`./gradlew testDebugUnitTest\` |
| TC-02 | AC-003 | JVM integration | \`SharedUsersIntegrationTest.kt#expired\` | N/A — no API | Given expired | Row shows Expired | \`./gradlew testDebugUnitTest\` |

## Rule Applicability Test Mapping

| Required Rule ID | Planned verification |
|---|---|
| ARCH | review |
| IMPL | TC-01 |
| TEST | acceptance tests |
| SUI | review capture |
| L10N | strings check |
| API | contract test |

## Layer Selection

JVM only.
MD
}

write_sliced() {
  write_capability "
## User Scenarios

### US-1 — Owner sets an expiry (Priority: P1)

**Independent Test**: Invite with a 7-day expiry.
**Requirements**: note-sharing.md#FR-002

### US-2 — Owner sees expired invitations (Priority: P2)

**Independent Test**: Load an expired invitation.
**Requirements**: note-sharing.md#FR-003
"
  write_plan sliced
  cat > "$FEATURE_DIR/test-plan.md" <<MD
# Test Plan — Expiring share invitations

## Rule Applicability Test Mapping

| Required Rule ID | Planned verification |
|---|---|
| ARCH | review |
| IMPL | TC-01 |
| TEST | acceptance tests |
| SUI | review capture |
| L10N | strings check |
| API | contract test |

## Acceptance Test Cases

### US-1 — Owner sets an expiry

$acceptance_header
| TC-US-1-01 | AC-002 | JVM integration | \`ShareInviteIntegrationTest.kt#expiry\` | N/A — no API | Given invite | Row shows expiry | \`./gradlew testDebugUnitTest\` |

### US-2 — Owner sees expired invitations

$acceptance_header
| TC-US-2-01 | AC-003 | JVM integration | \`SharedUsersIntegrationTest.kt#expired\` | N/A — no API | Given expired | Row shows Expired | \`./gradlew testDebugUnitTest\` |

## Spec Coverage Matrix *(sliced lane only)*

| Source requirement | Capability file | Requirement summary | User story | Primary acceptance test | Handling |
|---|---|---|---|---|---|
| FR-002 | \`note-sharing.md\` | Expiry choice | US-1 | TC-US-1-01 | In scope |
| AC-002 | \`note-sharing.md\` | Row shows expiry | US-1 | TC-US-1-01 | In scope |
| FR-003 | \`note-sharing.md\` | Expired state | US-2 | TC-US-2-01 | In scope |
| AC-003 | \`note-sharing.md\` | Row shows Expired | US-2 | TC-US-2-01 | In scope |
| SC-001 | \`intent.md\` | Under 10 seconds | US-1 | TC-US-1-01 | In scope |

## Production Journey Planning Contract *(sliced lane only)*

| User story | Journey required | Journey reason | Journey acceptance test ID | Production entry point | Planned test file and method | User actions | Return boundary | Post-return assertion |
|---|---|---|---|---|---|---|---|---|
| US-1 | No | Same screen | N/A | N/A | N/A | N/A | N/A | N/A |
| US-2 | No | Same screen | N/A | N/A | N/A | N/A | N/A | N/A |
MD
  cat > "$FEATURE_DIR/tasks.md" <<'MD'
# Tasks — Expiring share invitations

## Slices

| Slice | Delivers | Requirements | Tasks | Depends on | Acceptance tests |
|---|---|---|---|---|---|
| US-1 | Owner sets an expiry | `note-sharing.md#FR-002` | T001–T003 | none | `TC-US-1-01` |
| US-2 | Owner sees expired invitations | `note-sharing.md#FR-003` | T004, T005 | US-1 | `TC-US-2-01` |

## US-1: Owner sets an expiry (Priority: P1)

**Slice**: `US-1` in `feature_list.json`

### Prerequisites

- [ ] T001 [US-1] [L10N] Add expiry strings in `app/src/main/res/values/strings.xml`

### Implementation

- [ ] T002 [US-1] [API] Add expiry to invite state in `ShareInviteViewModel.kt`

### Tests

- [ ] T003 [P] [US-1] Test expiry state in `ShareInviteViewModelTest.kt`

## US-2: Owner sees expired invitations (Priority: P2)

**Slice**: `US-2` in `feature_list.json`

### Implementation

- [ ] T004 [US-2] [SUI] Map expired status in `ShareUiModels.kt`

### Final checks

- [ ] T005 [US-2] Run ktlintCheck and detekt
MD
  cat > "$FEATURE_DIR/feature_list.json" <<'JSON'
{
  "features": [
    {"id": "US-1", "acceptance_test_ids": ["TC-US-1-01"], "production_journey": {"required": false},
     "tasks": [
       {"id": "T001", "title": "Expiry strings", "file": "app/src/main/res/values/strings.xml", "done": false},
       {"id": "T002", "title": "Invite state", "file": "ShareInviteViewModel.kt", "done": false},
       {"id": "T003", "title": "State test", "file": "ShareInviteViewModelTest.kt", "done": false}]},
    {"id": "US-2", "acceptance_test_ids": ["TC-US-2-01"], "production_journey": {"required": false},
     "tasks": [
       {"id": "T004", "title": "Expired status", "file": "ShareUiModels.kt", "done": false},
       {"id": "T005", "title": "Quality checks", "file": "app/build.gradle.kts", "done": false}]}
  ]
}
JSON
}


# A feature that does not split is one slice (US-1) in the sliced lane.
write_one_slice() {
  write_sliced
  python3 - "$FEATURE_DIR" <<'PY1'
import json, re, sys
from pathlib import Path
d = Path(sys.argv[1])
intent = (d / "intent.md").read_text()
intent = re.sub(r"\n### US-2 .*?(?=\n## |\Z)", "\n", intent, flags=re.S)
intent = intent.replace("**Requirements**: note-sharing.md#FR-002", "**Requirements**: note-sharing.md#FR-002, note-sharing.md#FR-003")
(d / "intent.md").write_text(intent)
tp = (d / "test-plan.md").read_text()
tp = re.sub(r"### US-2 — Owner sees expired invitations\n\n.*?\n\| TC-US-2-01 [^\n]*\n\n", "", tp, flags=re.S)
tp = tp.replace("| TC-US-1-01 | AC-002 | JVM integration | `ShareInviteIntegrationTest.kt#expiry` | N/A — no API | Given invite | Row shows expiry | `./gradlew testDebugUnitTest` |",
                "| TC-US-1-01 | AC-002 | JVM integration | `ShareInviteIntegrationTest.kt#expiry` | N/A — no API | Given invite | Row shows expiry | `./gradlew testDebugUnitTest` |\n"
                "| TC-US-1-02 | AC-003 | JVM integration | `SharedUsersIntegrationTest.kt#expired` | N/A — no API | Given expired | Row shows Expired | `./gradlew testDebugUnitTest` |")
tp = tp.replace("| US-2 | TC-US-2-01 |", "| US-1 | TC-US-1-02 |")
tp = tp.replace("| US-2 | No | Same screen | N/A | N/A | N/A | N/A | N/A | N/A |\n", "")
(d / "test-plan.md").write_text(tp)
tasks = (d / "tasks.md").read_text()
tasks = tasks.replace("| US-1 | Owner sets an expiry | `note-sharing.md#FR-002` | T001–T003 | none | `TC-US-1-01` |",
                      "| US-1 | Owner sets an expiry | `note-sharing.md#FR-002`, `note-sharing.md#FR-003` | T001–T005 | none | `TC-US-1-01`, `TC-US-1-02` |")
tasks = re.sub(r"\| US-2 \|[^\n]*\n", "", tasks)
tasks = re.sub(r"## US-2: [^\n]*\n\n\*\*Slice\*\*: [^\n]*\n\n", "", tasks)
tasks = tasks.replace("[US-2]", "[US-1]")
(d / "tasks.md").write_text(tasks)
fl = json.loads((d / "feature_list.json").read_text())
first, second = fl["features"]
first["acceptance_test_ids"] += ["TC-US-1-02"]
first["tasks"] += second["tasks"]
fl["features"] = [first]
(d / "feature_list.json").write_text(json.dumps(fl))
PY1
  write_plan sliced  # re-record the intent.md hash
}

# ---------------------------------------------------------------- single lane
write_single
expect_success "validator rejected a consistent single-change (bug-fix) workspace"

write_single
printf '%s\n' '# Summary' '' '**Type**: api' > "$FEATURE_DIR/summary.md"
expect_failure "the single lane is retired for features"

write_single
rm "$FEATURE_DIR/summary.md"
expect_failure "the single lane is retired for features"

write_single
printf '%s\n' '# Summary' '' '**Type**: feature' > "$FEATURE_DIR/summary.md"
expect_failure "the single lane is retired for features"

write_one_slice
expect_success "validator rejected a consistent one-slice sliced-lane feature"

write_single
replace "$DELTA" "1, 7, or 30 days" "1, 7, 30, or 90 days"
expect_failure "specs/note-sharing.md changed after approval"

write_single
replace "$INTENT" "Invitations never expire." "Invitations never expire, ever."
expect_failure "intent.md changed after approval"

# Approval and archiving flip intent.md **Status** without changing its recorded hash.
write_single
replace "$INTENT" "**Status**: Approved — user, 2026-11-09" "**Status**: Archived — 2026-11-10"
expect_success "an archived intent must keep its approved hash"
python3 "$SCRIPT_DIR/../archive-change.py" "$FEATURE_DIR" --project-root "$FIXTURE_ROOT" >/dev/null 2>&1 && fail_test "archive must refuse an already archived intent"
replace "$INTENT" "**Status**: Archived — 2026-11-10" "**Status**: Approved — user, 2026-11-09"
python3 "$SCRIPT_DIR/../archive-change.py" "$FEATURE_DIR" --project-root "$FIXTURE_ROOT" >/dev/null || fail_test "archive rejected an approved change"
expect_success "the analyze gate must still pass after the deltas are archived"

write_single
replace "$DELTA" "1, 7, or 30 days." "1, 7, or 30 days [NEEDS CLARIFICATION: custom?]."
write_plan single
expect_failure "still contains [NEEDS CLARIFICATION] markers"

write_single
replace "$INTENT" "**Status**: Approved — user, 2026-11-09" "**Status**: Clarified"
write_plan single
expect_failure "**Status** is not Approved"

# --pre-approval: a clarified block with no recorded hash can be analyzed before approval.
write_single
replace "$INTENT" "**Status**: Approved — user, 2026-11-09" "**Status**: Clarified"
python3 - "$FEATURE_DIR/implementation-plan.md" <<'PY2'
import re, sys
p = sys.argv[1]
text = open(p, encoding="utf-8").read()
open(p, "w", encoding="utf-8").write(re.sub(r"`[0-9a-f]{64}`", "`<64 hex characters>`", text))
PY2
bash "$VALIDATOR" "$FEATURE_DIR" --project-root "$FIXTURE_ROOT" --pre-approval >/dev/null ||
  fail_test "pre-approval analysis rejected a clarified, unhashed change"
expect_failure "approved SHA-256 is not recorded"
replace "$FEATURE_DIR/test-plan.md" "| TC-02 | AC-003 |" "| TC-02 | AC-002 |"
if bash "$VALIDATOR" "$FEATURE_DIR" --project-root "$FIXTURE_ROOT" --pre-approval >/dev/null 2>&1; then
  fail_test "pre-approval analysis must still enforce acceptance coverage"
fi

write_single
replace "$DELTA" "### Requirement: FR-002 Invitation expiry" "### Requirement: FR-001 Invitation expiry"
write_plan single
expect_failure "ADDED FR-001 already exists in docs/product/requirements/note-sharing.md"

write_single
replace "$DELTA" "#### Scenario: AC-002 Choose an expiry" "#### Scenario: AC-001 Choose an expiry"
write_plan single
expect_failure "ADDED scenario AC-001 already exists"

write_single
replace "$DELTA" "## ADDED Requirements" "## MODIFIED Requirements"
write_plan single
expect_failure "FR-002 is not a '### Requirement:' in docs/product/requirements/note-sharing.md"

write_single
replace "$DELTA" "The app SHALL show an expired" "The app shows an expired"
write_plan single
expect_failure "ADDED FR-003 must state its behavior with SHALL"

write_single
rm "$INTENT"
expect_failure "missing intent.md"

# A legacy workspace (before 2026-12-08) keeps its stories and lane in design.md, approved with a hash.
write_single
printf '%s\n' '# share-expiry — Design' '' '**Lane**: single' > "$LEGACY_DESIGN"
expect_failure "needs a \`design.md\` row"
write_plan single
expect_success "validator rejected a consistent legacy workspace with design.md"

write_single
replace "$FEATURE_DIR/implementation-plan.md" "| \`specs/note-sharing.md\` |" "| \`specs/other.md\` |"
expect_failure "needs a \`specs/note-sharing.md\` row"

write_single
printf '%s\n' '# share-expiry — Design' '' '**Lane**: sliced' > "$LEGACY_DESIGN"
write_plan single
expect_failure "design.md makes the change sliced, but implementation-plan.md declares single"

write_single
printf '%s\n' '' '## User Scenarios' '' '### US-1 — Owner sets an expiry (Priority: P1)' '' \
  '**Requirements**: note-sharing.md#FR-002, note-sharing.md#FR-003' >> "$INTENT"
write_plan single
expect_failure "intent.md makes the change sliced, but implementation-plan.md declares single"

write_single
replace "$FEATURE_DIR/test-plan.md" "| TC-02 | AC-003 |" "| TC-02 | AC-002 |"
expect_failure "test-plan.md has no acceptance test covering note-sharing.md#AC-003"

write_single
replace "$FEATURE_DIR/test-plan.md" "| TC-02 | AC-003 |" "| TC-02 | AC-003, AC-099 |"
expect_failure "TC-02 cites AC-099, which no listed capability file or delta defines"

write_single
replace "$FEATURE_DIR/test-plan.md" "| TC-02 | AC-003 |" "| TC-02 | none |"
expect_failure "TC-02 does not name the AC-### it covers"

write_single
replace "$FEATURE_DIR/implementation-plan.md" "| NAV | \`navigation-rules.md\` | Not applicable — no route change |" "| NAV | \`navigation-rules.md\` | N/A |"
expect_failure "NAV has an unsupported decision"

write_single
echo '{"features": []}' > "$FEATURE_DIR/feature_list.json"
expect_failure "single lane does not use feature_list.json"

write_single
replace "$FEATURE_DIR/test-plan.md" "## Acceptance Test Cases" "## Acceptance Test Cases

### US-1 — Grouped"
expect_failure "single lane keeps one flat '## Acceptance Test Cases' table"

# Without test-plan.md the bug fix uses the current layout: the plan must hold the Reproduction
# Test and ## Verification.
write_single
rm "$FEATURE_DIR/test-plan.md"
expect_failure "implementation-plan.md is missing '## Root Cause & Reproduction'"

write_sliced
write_plan single
expect_failure "single lane must not define user stories"

# ---------------------------------------------------------------- sliced lane
write_sliced
expect_success "validator rejected a consistent sliced-lane workspace"

python3 - "$FEATURE_DIR/test-plan.md" <<'PY'
from pathlib import Path
import re
import sys

plan = Path(sys.argv[1])
contents = plan.read_text()
for heading in ("Acceptance Test Cases", "Production Journey Planning Contract"):
    pattern = rf"^## {heading}[^\n]*\n(.*?)(?=^## |\Z)"
    contents = re.sub(
        pattern,
        lambda match: "".join(f"## {heading} — {platform}\n{match[1]}\n" for platform in ("android", "ios")),
        contents,
        flags=re.M | re.S,
    )
plan.write_text(contents)
PY
expect_success "validator rejected a consistent cross-platform sliced-lane workspace"

python3 - "$FEATURE_DIR/test-plan.md" <<'PY'
from pathlib import Path
import sys

plan = Path(sys.argv[1])
before, heading, after = plan.read_text().partition("## Acceptance Test Cases — ios")
plan.write_text(before + heading + after.replace("| TC-US-2-01 |", "| TC-US-2-02 |", 1))
PY
expect_failure "Android and iOS sliced acceptance tables must cover the same test IDs, stories, and criteria"

write_sliced
replace "$FEATURE_DIR/test-plan.md" "| AC-003 | \`note-sharing.md\` | Row shows Expired | US-2 | TC-US-2-01 | In scope |" ""
expect_failure "test-plan.md Spec Coverage Matrix is missing note-sharing.md#AC-003"

# An AC no acceptance test covers fails, unless the approved matrix marks it out of scope with a reason.
uncover_ac003() { python3 - "$FEATURE_DIR/test-plan.md" "$1" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1]); t = p.read_text().replace("| TC-US-2-01 | AC-003 |", "| TC-US-2-01 | AC-002 |")
t = t.replace("| AC-003 | `note-sharing.md` | Row shows Expired | US-2 | TC-US-2-01 | In scope |",
              "| AC-003 | `note-sharing.md` | Row shows Expired | US-2 | Manual | " + sys.argv[2] + " |")
p.write_text(t)
PY
}
write_sliced
uncover_ac003 "In scope"
expect_failure "test-plan.md has no acceptance test covering note-sharing.md#AC-003"
write_sliced
uncover_ac003 "Out of scope"
expect_failure "test-plan.md has no acceptance test covering note-sharing.md#AC-003"
write_sliced
uncover_ac003 "Out of scope — verified manually"
expect_success "an AC the approved matrix marks out of scope must not need an acceptance test"

write_sliced
replace "$FEATURE_DIR/test-plan.md" "| SC-001 | \`intent.md\` | Under 10 seconds | US-1 | TC-US-1-01 |" "| SC-001 | \`intent.md\` | Under 10 seconds | US-1 | TC-US-2-01 |"
expect_failure "test TC-US-2-01 belongs to US-2, not US-1"

write_sliced
replace "$FEATURE_DIR/test-plan.md" "### US-2 — Owner sees expired invitations" "### Other"
expect_failure "has no '### US-2' subsection"

write_sliced
replace "$FEATURE_DIR/feature_list.json" '"acceptance_test_ids": ["TC-US-2-01"]' '"acceptance_test_ids": []'
expect_failure "US-2 is missing acceptance test TC-US-2-01"

write_sliced
replace "$FEATURE_DIR/feature_list.json" '"acceptance_test_ids": ["TC-US-1-01"], "production_journey": {"required": false}' '"acceptance_test_ids": ["TC-US-1-01"], "production_journey": {"required": true}'
expect_failure "production_journey.required disagrees with test-plan.md"

write_sliced
replace "$FEATURE_DIR/tasks.md" "- [ ] T003 [P] [US-1]" "- [ ] T003 [P] [US-3]"
expect_failure "T003 is in the US-1 section but labelled US-3"

write_sliced
replace "$FEATURE_DIR/tasks.md" "- [ ] T003 [P]" "- [ ] T002 [P]"
expect_failure "tasks.md reuses task ID T002"

write_sliced
replace "$FEATURE_DIR/tasks.md" '**Slice**: `US-2` in `feature_list.json`' ''
expect_failure "must declare '**Slice**: \`US-2\`'"

# Required rules become planned work, a planned verification, and (sliced) a tagged task.
write_single
replace "$FEATURE_DIR/implementation-plan.md" "| SUI | \`compose-rules.md\` | Required | picker | review capture |" "| SUI | \`compose-rules.md\` | Required | picker | |"
expect_failure "SUI is Required but has no planned work and evidence"

write_single
replace "$FEATURE_DIR/test-plan.md" "| L10N | strings check |" ""
expect_failure "no planned verification for Required rule L10N"

write_single
replace "$FEATURE_DIR/test-plan.md" "| API | contract test |" "| API | <test IDs, planned command, review check, or verification gap> |"
expect_failure "no planned verification for Required rule API"

write_sliced
replace "$FEATURE_DIR/tasks.md" "[US-1] [L10N] Add expiry strings" "[US-1] Add expiry strings"
expect_failure "tasks.md has no task tagged [L10N] for Required rule L10N"

write_sliced
replace "$FEATURE_DIR/tasks.md" "[US-2] [SUI] Map" "[US-2] [NAV] Map"
expect_failure "T004 is tagged [NAV], but Rule Applicability does not mark NAV Required"

# Tasks belong to exactly one slice; Prerequisites / Final checks sit in one slice each.
write_sliced
replace "$FEATURE_DIR/tasks.md" "- [ ] T004 [US-2] [SUI] Map" "- [ ] T004 [SUI] Map"
expect_failure "T004 has no [US-n] label"

write_sliced
replace "$FEATURE_DIR/tasks.md" "### Implementation

- [ ] T004" "### Prerequisites

- [ ] T004"
expect_failure "section US-2 has '### Prerequisites'; only the first slice (US-1) may"

write_sliced
replace "$FEATURE_DIR/tasks.md" "### Tests

- [ ] T003" "### Final checks

- [ ] T003"
expect_failure "section US-1 has '### Final checks'; only the last slice (US-2) may"

write_sliced
replace "$FEATURE_DIR/tasks.md" "| T001–T003 |" "| T001–T002 |"
expect_failure "Slices table tasks for US-1 (T001, T002) do not match its section (T001, T002, T003)"

write_sliced
replace "$FEATURE_DIR/tasks.md" "## US-1: Owner sets an expiry (Priority: P1)" "- [ ] T009 [US-1] Stray task in \`Stray.kt\`

## US-1: Owner sets an expiry (Priority: P1)"
expect_failure "T009 is outside every slice section"

write_sliced
python3 - "$FEATURE_DIR/feature_list.json" <<'PY4'
import json, sys
p = sys.argv[1]
d = json.load(open(p))
d["features"][0]["tasks"] = [t for t in d["features"][0]["tasks"] if t["id"] != "T003"]
json.dump(d, open(p, "w"))
PY4
expect_failure "feature_list.json US-1 is missing task T003 from tasks.md"

write_sliced
replace "$FEATURE_DIR/feature_list.json" '"id": "T004", "title": "Expired status", "file": "ShareUiModels.kt", "done": false' '"id": "T004", "title": "Expired status", "file": "ShareUiModels.kt", "done": true'
expect_failure "T004 is done in feature_list.json but unchecked in tasks.md"

write_sliced
replace "$FEATURE_DIR/tasks.md" "- [ ] T004 [US-2]" "- [x] T004 [US-2]"
expect_failure "T004 is not done in feature_list.json but checked in tasks.md"

write_sliced
python3 - "$FEATURE_DIR/feature_list.json" <<'PY3'
import json, sys
p = sys.argv[1]
d = json.load(open(p))
del d["features"][1]["tasks"]
json.dump(d, open(p, "w"))
PY3
expect_failure "feature_list.json US-2 needs a non-empty 'tasks' array"

write_sliced
rm "$FEATURE_DIR/tasks.md"
expect_failure "required in the sliced lane"

write_sliced
replace "$INTENT" "**Requirements**: note-sharing.md#FR-003" "**Requirements**: note-sharing.md#FR-002"
write_plan sliced
expect_failure "FR-003 is not owned by any user story"

write_sliced
replace "$INTENT" "**Requirements**: note-sharing.md#FR-003" "**Requirements**: note-sharing.md#FR-009"
write_plan sliced
expect_failure "US-2 lists note-sharing.md#FR-009, which no ADDED/MODIFIED delta defines"

write_single
write_plan sliced
expect_failure "sliced lane needs at least one user story"


# ------------------------------------------- sliced lane, planned on or after 2026-12-08
# The plan owns Slices and the Verification Strategy; tasks.md holds outcome tasks; no test-plan.md
# and no feature_list.json. Slice status comes from stage receipts.
SLICE_PLAN="$SCRIPT_DIR/../lib/slice_plan.py"

write_layout_plan() {
  write_plan sliced
  cat >> "$FEATURE_DIR/implementation-plan.md" <<'MD'

## Slices

| Slice | Title | Priority | Depends on | Independent test | Affects UI | Visual verification | Journey required | Journey reason |
|---|---|---|---|---|---|---|---|---|
| US-1 | Owner sets an expiry | 1 | none | Invite with a 7-day expiry | Yes | No | No | Same screen |
| US-2 | Owner sees expired invitations | 2 | US-1 | Load an expired invitation | Yes | Yes | No | Same screen |

## Verification Strategy

### Rule Verification

| Required Rule ID | Planned verification |
|---|---|
| ARCH | review |
| IMPL | acceptance tests |
| TEST | acceptance tests |
| SUI | conformance review |
| L10N | strings check |
| API | contract test |

### Acceptance Coverage

| Source requirement | Capability file | Requirement summary | User story | Test layer | Handling |
|---|---|---|---|---|---|
| FR-002 | `note-sharing.md` | Expiry choice | US-1 | JVM integration | In scope |
| AC-002 | `note-sharing.md` | Row shows expiry | US-1 | JVM integration | In scope |
| FR-003 | `note-sharing.md` | Expired state | US-2 | JVM integration | In scope |
| AC-003 | `note-sharing.md` | Row shows Expired | US-2 | JVM integration | In scope |
| SC-001 | `intent.md` | Under 10 seconds | US-1 | Instrumented UI | In scope |

## Platform Capability & Environment Contract

- **Platform-bound**: No — no device or OS boundary
MD
}

write_slice_layout() {
  write_sliced
  rm "$FEATURE_DIR/test-plan.md" "$FEATURE_DIR/feature_list.json"
  write_layout_plan
  cat > "$FEATURE_DIR/tasks.md" <<'MD'
# Tasks — share-expiry

## US-1 — Owner sets an expiry

- [ ] T001 [L10N] [API] Owners pick a 1, 7, or 30 day expiry when inviting (AC-002)

## US-2 — Owner sees expired invitations

- [ ] T002 [SUI] Expired invitations show as Expired (AC-003)
- [ ] T003 Final checks: code quality gates and Product Document Update
MD
}

write_slice_layout
expect_success "validator rejected a consistent sliced plan without test-plan.md or feature_list.json"
python3 "$SLICE_PLAN" check "$FEATURE_DIR" --planning >/dev/null \
  || fail_test "slice_plan.py check --planning rejected a consistent plan"
python3 "$SLICE_PLAN" features "$FEATURE_DIR" | grep -Fq '"id": "US-2"' \
  || fail_test "slice_plan.py features did not render the plan's slices"

write_slice_layout
old_hash=$(artifact_hash "$INTENT")
rm "$DELTA"
python3 - "$INTENT" "$FEATURE_DIR/implementation-plan.md" <<'PY'
from pathlib import Path
import sys

intent, plan = map(Path, sys.argv[1:])
intent.write_text(intent.read_text().replace("\n", "\n\n**Mode**: rigorous\n**Kind**: refactor\n", 1)
                  .replace("note-sharing.md#FR-002", "note-sharing.md#FR-001")
                  .replace("note-sharing.md#FR-003", "note-sharing.md#FR-001"))
text = plan.read_text().splitlines()
plan.write_text("\n".join(line for line in text if not line.startswith(
    ("| `specs/", "| FR-002 ", "| FR-003 ", "| AC-002 ", "| AC-003 ")))
    .replace("| `intent.md` | — |", "| `intent.md` | `docs/product/requirements/note-sharing.md` |"))
PY
REF_PLAN="$FEATURE_DIR/implementation-plan.md"
replace "$REF_PLAN" '| SC-001 | `intent.md`' $'| AC-001 | `note-sharing.md` | Preserved invitations | US-1 | JVM integration | In scope |\n| SC-001 | `intent.md`'
bash "$VALIDATOR" "$FEATURE_DIR" --project-root "$FIXTURE_ROOT" --pre-approval >/dev/null ||
  fail_test "rigorous refactor planning rejected an intent without deltas"
replace "$REF_PLAN" "\`$old_hash\`" '—'
expect_failure 'rigorous refactor implementation-plan.md **Status** is not Approved'
replace "$REF_PLAN" '**Lane**: sliced' $'**Lane**: sliced\n**Status**: Approved — user, 2026-11-09'
expect_success 'validator rejected an approved rigorous refactor without deltas or an intent hash'
replace "$INTENT" '**Status**: Approved — user, 2026-11-09' '**Status**: Clarified'
expect_failure '**Status** is not Approved'
replace "$INTENT" '**Status**: Clarified' '**Status**: Approved — user, 2026-11-09'
python3 "$SCRIPT_DIR/../compose-feature-spec.py" "$FEATURE_DIR" --require-change-spec |
  grep -F 'rigorous refactor preserves existing requirements' >/dev/null
replace "$REF_PLAN" '| AC-001 | `note-sharing.md`' '| AC-099 | `note-sharing.md`'
expect_failure 'unknown existing note-sharing.md#AC-099'
replace "$REF_PLAN" '| AC-099 | `note-sharing.md`' '| AC-001 | `note-sharing.md`'
replace "$INTENT" '**Kind**: refactor' '**Kind**: feature'
expect_failure 'has no requirement delta'

# New plan format: requirement IDs grouped by story and layer, and no Rule Verification table.
group_coverage() {
  python3 - "$FEATURE_DIR/implementation-plan.md" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
text = path.read_text()
start, end = text.index("### Rule Verification"), text.index("## Platform Capability & Environment Contract")
path.write_text(text[:start] + """### Acceptance Coverage

| User story | Test layer | Requirements |
|---|---|---|
| US-1 | JVM integration | `note-sharing#FR-002, AC-002` |
| US-1 | Instrumented UI | `intent#SC-001` |
| US-2 | JVM integration | `note-sharing#FR-003, AC-003` |

""" + text[end:])
PY
}
write_slice_layout
group_coverage
expect_success "validator rejected grouped Acceptance Coverage without a Rule Verification table"
python3 "$SLICE_PLAN" test-plan "$FEATURE_DIR" | grep -F '| FR-003 | note-sharing.md |' >/dev/null ||
  fail_test "the test-plan view lost a grouped requirement"
replace "$FEATURE_DIR/implementation-plan.md" 'note-sharing#FR-003, AC-003' 'note-sharing#FR-003'
expect_failure "Acceptance Coverage is missing note-sharing.md#AC-003"
replace "$FEATURE_DIR/implementation-plan.md" 'note-sharing#FR-003' 'note-sharing#FR-003, AC-002–003'
expect_failure "lists note-sharing.md#AC-002 more than once"
replace "$FEATURE_DIR/implementation-plan.md" 'note-sharing#FR-003, AC-002–003' 'FR-003, AC-003'
expect_failure "cannot read 'FR-003'"
replace "$FEATURE_DIR/implementation-plan.md" '| US-2 | JVM integration | `FR-003, AC-003`' '| — | Out of scope | `note-sharing#FR-003, AC-003`'
expect_failure "out-of-scope handling needs a reason"

write_slice_layout
printf '# Test Plan\n' > "$FEATURE_DIR/test-plan.md"
expect_failure "remove test-plan.md"

write_slice_layout
replace "$FEATURE_DIR/implementation-plan.md" '| AC-003 | `note-sharing.md` | Row shows Expired | US-2 | JVM integration | In scope |
' ''
expect_failure "Acceptance Coverage is missing note-sharing.md#AC-003"

write_slice_layout
replace "$FEATURE_DIR/implementation-plan.md" '| L10N | strings check |
' ''
expect_failure "no planned verification for Required rule L10N"

write_slice_layout
replace "$FEATURE_DIR/implementation-plan.md" '| Yes | No | No | Same screen |' '| Yes | Yes | No | Same screen |'
expect_failure "exactly one slice owns visual verification, the last UI slice (US-2)"

write_slice_layout
replace "$FEATURE_DIR/implementation-plan.md" '| US-2 | Owner sees expired invitations | 2 | US-1 | Load an expired invitation | Yes | Yes | No | Same screen |
' ''
replace "$FEATURE_DIR/implementation-plan.md" '| Yes | No | No | Same screen |' '| Yes | Yes | No | Same screen |'
expect_failure "'## Slices' has no row for US-2"

write_slice_layout
replace "$FEATURE_DIR/tasks.md" '# Tasks — share-expiry
' '# Tasks — share-expiry

- [ ] T000 Loose task
'
expect_failure "tasks.md T000 is outside every '## US-n — <title>' section"

write_slice_layout
replace "$FEATURE_DIR/tasks.md" 'T001 [L10N] [API]' 'T001 [L10N]'
expect_failure "tasks.md has no task tagged [API] for Required rule API"

write_slice_layout
replace "$FEATURE_DIR/tasks.md" 'T002 [SUI]' 'T002 [SUI] [NAV]'
expect_failure "tasks.md T002 is tagged [NAV], but Rule Applicability does not mark NAV Required"

write_slice_layout
replace "$FEATURE_DIR/tasks.md" '## US-2 — Owner sees expired invitations

- [ ] T002 [SUI] Expired invitations show as Expired (AC-003)
- [ ] T003 Final checks: code quality gates and Product Document Update
' ''
expect_failure "tasks.md has no '## US-2 — <title>' section with tasks"

# Slice status is derived from stage receipts, never hand-edited.
write_slice_layout
status_of() { python3 "$SLICE_PLAN" status "$FEATURE_DIR" | awk -v id="$1" '$1==id {print $2}'; }
[ "$(status_of US-1)" = not_started ] || fail_test "a slice without receipts must be not_started"
python3 "$SCRIPT_DIR/../record-stage.py" "$FEATURE_DIR" --stage "Implementation" --slice US-1 -- echo built >/dev/null \
  || fail_test "record-stage.py rejected a slice stage"
[ "$(status_of US-1)" = in_progress ] || fail_test "a slice with receipts but no Update State must be in_progress"
LOG="$FEATURE_DIR/evidence/logs/US-1/implementation.log"
grep -Fxq built "$LOG" || fail_test "record-stage.py did not write the stage log $LOG"
python3 "$SCRIPT_DIR/../record-stage.py" "$FEATURE_DIR" --stage "Implementation" --slice US-1 -- echo rebuilt >/dev/null
[ "$(cat "$LOG")" = rebuilt ] || fail_test "a rerun must overwrite the stage log, not append"
# Update State needs a slice commit record (commit-slice.py); append its receipt directly here.
printf '%s\n' '{"time":"2026-12-09T10:00:00+00:00","stage":"Update State","status":"complete","scope":"US-1"}' \
  >> "$FEATURE_DIR/evidence/stage-receipts.jsonl"
[ "$(status_of US-1)" = passing ] || fail_test "a slice whose Update State is complete or N/A must be passing"
[ "$(status_of US-2)" = not_started ] || fail_test "receipts of US-1 must not change US-2"
python3 "$SCRIPT_DIR/../record-stage.py" "$FEATURE_DIR" --stage "Test" --slice US-2 --blocked "no emulator" >/dev/null || true
[ "$(status_of US-2)" = blocked ] || fail_test "a slice with a blocked stage must be blocked"

# ------------------------------------------- invariants, workspaces dated on or after 2026-12-28
# intent.md owns one list for logic and UI; each row needs a story and an In scope criterion, and a UI
# row needs a UI_contract.md state that cites it.
write_slice_layout
expect_success "a workspace dated before the invariants cutoff must not need an Invariants section"

FEATURE_DIR="$FIXTURE_ROOT/.scratch/2026-12-28-$FEATURE_ID"
INTENT="$FEATURE_DIR/intent.md"
LEGACY_DESIGN="$FEATURE_DIR/design.md"
DELTA="$FEATURE_DIR/specs/note-sharing.md"
PLAN="$FEATURE_DIR/implementation-plan.md"

write_invariants() {  # $1 = body of ## Invariants (empty = no section)
  write_slice_layout
  [ -z "$1" ] || printf '\n## Invariants\n\n%s\n' "$1" >> "$INTENT"
  write_layout_plan  # re-record the intent.md hash
  cat > "$FEATURE_DIR/UI_contract.md" <<'MD'
# UI Contract

## State Details

### UI-01 — shared-users-expired

- Requirements: AC-003, INV-2
- Entry/exit and selected controls: none

## Planning Handoff
MD
}
invariant_table() {  # $1 = INV-1 row, $2 = INV-2 row
  printf '%s\n' '| ID | Must always hold | Scope | Proven by | Stories |' '|---|---|---|---|---|' "$1" "$2"
}
LOGIC_ROW='| INV-1 | An invitation never outlives its expiry | Logic | `note-sharing#AC-002`, `note-sharing#AC-003` | US-1, US-2 |'
UI_ROW='| INV-2 | An expired invitation never looks active | Logic + UI | `note-sharing#AC-003` | US-2 |'

write_invariants "$(invariant_table "$LOGIC_ROW" "$UI_ROW")"
expect_success "validator rejected consistent invariants"

write_invariants "None — the change adds no state that a failure could break"
replace "$FEATURE_DIR/UI_contract.md" "AC-003, INV-2" "AC-003"
expect_success "a reasoned None must be accepted"

write_invariants ""
expect_failure "intent.md needs a '## Invariants' table"

write_invariants "None"
expect_failure "intent.md needs a '## Invariants' table"

write_invariants "$(invariant_table "${LOGIC_ROW/| US-1, US-2 |/| |}" "$UI_ROW")"
expect_failure "INV-1 names no user story"

write_invariants "$(invariant_table "${LOGIC_ROW/US-1, US-2/US-9}" "$UI_ROW")"
expect_failure "INV-1 names US-9, which is not a user story"

write_invariants "$(invariant_table "${LOGIC_ROW/| Logic |/| Backend |}" "$UI_ROW")"
expect_failure "INV-1 Scope must be 'Logic', 'UI' or 'Logic + UI'"

write_invariants "$(invariant_table "$LOGIC_ROW" "${UI_ROW/INV-2/INV-1}")"
expect_failure "INV-1 is defined more than once"

write_invariants "$(invariant_table '| INV-1 | <what no action may break> | Logic | `note-sharing#AC-002` | US-1 |' "$UI_ROW")"
expect_failure "INV-1 does not state what must always hold"

write_invariants "$(invariant_table '| INV-1 | An invitation never outlives its expiry | Logic | review | US-1 |' "$UI_ROW")"
expect_failure "INV-1 has no In scope criterion"

write_invariants "$(invariant_table '| INV-1 | An invitation never outlives its expiry | Logic | AC-002 | US-1 |' "$UI_ROW")"
expect_failure "INV-1 must cite each criterion as <capability>#AC-### or intent#SC-###"

write_invariants "$(invariant_table '| INV-1 | An invitation never outlives its expiry | Logic | `note-sharing#AC-002`, `note-sharing#AC-099` | US-1 |' "$UI_ROW")"
expect_failure "INV-1 cites note-sharing#AC-099, which no listed criterion defines"

# A delivered criterion (AC-001) may support an invariant, but this change must prove it too.
write_invariants "$(invariant_table "${LOGIC_ROW/note-sharing#AC-002/note-sharing#AC-001}" "$UI_ROW")"
expect_success "a delivered criterion may be cited beside an In scope one"
write_invariants "$(invariant_table '| INV-1 | An invitation never outlives its expiry | Logic | `note-sharing#AC-001` | US-1 |' "$UI_ROW")"
expect_failure "INV-1 has no In scope criterion"

write_invariants "$(invariant_table '| INV-1 | An invitation never outlives its expiry | Logic | `note-sharing#AC-002` | US-1 |' "$UI_ROW")"
replace "$PLAN" '| AC-002 | `note-sharing.md` | Row shows expiry | US-1 | JVM integration | In scope |' \
  '| AC-002 | `note-sharing.md` | Row shows expiry | US-1 | JVM integration | Out of scope — later |'
expect_failure "INV-1 has no In scope criterion"

# INV-20 is not a citation of INV-2, and only a state's Requirements line counts.
write_invariants "$(invariant_table "$LOGIC_ROW" "$UI_ROW")"
replace "$FEATURE_DIR/UI_contract.md" "AC-003, INV-2" "AC-003, INV-20"
expect_failure "INV-2 covers UI, but no UI_contract.md state cites it"
expect_failure "UI_contract.md cites INV-20, which intent.md does not define"
replace "$FEATURE_DIR/UI_contract.md" "AC-003, INV-20" "AC-003"
replace "$FEATURE_DIR/UI_contract.md" "## State Details" "INV-2 is mentioned here.

## State Details"
expect_failure "INV-2 covers UI, but no UI_contract.md state cites it"
rm "$FEATURE_DIR/UI_contract.md"
expect_failure "INV-2 covers UI, but no UI_contract.md state cites it"

echo "PASS: spec-plan consistency contract (sliced lane for every feature, one or more slices; single-change plans for bug fixes and API updates; plan-owned Slices and Verification Strategy)"
