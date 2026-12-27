#!/usr/bin/env bash
# Contract test for execution modes in check-quick-change.sh:
#   fast     — **Mode**: fast, **Platforms** naming one or both apps, 'Requested by user' for kinds that
#              decide no behavior, Approved still required for behavior/screen
#   standard — record-only checks (headings, ten Rule Applicability rows, SEC needs a mode override,
#              AC-### mapped under Verification, no open questions) and the --complete checklist
#   rigorous — rejected: it uses harness-planning gates
# Also checks the lifecycle rule that a Complete standard row needs an Archived intent.md.
set -euo pipefail
COMMON_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
SCRIPT="$COMMON_ROOT/harness/scripts/check-quick-change.sh"
ARCHIVE="$COMMON_ROOT/harness/scripts/archive-change.py"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/standard-change-contract.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

fail() { echo "FAIL: $1" >&2; exit 1; }
run() { "$SCRIPT" --platform "$PLATFORM" "$@"; }
expect_pass() { run "$@" >/dev/null 2>&1 || { run "$@" || true; fail "expected PASS ($PLATFORM): $*"; }; }
expect_fail() { # <pattern> <args...>
  local pat="$1"; shift
  local out
  if out="$(run "$@" 2>&1)"; then fail "expected FAIL ($pat, $PLATFORM): $*"; fi
  printf '%s' "$out" | grep -q -- "$pat" || fail "wrong failure for $pat: $out"
}

new_repo() { # <name> -> repo with docs/product/requirements/notes.md on main, branch work checked out
  local r="$TMP/$1"
  mkdir -p "$r/app/src/test/java/a" "$r/NotesTakingAppiOSTests" "$r/docs/product/requirements"
  git -C "$r" init -q -b main
  git -C "$r" config user.email t@t; git -C "$r" config user.name t
  printf '# Notes\n\n## Requirements\n\n### Requirement: FR-001 List\nThe app SHALL list notes.\n\n#### Scenario: AC-001 list\n- **WHEN** a\n- **THEN** b\n' \
    > "$r/docs/product/requirements/notes.md"
  git -C "$r" add -A; git -C "$r" commit -qm base
  git -C "$r" checkout -qb work
  echo "$r"
}

# --- fast mode ---------------------------------------------------------------------------------
write_fast() { # <dir> <status> <platforms-line>
  mkdir -p "$1"
  cat > "$1/intent.md" <<MD
# qc-2 — tests

**Mode**: fast
**Kind**: test-only
$3
**Status**: $2
**Input**: "add tests"

## Intent

Add missing tests on both apps.

## Entry Check

- [x] Logic only
- [x] No new screen
- [x] Scenario rule
- [x] UI components
- [x] Bug reproduction

## Acceptance Criteria

None — test-only

## Verification

- \`NotesTest.list\` — GREEN: 3 passed

## Result

exit 0
MD
}
# Split layout, as in the real repos: the record lives in the docs repo, each app is its own repo, and
# the gate runs once per app against that app's diff (HARNESS_PROJECT_ROOT).
R="$(new_repo fast)"; C="$R/.scratch/2026-12-05-qc-2"
A="$(new_repo fast-android)"; I="$(new_repo fast-ios)"
echo "class NotesTest" > "$A/app/src/test/java/a/NotesTest.kt"
echo "final class NotesTests {}" > "$I/NotesTakingAppiOSTests/NotesTests.swift"
write_fast "$C" "Requested by user — 2026-12-05" "**Platforms**: android, ios"
PLATFORM=android HARNESS_PROJECT_ROOT="$A" expect_pass "$C" --base main
PLATFORM=ios HARNESS_PROJECT_ROOT="$I" expect_pass "$C" --base main
mkdir -p "$I/NotesTakingAppiOS"; echo "final class Notes {}" > "$I/NotesTakingAppiOS/Notes.swift"
PLATFORM=ios HARNESS_PROJECT_ROOT="$I" expect_fail "test-only change must not modify production" "$C" --base main
write_fast "$C" "Requested by user — 2026-12-05" "**Platforms**: ios"
PLATFORM=android expect_fail "does not name android" "$C" --base main
write_fast "$C" "Draft" "**Platforms**: android"
PLATFORM=android expect_fail "Requested by user" "$C" --base main
# A behavior change decides product behavior: the user's go-ahead (Approved) stays mandatory.
write_fast "$C" "Requested by user — 2026-12-05" "**Platforms**: android"
sed -i.bak 's/^\*\*Kind\*\*: test-only/**Kind**: behavior/' "$C/intent.md"
PLATFORM=android expect_fail "decides product behavior" "$C" --base main
write_fast "$C" "Approved — user, 2026-12-05" "**Platforms**: android"
sed -i.bak 's/^\*\*Mode\*\*: fast/**Mode**: rigorous/' "$C/intent.md"
PLATFORM=android expect_fail "harness-planning" "$C" --base main

# --- standard mode -----------------------------------------------------------------------------
write_std() { # <dir> <status>
  mkdir -p "$1/specs"
  cat > "$1/intent.md" <<'MD'
# std-1 — pinned notes

**Mode**: standard
**Status**: STATUS
**Platforms**: android, ios
**Input**: "let me pin notes"
**Design source**: design system (Component Registry)

## Intent

Users can pin notes so they stay on top of the list.

## Mode Reason

New behavior on an existing screen of both apps, beyond the fast limits; no security, migration, or
navigation trigger.

## Scope

- In: pin and unpin from the list
- Non-goals: sync of pins

## Impact

- **Anchors**: notes list, pin action, Note.pinned
- **Code**: android: app/src/main/java/a/ui/NotesViewModel.kt — list state; ios: NotesTakingAppiOS/ViewModels/NotesViewModel.swift
- **Related requirements (must not regress)**: notes.md#AC-001
- **Contracts**: none — local only
- **Existing tests**: NotesViewModelTest — list order; gaps: pinning
- **Platform differences**: none
- **Knowledge**: none found

## Acceptance Criteria

- `specs/notes.md` — ADDED FR-010 (AC-010, AC-011)

## Rule Applicability

| Rule ID | Decision | Reason |
|---|---|---|
| ARCH | Required | data, domain, ui |
| IMPL | Required | branches |
| TEST | Required | unit + UI |
| SUI | Required | list row |
| L10N | Required | copy |
| NAV | Not applicable — no route change | |
| API | Not applicable — local only | |
| OBS | Not applicable — no boundary | |
| ANL | Not applicable — analytics: none | |
| SEC | Not applicable — no security boundary | |

## Decisions

- Pins are stored with the note: existing column, no migration.

## Verification

| AC / Rule | Android | iOS | Level |
|---|---|---|---|
| AC-010 | `PinTest.pin` | `PinTests.testPin` | unit |
| AC-011 | `PinTest.order` | `PinTests.testOrder` | unit |

- Runtime evidence: ui-verification of the list row states
- Independent review: no — no trigger

## Open Questions

None.

## Result

<filled before close>
MD
  sed -i.bak "s/^\*\*Status\*\*: STATUS/**Status**: $2/" "$1/intent.md"; rm -f "$1/intent.md.bak"
  printf '# Notes — delta\n\n## ADDED Requirements\n\n### Requirement: FR-010 Pin\nThe app SHALL pin notes.\n\n#### Scenario: AC-010 pin\n- **WHEN** a\n- **THEN** b\n\n#### Scenario: AC-011 order\n- **WHEN** c\n- **THEN** d\n' \
    > "$1/specs/notes.md"
}
OK="Approved — user, 2026-12-05"
R="$(new_repo standard)"; C="$R/.scratch/2026-12-05-std-1"
write_std "$C" "$OK"
for PLATFORM in android ios; do expect_pass "$C"; done
PLATFORM=android
write_std "$C" "Draft"
expect_fail "Approved or Archived" "$C"
write_std "$C" "$OK"; sed -i.bak '/^\*\*Platforms\*\*/d' "$C/intent.md"
expect_fail "must declare '\*\*Platforms" "$C"
write_std "$C" "$OK"; sed -i.bak '/^## Decisions/,/^- Pins/d' "$C/intent.md"
expect_fail "missing '## Decisions'" "$C"
write_std "$C" "$OK"; sed -i.bak '/^| OBS |/d' "$C/intent.md"
expect_fail "missing the OBS row" "$C"
write_std "$C" "$OK"; sed -i.bak '/^| AC-011 |/d' "$C/intent.md"
expect_fail "AC-011 has no test mapped" "$C"
write_std "$C" "$OK"; sed -i.bak 's/^None\.$/- [NEEDS CLARIFICATION: pin limit?]/' "$C/intent.md"
expect_fail "open questions" "$C"
write_std "$C" "$OK"; sed -i.bak '/^\*\*Design source\*\*/d' "$C/intent.md"
expect_fail "Design source" "$C"
# SEC Required belongs to Rigorous mode unless the user overrode it; an override needs an independent review.
write_std "$C" "$OK"; sed -i.bak 's/^| SEC | Not applicable — no security boundary |/| SEC | Required |/' "$C/intent.md"
expect_fail "Rigorous mode" "$C"
printf '**Mode override**: standard — approved by user, 2026-12-05\n' > "$C/override"
sed -i.bak "/^\*\*Input\*\*/r $C/override" "$C/intent.md"
expect_pass "$C"

# Impact (impact-analysis) is required before approval: present, filled, citing code and requirements.
write_std "$C" "$OK"; sed -i.bak '/^## Impact/,/^- \*\*Knowledge/d' "$C/intent.md"
expect_fail "missing '## Impact'" "$C"
write_std "$C" "$OK"; sed -i.bak 's/^- \*\*Code\*\*:.*/- **Code**: <android: path — role>/' "$C/intent.md"
expect_fail "Code must cite at least one source path" "$C"
write_std "$C" "$OK"; sed -i.bak 's/^- \*\*Related requirements (must not regress)\*\*:.*/- **Related requirements (must not regress)**: the list/' "$C/intent.md"
expect_fail "Related requirements must cite" "$C"
write_std "$C" "$OK"; sed -i.bak 's/^- \*\*Related requirements (must not regress)\*\*:.*/- **Related requirements (must not regress)**: none — no other capability shows pins/' "$C/intent.md"
expect_pass "$C"
write_std "$C" "$OK"; sed -i.bak '/^- \*\*Code\*\*:/d' "$C/intent.md"
expect_fail "needs '- \*\*Code\*\*:'" "$C"
# A record archived before impact-analysis existed is not re-checked for it.
write_std "$C" "Archived — 2026-12-01"; sed -i.bak '/^## Impact/,/^- \*\*Knowledge/d' "$C/intent.md"
expect_pass "$C"

# --complete: archive-change.py, Review, Self-check, ui_verification, and the override's review file
R="$(new_repo complete)"; C="$R/.scratch/2026-12-05-std-1"
write_std "$C" "$OK"
python3 - "$C/intent.md" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1])
p.write_text(p.read_text().replace("<filled before close>",
    "- ./gradlew testDebugUnitTest exit 0, 40 tests; xcodebuild test exit 0, 38 tests\n"
    "- Review: self-review — 0 blocking, 1 non-blocking (row spacing)\n- Self-check: pass"))
PY
expect_fail "Archived" "$C" --complete
python3 "$ARCHIVE" "$C" --project-root "$R" >/dev/null 2>&1 || { python3 "$ARCHIVE" "$C" --project-root "$R" || true; fail "archive-change.py failed"; }
grep -q 'FR-010' "$R/docs/product/requirements/notes.md" || fail "archive-change.py did not merge FR-010"
expect_fail "ui_verification.json" "$C" --complete
printf '{"state_results": [{"state_id": "pinned", "review_decision": "approved", "result": "PASS"}]}' > "$C/ui_verification.json"
for PLATFORM in android ios; do expect_pass "$C" --complete; done
PLATFORM=android
sed -i.bak '/Review: self-review/d' "$C/intent.md"
expect_fail "Review:" "$C" --complete
sed -i.bak 's/^- Self-check: pass/- Review: self-review — 0 blocking\n- Self-check: pass/' "$C/intent.md"
sed -i.bak 's/^| SEC | Not applicable — no security boundary |/| SEC | Required |/' "$C/intent.md"
printf '**Mode override**: standard — approved by user, 2026-12-05\n' > "$C/override"
sed -i.bak "/^\*\*Input\*\*/r $C/override" "$C/intent.md"
expect_fail "independent review report" "$C" --complete
sed -i.bak 's/Review: self-review — 0 blocking/Review: independent: review.md — 0 blocking/' "$C/intent.md"
expect_fail "independent review report" "$C" --complete
echo "# review" > "$C/review.md"
expect_pass "$C" --complete
# tasks.md (large change): every task checked with its commit before --complete passes.
printf '# Tasks — std-1\n\n- [x] T001 Pin a note (AC-010) — commit `a1b2c3d` · gates green\n- [ ] T002 Pinned notes first (AC-011)\n' > "$C/tasks.md"
expect_fail "T002 is unchecked" "$C" --complete
printf '# Tasks — std-1\n\n- [x] T001 Pin a note (AC-010) — commit `a1b2c3d` · gates green\n- [x] T002 Pinned notes first (AC-011) — gates green\n' > "$C/tasks.md"
expect_fail "T002 is checked without a commit hash" "$C" --complete
printf '# Tasks — std-1\n\nNothing here yet.\n' > "$C/tasks.md"
expect_fail "tasks.md has no" "$C" --complete
printf '# Tasks — std-1\n\n- [x] T001 Pin a note (AC-010) — commit `a1b2c3d` · gates green\n- [x] T002 Pinned notes first (AC-011) — commit `e4f5a6b` · gates green\n' > "$C/tasks.md"
expect_pass "$C" --complete

# No behavior change, so no specs/ delta: archive-change.py archives the record and --complete accepts it.
R="$(new_repo no-delta)"; C="$R/.scratch/2026-12-05-std-1"
write_std "$C" "$OK"; rm -rf "$C/specs"
sed -i.bak 's/^- `specs\/notes.md`.*/- With no behavior change, `notes.md#AC-001` must keep passing/' "$C/intent.md"
sed -i.bak 's/^<filled before close>$/- Review: self-review — 0 blocking\n- Self-check: pass/' "$C/intent.md"
printf '{"state_results": [{"state_id": "pinned", "review_decision": "approved", "result": "PASS"}]}' > "$C/ui_verification.json"
expect_fail "Archived" "$C" --complete
python3 "$ARCHIVE" "$C" --project-root "$R" >/dev/null 2>&1 || { python3 "$ARCHIVE" "$C" --project-root "$R" || true; fail "archive-change.py refused a standard record without a delta"; }
for PLATFORM in android ios; do expect_pass "$C" --complete; done
PLATFORM=android

# --- a committed record is judged by the app commit it was recorded with ------------------------
R="$(new_repo recorded)"; C="$R/.scratch/2026-12-20-std-1"; APP="$R/android"
git init -q -b main "$APP"; git -C "$APP" config user.email t@t; git -C "$APP" config user.name t
mkdir -p "$APP/app/src/test/java/a"
tagged_test() { # <class> <tags>
  printf 'package a\n\nclass %s {\n    // %s\n    @Test\n    fun works() {}\n}\n' "$1" "$2" > "$APP/app/src/test/java/a/$1.kt"
}
commit_app() { git -C "$APP" add -A; git -C "$APP" commit -qm "$1"; }
ln -s ../../../../outside.json "$APP/app/src/test/java/shared.json"  # apps link shared fixtures
tagged_test PinTest "notes#AC-010 notes#AC-011"; commit_app pin
write_std "$C" "$OK"
sed -i.bak -e 's/^- \*\*Code\*\*:.*/- **Code**: android: notes list and its view model; ios: notes list and its view model/' \
  -e '/^| AC \/ Rule |/s/.*/| AC \/ Rule | What is checked | Level |/' -e '/^|---|---|---|---|$/s/.*/|---|---|---|/' \
  -e 's/^| AC-010 |.*/| AC-010 | a note is pinned | unit |/' -e 's/^| AC-011 |.*/| AC-011 | pinned notes come first | unit |/' \
  -e 's/^| SUI | Required | list row |/| SUI | Not applicable — no view change | |/' \
  -e 's/^<filled before close>$/- Review: self-review — 0 blocking\n- Self-check: pass/' "$C/intent.md"
rm "$C/intent.md.bak"
mkdir -p "$C/evidence/test-results/android"
printf '<testsuite><testcase classname="a.PinTest" name="works"/></testsuite>' > "$C/evidence/test-results/android/TEST-a.PinTest.xml"
python3 "$ARCHIVE" "$C" --project-root "$R" >/dev/null 2>&1 || fail "archive-change.py failed for the tagged record"
PLATFORM=android HARNESS_PROJECT_ROOT="$APP" expect_pass "$C" --complete
printf 'test-results/\n' > "$R/.gitignore"  # as in the real repos, results are not tracked
git -C "$R" add -A 2>/dev/null; git -C "$R" commit -qm "close std-1"
tagged_test LaterTest "notes#AC-010"; commit_app later
PLATFORM=android HARNESS_PROJECT_ROOT="$APP" expect_pass "$C" --complete
# Reopening the record judges it against the current tests again.
echo >> "$C/intent.md"
PLATFORM=android HARNESS_PROJECT_ROOT="$APP" expect_fail "tagged test did not run" "$C" --complete

# --- lifecycle: a Complete standard row needs an Archived intent.md; several rows may be In Progress
L="$TMP/lifecycle"; mkdir -p "$L/docs/product" "$L/.scratch/2026-12-05-a" "$L/.scratch/2026-12-05-b"
cp "$COMMON_ROOT/harness/scripts/check-feature-lifecycle.sh" "$L/check.sh"
row() { printf '| %s | %s | [.scratch/%s/](../../.scratch/%s/) | %s | 2026-12-05 | Android + iOS. |\n' "$1" "$1" "$2" "$2" "$3"; }
tracker() { { printf '# Product\n\n<!-- HARNESS_TRACKER_START -->\n| ID | Feature | Workspace | Status | Updated | Notes |\n|---|---|---|---|---|---|\n'
  row a 2026-12-05-a "$1"; row b 2026-12-05-b "$2"; printf '<!-- HARNESS_TRACKER_END -->\n'; } > "$L/docs/product/product.md"; }
printf '**Mode**: standard\n**Status**: Approved — user, 2026-12-05\n' > "$L/.scratch/2026-12-05-a/intent.md"
printf '**Mode**: standard\n**Status**: Approved — user, 2026-12-05\n' > "$L/.scratch/2026-12-05-b/intent.md"
tracker "In Progress" "In Progress"
(cd "$L" && bash check.sh >/dev/null 2>&1) || { (cd "$L" && bash check.sh) || true; fail "two In Progress rows must be allowed"; }
tracker "Complete" "In Progress"
if (cd "$L" && bash check.sh >/dev/null 2>&1); then fail "a Complete standard row with an Approved intent.md must fail"; fi
printf '**Mode**: standard\n**Status**: Archived — 2026-12-05\n' > "$L/.scratch/2026-12-05-a/intent.md"
(cd "$L" && bash check.sh >/dev/null 2>&1) || { (cd "$L" && bash check.sh) || true; fail "a Complete standard row with an Archived intent.md must pass"; }

echo "PASS: execution modes (fast on one or both apps with requested or approved records; standard record, SEC override, AC-to-test mapping, open questions, design source, Impact, tasks.md, and completion checklist; rigorous rejected; standard lifecycle and concurrent In Progress rows)."
