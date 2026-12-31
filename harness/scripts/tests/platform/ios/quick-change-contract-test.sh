#!/usr/bin/env bash
# Contract test for check-quick-change.sh: valid quick changes of every kind pass; each out-of-lane case fails.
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

SCRIPT="$COMMON_ROOT/harness/scripts/check-quick-change.sh"
ARCHIVE="$HARNESS_COMMON_SCRIPTS/archive-change.py"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/quick-change-contract.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

fail() { echo "FAIL: $1" >&2; exit 1; }

# write_intent <dir> <status> <kind> <scenario> <entry-box> [tests-body]
write_intent() {
  mkdir -p "$1"
  local RA=""
  [ "$3" = behavior ] && RA="$RA_TABLE"
  [ "$3" = appearance ] && RA="$APPEARANCE_BLOCK"
  [ "$3" = screen ] && RA="$SCREEN_BLOCK"
  local tests="${6:-- \`EditorViewModelTest.rule\` — preserved behavior
  - GREEN: testDebugUnitTest → 12 passed}"
  cat > "$1/intent.md" <<MD
# qc-1 — tweak

**Lane**: quick-change
**Kind**: $3
**Status**: $2
**Input**: "tweak"

## Intent

Change the rule.

## Entry Check

- $5 Logic only
- [x] No new screen
- [x] Scenario rule
- [x] UI components
- [x] Bug reproduction
$RA
## Acceptance Criteria

$4

## Verification

$tests

## Result

testDebugUnitTest exit 0, 12 tests
MD
  if [ -n "${LEGACY:-}" ]; then  # a record written before the headings followed standard-change
    sed -i.bak 's/^## Acceptance Criteria$/## Scenario Affected/;s/^## Verification$/## Tests/;s/^## Decisions$/## Decisions/' "$1/intent.md"
  fi
}
RED_GREEN='- `EditorViewModelTest.rule` — AC-004, AC-010
  - RED: testDebugUnitTest → 1 failed
  - GREEN: testDebugUnitTest → 12 passed'
OK="Approved — user, 2026-11-15"
RA_TABLE='
**Design source**: design system (Component Registry)

## Rule Applicability

| Rule ID | Decision | Reason |
|---|---|---|
| ARCH | Required | layers |
| IMPL | Required | branches |
| TEST | Required | tests |
| SUI | Required | screen edit |
| L10N | Required | copy |
| NAV | Not applicable — no route change | |
| API | Not applicable — no API | |
| OBS | Not applicable — no boundary | |
| ANL | Not applicable — analytics: none | |
| SEC | Not applicable — no security boundary | |

## Decisions

- Repository sorts brushes; ViewModel exposes `sortOrder` in UiState
- Screen adds a toggle from the registered `SegmentedToggle`
'
APPEARANCE_BLOCK='
**Design source**: `UX/editor.fig` node `12:34` (default)

## Differences

| State | Element | Reference value | Current code value | File |
|---|---|---|---|---|
| default | toolbar gap | 16dp (`spacing.md`) | 12dp | `EditorScreen.swift` |
'
SCREEN_BLOCK='
**Design source**: design system (Component Registry)
**Journey**: J-DETAIL-IOS

## Rule Applicability

| Rule ID | Decision | Reason |
|---|---|---|
| ARCH | Required | layers |
| IMPL | Required | branches |
| TEST | Required | tests |
| SUI | Required | new screen |
| L10N | Required | copy |
| NAV | Required | one forward route from Editor |
| API | Not applicable — no API | |
| OBS | Not applicable — no boundary | |
| ANL | Not applicable — analytics: none | |
| SEC | Not applicable — no security boundary | |

## Decisions

- DetailViewModel reads the existing repository; Editor routes to Detail
- Detail uses registered components only
'
STRUCT_TESTS='- `EditorStructureTest.default` — structural check of tags
  - GREEN: testDebugUnitTest → 12 passed'
UI_TESTS='- `EditorViewModelTest.rule` — AC-004, AC-010
  - RED: testDebugUnitTest → 1 failed
  - GREEN: testDebugUnitTest → 12 passed
- `EditorStructureTest.default` — structural check of tags'
added() { # <file> <n-requirements> <n-new-scenarios>
  { printf '# Drawing — delta\n\n## ADDED Requirements\n'
    local i j ac=10
    for ((i = 1; i <= $2; i++)); do
      printf '\n### Requirement: FR-02%s New\nThe app SHALL y.\n' "$i"
      for ((j = 0; j < $3; j++)); do printf '\n#### Scenario: AC-0%s new\n- **WHEN** c\n- **THEN** d\n' "$ac"; ac=$((ac + 1)); done
    done; } > "$1"
}

new_repo() { # <name> -> repo path with one base commit on main, working branch checked out
  local r="$TMP/$1"
  mkdir -p "$r/${APP_TARGET}/Views" "$r/${APP_TARGET}/ViewModels" "$r/${APP_TARGET}/Data" "$r/${UNIT_TEST_TARGET}" "$r/docs/product/requirements"
  git -C "$r" init -q -b main
  git -C "$r" config user.email t@t; git -C "$r" config user.name t
  echo "final class EditorViewModel" > "$r/${APP_TARGET}/ViewModels/EditorViewModel.swift"
  printf '# Drawing\n\n## Requirements\n\n### Requirement: FR-002 Brush\nThe app SHALL x.\n\n#### Scenario: AC-004 size\n- **WHEN** a\n- **THEN** b\n' \
    > "$r/docs/product/requirements/drawing.md"
  git -C "$r" add -A; git -C "$r" commit -qm base
  git -C "$r" checkout -qb work
  echo "$r"
}

expect_pass() { "$SCRIPT" "$@" >/dev/null 2>&1 || { "$SCRIPT" "$@" || true; fail "expected PASS: $*"; }; }
expect_fail() { # <pattern> <args...>
  local pat="$1"; shift
  local out
  if out="$("$SCRIPT" "$@" 2>&1)"; then fail "expected FAIL ($pat): $*"; fi
  printf '%s' "$out" | grep -q -- "$pat" || fail "wrong failure for $pat: $out"
}
delta() { # <file> <extra-scenarios...>
  { printf '# Drawing — delta\n\n## MODIFIED Requirements\n\n### Requirement: FR-002 Brush\nThe app SHALL x.\n\n#### Scenario: AC-004 size\n- **WHEN** a\n- **THEN** b\n'
    for ac in "${@:2}"; do printf '\n#### Scenario: %s extra\n- **WHEN** c\n- **THEN** d\n' "$ac"; done; } > "$1"
}

# 1. valid refactor passes scope, then completes with Archived + recorded self-check
R="$(new_repo ok)"; C="$R/.scratch/2026-11-15-qc-1"
echo "final class EditorViewModel { let x = 1 }" > "$R/${APP_TARGET}/ViewModels/EditorViewModel.swift"
echo "final class EditorViewModelTest" > "$R/${UNIT_TEST_TARGET}/EditorViewModelTest.swift"
write_intent "$C" "$OK" refactor "None — refactor" "[x]"
expect_pass "$C" --base main
expect_fail "Archived" "$C" --base main --complete
sed -i.bak 's/^\*\*Status\*\*:.*/**Status**: Archived — 2026-11-15/' "$C/intent.md"
expect_fail "Self-check" "$C" --base main --complete
printf 'Self-check: pass\n' >> "$C/intent.md"
sed -i.bak 's/^\*\*Lane\*\*: quick-change/**Mode**: fast\
**Platforms**: ios/' "$C/intent.md"
expect_pass "$C" --base main --complete
[ -f "$C/evidence/quick-completion.ios.md" ] || fail "successful close did not record completion"
sed -i.bak 's/Self-check: pass/Self-check: fail/' "$C/intent.md"
expect_fail "Self-check" "$C" --base main --complete
[ ! -e "$C/evidence/quick-completion.ios.md" ] || fail "failed close retained completion receipt"

# 2. record shape: draft, unchecked entry, missing lane marker, unknown kind
R="$(new_repo record)"; C="$R/.scratch/2026-11-15-qc-1"
write_intent "$C" "Draft" refactor "None — refactor" "[x]"
expect_fail "Approved or Archived" "$C" --base main
write_intent "$C" "$OK" refactor "None — refactor" "[ ]"
expect_fail "unchecked" "$C" --base main
write_intent "$C" "$OK" hotfix "None — refactor" "[x]"
expect_fail "Kind" "$C" --base main
write_intent "$C" "$OK" refactor "None — refactor" "[x]"
sed -i.bak '/^\*\*Lane\*\*/d' "$C/intent.md"
expect_fail "Lane" "$C" --base main

# 3. scope: resources, SwiftUI views, file cap
R="$(new_repo scope)"; C="$R/.scratch/2026-11-15-qc-1"
write_intent "$C" "$OK" refactor "None — refactor" "[x]"
echo "{}" > "$R/${APP_TARGET}/Localizable.xcstrings"
expect_fail "outside quick-change scope" "$C" --base main
rm -rf "$R/${APP_TARGET}/Localizable.xcstrings" "$R/${APP_TARGET}/Assets.xcassets"
printf 'struct Screen: View {\n    var body: some View { EmptyView() }\n}\n' > "$R/${APP_TARGET}/Views/Screen.swift"
expect_fail "contains a SwiftUI view" "$C" --base main
rm "$R/${APP_TARGET}/Views/Screen.swift"
# Fast mode has no changed-file cap: six production files pass when the kind's layers hold.
for i in 1 2 3 4 5 6; do echo "final class U$i" > "$R/${APP_TARGET}/Views/U$i.swift"; done
expect_pass "$C" --base main

# 4. data-layer logic passes; DAO, entity, migration, Retrofit, and DTO changes fail
R="$(new_repo data)"; C="$R/.scratch/2026-11-15-qc-1"
write_intent "$C" "$OK" refactor "None — refactor" "[x]"
echo "final class PhotoRepository { func sorted() -> Int { 1 } }" > "$R/${APP_TARGET}/Data/PhotoRepository.swift"
expect_pass "$C" --base main
for code in '@Model final class Photo { var id = 0 }' 'enum PhotoSchemaV2: VersionedSchema {}' 'enum PhotoMigrationPlan: SchemaMigrationPlan {}' 'let request = URLRequest(url: endpoint)'; do
  printf '%s\n' "$code" > "$R/${APP_TARGET}/Data/Contract.swift"
  expect_fail "outside quick-change scope" "$C" --base main
done
rm "$R/${APP_TARGET}/Data/Contract.swift"
echo "struct PhotoDTO: Decodable { let id: Int }" > "$R/${APP_TARGET}/Data/PhotoDTO.swift"
expect_fail "DTO/API contract" "$C" --base main

# 5. behavior: one capability delta (<=1 ADDED requirement, MODIFIED allowed, <=3 new scenarios),
#    RED/GREEN recorded, ten Rule Applicability rows with NAV/API/SEC not Required
R="$(new_repo behavior)"; C="$R/.scratch/2026-11-15-qc-1"
write_intent "$C" "$OK" behavior "drawing.md#AC-004" "[x]" "$RED_GREEN"
expect_fail "exactly one specs" "$C" --base main
mkdir -p "$C/specs"
added "$C/specs/drawing.md" 1 2
expect_pass "$C" --base main
write_intent "$C" "$OK" behavior "drawing.md#AC-099" "[x]" "$RED_GREEN"
expect_fail "AC-099 has no test mapped under '## Verification'" "$C" --base main
LEGACY=1 write_intent "$C" "$OK" behavior "drawing.md#AC-099" "[x]" "$RED_GREEN"
expect_pass "$C" --base main
write_intent "$C" "$OK" behavior "drawing.md#AC-004" "[x]" "$RED_GREEN"
added "$C/specs/drawing.md" 2 1
expect_fail "limit 1" "$C" --base main
printf '# Drawing — delta\n\n## REMOVED Requirements\n\n### Requirement: FR-002 Brush\n' > "$C/specs/drawing.md"
expect_fail "may not REMOVE" "$C" --base main
delta "$C/specs/drawing.md" AC-010 AC-011 AC-012
expect_pass "$C" --base main
delta "$C/specs/drawing.md" AC-010 AC-011 AC-012 AC-013
expect_fail "limit 3" "$C" --base main
delta "$C/specs/drawing.md" AC-010
sed -i.bak '/^| SEC |/d' "$C/intent.md"
expect_fail "missing the SEC row" "$C" --base main
write_intent "$C" "$OK" behavior "drawing.md#AC-004" "[x]" "$RED_GREEN"
sed -i.bak 's/^| NAV | Not applicable — no route change |/| NAV | Required |/' "$C/intent.md"
expect_fail "NAV is Required" "$C" --base main
write_intent "$C" "$OK" behavior "drawing.md#AC-004" "[x]" "$RED_GREEN"
sed -i.bak 's/^| OBS | Not applicable — no boundary |/| OBS | maybe |/' "$C/intent.md"
expect_fail "OBS: decision must be" "$C" --base main
write_intent "$C" "$OK" behavior "drawing.md#AC-004" "[x]" "$RED_GREEN"
sed -i.bak '/^## Rule Applicability/,/^| SEC |/d' "$C/intent.md"
expect_fail "must record '## Rule Applicability'" "$C" --base main
write_intent "$C" "$OK" behavior "drawing.md#AC-004" "[x]" "$RED_GREEN"
sed -i.bak '/^## Decisions/,/^- Screen adds/d' "$C/intent.md"
expect_fail "must record '## Decisions'" "$C" --base main
write_intent "$C" "$OK" behavior "drawing.md#AC-004" "[x]" "$RED_GREEN"
sed -i.bak 's/^- Repository sorts.*/- <data flow>/; s/^- Screen adds.*/- <components>/' "$C/intent.md"
expect_fail "no filled bullet" "$C" --base main
write_intent "$C" "$OK" behavior "drawing.md#AC-004" "[x]"
expect_fail "RED:" "$C" --base main
write_intent "$C" "$OK" refactor "None — refactor" "[x]"
expect_fail "must not have specs" "$C" --base main

# 5b. closing a behavior change: hand-set Archived fails until archive-change.py merges the delta
R="$(new_repo archive)"; C="$R/.scratch/2026-11-15-qc-1"
mkdir -p "$C/specs"; added "$C/specs/drawing.md" 1 1
write_intent "$C" "$OK" behavior "drawing.md#AC-010" "[x]" "$RED_GREEN"
printf 'Self-check: pass\n' >> "$C/intent.md"
cp "$C/intent.md" "$C/intent.approved"
sed -i.bak 's/^\*\*Status\*\*:.*/**Status**: Archived — 2026-11-15/' "$C/intent.md"
expect_fail "run archive-change.py" "$C" --base main --complete
mv "$C/intent.approved" "$C/intent.md"
python3 "$ARCHIVE" "$C" --project-root "$R" >/dev/null 2>&1 || { python3 "$ARCHIVE" "$C" --project-root "$R" || true; fail "archive-change.py failed on fixture"; }
grep -q 'FR-021' "$R/docs/product/requirements/drawing.md" || fail "archive-change.py did not merge FR-021"
expect_pass "$C" --base main --complete

# 6. bug-fix: cites the violated scenario, RED/GREEN recorded, no specs
R="$(new_repo bugfix)"; C="$R/.scratch/2026-11-15-qc-1"
echo "final class EditorViewModel { let fixed = true }" > "$R/${APP_TARGET}/ViewModels/EditorViewModel.swift"
write_intent "$C" "$OK" bug-fix "drawing.md#AC-004" "[x]" "$RED_GREEN"
expect_pass "$C" --base main
write_intent "$C" "$OK" bug-fix "drawing.md#AC-004" "[x]"
expect_fail "RED:" "$C" --base main
write_intent "$C" "$OK" bug-fix "None — refactor" "[x]" "$RED_GREEN"
expect_fail "AC-###" "$C" --base main
write_intent "$C" "$OK" bug-fix "drawing.md#AC-004" "[x]" "$RED_GREEN"
mkdir -p "$C/specs"; delta "$C/specs/drawing.md"
expect_fail "must not have specs" "$C" --base main

# 7. test-only: tests pass; any production change fails
R="$(new_repo testonly)"; C="$R/.scratch/2026-11-15-qc-1"
echo "final class EditorViewModelTest" > "$R/${UNIT_TEST_TARGET}/EditorViewModelTest.swift"
write_intent "$C" "$OK" test-only "None — test-only" "[x]"
expect_pass "$C" --base main
echo "final class EditorViewModel { let x = 2 }" > "$R/${APP_TARGET}/ViewModels/EditorViewModel.swift"
expect_fail "test-only change must not modify production" "$C" --base main

# 8. behavior on existing screens: existing UI view + strings pass with a structural test and a design
#    source, and close only with an approved ui_verification.json;
#    new SwiftUI view file, NavigationStack, missing structural test, and >12 files fail; refactor still may not
R="$(new_repo ui)"; C="$R/.scratch/2026-11-15-qc-1"
git -C "$R" checkout -q main
printf 'struct EditorScreen: View {\n    var body: some View { EmptyView() }\n}\n' > "$R/${APP_TARGET}/Views/EditorScreen.swift"
git -C "$R" add -A; git -C "$R" commit -qm screen
git -C "$R" checkout -qB work main
mkdir -p "$C/specs"; delta "$C/specs/drawing.md" AC-010
printf 'struct EditorScreen: View {\n    var body: some View { Toggle() }\n}\n' > "$R/${APP_TARGET}/Views/EditorScreen.swift"
echo "{}" > "$R/${APP_TARGET}/Localizable.xcstrings"
write_intent "$C" "$OK" behavior "drawing.md#AC-010" "[x]" "$UI_TESTS"
expect_pass "$C" --base main
sed -i.bak '/^\*\*Design source\*\*/d' "$C/intent.md"; rm -f "$C/intent.md.bak"
expect_fail "a behavior change that edits a screen must name its '\*\*Design source" "$C" --base main
write_intent "$C" "$OK" behavior "drawing.md#AC-010" "[x]" "$UI_TESTS"
printf 'Self-check: pass\n' >> "$C/intent.md"
sed -i.bak 's/^\*\*Status\*\*:.*/**Status**: Archived — 2026-12-04/' "$C/intent.md"; rm -f "$C/intent.md.bak"
expect_fail "a behavior change that edits a screen needs ui_verification.json" "$C" --base main --complete
printf '{"state_results": [{"state_id": "default", "review_decision": "approved", "result": "PASS"}]}' > "$C/ui_verification.json"
if "$SCRIPT" "$C" --base main --complete 2>&1 | grep -q "edits a screen needs ui_verification"; then fail "an approved review must satisfy the behavior UI check"; fi
rm "$C/ui_verification.json"
write_intent "$C" "$OK" behavior "drawing.md#AC-010" "[x]" "$UI_TESTS"
write_intent "$C" "$OK" behavior "drawing.md#AC-010" "[x]" "$RED_GREEN"
expect_fail "structural accessibility test" "$C" --base main
write_intent "$C" "$OK" behavior "drawing.md#AC-010" "[x]" "$UI_TESTS"
printf 'struct NewPanel: View {\n    var body: some View { EmptyView() }\n}\n' > "$R/${APP_TARGET}/Views/NewPanel.swift"
expect_fail "new SwiftUI view file" "$C" --base main
rm "$R/${APP_TARGET}/Views/NewPanel.swift"
printf 'struct Graph: View {\n    var body: some View { NavigationStack { EditorScreen() } }\n}\n' > "$R/${APP_TARGET}/Views/Nav.swift"
expect_fail "NavigationStack" "$C" --base main
rm "$R/${APP_TARGET}/Views/Nav.swift"
for i in $(seq 1 12); do echo "final class V$i" > "$R/${APP_TARGET}/Views/V$i.swift"; done
expect_pass "$C" --base main
rm "$R"/${APP_TARGET}/Views/V*.swift
rm -rf "$C/specs" "$R/${APP_TARGET}/Localizable.xcstrings" "$R/${APP_TARGET}/Assets.xcassets"
write_intent "$C" "$OK" refactor "None — refactor" "[x]"
expect_fail "only a behavior or appearance quick change" "$C" --base main

# 9. appearance: existing Views/ SwiftUI views + String Catalog/asset catalogs pass with design source, Differences,
#    and a structural test; logic files, new files, DesignSystem without approval, NavigationStack, specs, and a
#    close without an approved ui_verification.json fail
R="$(new_repo appearance)"; C="$R/.scratch/2026-11-23-qc-1"
git -C "$R" checkout -q main
printf 'struct EditorScreen: View {\n    var body: some View { EmptyView() }\n}\n' > "$R/${APP_TARGET}/Views/EditorScreen.swift"
mkdir -p "$R/${APP_TARGET}/DesignSystem"; echo "let gap: CGFloat = 12" > "$R/${APP_TARGET}/DesignSystem/Spacing.swift"
git -C "$R" add -A; git -C "$R" commit -qm screen
git -C "$R" checkout -qB work main
printf 'struct EditorScreen: View {\n    var body: some View { Spacer(minLength: 16) }\n}\n' > "$R/${APP_TARGET}/Views/EditorScreen.swift"
mkdir -p "$R/${APP_TARGET}/Assets.xcassets/ic_brush.imageset"
echo "{}" > "$R/${APP_TARGET}/Localizable.xcstrings"; echo "{}" > "$R/${APP_TARGET}/Assets.xcassets/ic_brush.imageset/Contents.json"
write_intent "$C" "$OK" appearance "None — appearance" "[x]" "$STRUCT_TESTS"
expect_pass "$C" --base main
write_intent "$C" "$OK" appearance "None — appearance" "[x]"
expect_fail "structural accessibility test" "$C" --base main
write_intent "$C" "$OK" appearance "None — appearance" "[x]" "$STRUCT_TESTS"
sed -i.bak '/^\*\*Design source\*\*/d' "$C/intent.md"
expect_fail "Design source" "$C" --base main
write_intent "$C" "$OK" appearance "None — appearance" "[x]" "$STRUCT_TESTS"
sed -i.bak 's/^| default | toolbar gap.*/| <state> | <element> | <ref> | <code> | <path> |/' "$C/intent.md"
expect_fail "no filled row" "$C" --base main
write_intent "$C" "$OK" appearance "drawing.md#AC-004" "[x]" "$STRUCT_TESTS"
expect_fail "None — appearance" "$C" --base main
write_intent "$C" "$OK" appearance "None — appearance" "[x]" "$STRUCT_TESTS"
echo "final class EditorViewModel { let y = 2 }" > "$R/${APP_TARGET}/ViewModels/EditorViewModel.swift"
expect_fail "SwiftUI views under Views/ or DesignSystem/ only" "$C" --base main
git -C "$R" checkout -q -- ${APP_TARGET}/ViewModels/EditorViewModel.swift
printf 'struct NewPanel: View {\n    var body: some View { EmptyView() }\n}\n' > "$R/${APP_TARGET}/Views/NewPanel.swift"
expect_fail "new file" "$C" --base main
rm "$R/${APP_TARGET}/Views/NewPanel.swift"
echo "let gap: CGFloat = 16" > "$R/${APP_TARGET}/DesignSystem/Spacing.swift"
expect_fail "Shared change" "$C" --base main
printf '**Shared change**: Approved — user, 2026-11-23\n' >> "$C/intent.md"
expect_pass "$C" --base main
git -C "$R" checkout -q -- ${APP_TARGET}/DesignSystem/Spacing.swift
printf 'struct EditorScreen: View {\n    var body: some View { NavigationStack { EmptyView() } }\n}\n' > "$R/${APP_TARGET}/Views/EditorScreen.swift"
expect_fail "NavigationStack" "$C" --base main
printf 'struct EditorScreen: View {\n    var body: some View { Spacer(minLength: 16) }\n}\n' > "$R/${APP_TARGET}/Views/EditorScreen.swift"
mkdir -p "$C/specs"; delta "$C/specs/drawing.md"
expect_fail "must not have specs" "$C" --base main
rm -r "$C/specs"
write_intent "$C" "$OK" appearance "None — appearance" "[x]" "$STRUCT_TESTS"
printf 'Self-check: pass\n' >> "$C/intent.md"
sed -i.bak 's/^\*\*Status\*\*:.*/**Status**: Archived — 2026-11-23/' "$C/intent.md"
expect_fail "ui_verification.json" "$C" --base main --complete
printf '{"state_results": [{"state_id": "default", "review_decision": "changes_requested", "result": "FAIL"}]}' > "$C/ui_verification.json"
expect_fail "not approved and PASS" "$C" --base main --complete
printf '{"state_results": [{"state_id": "default", "review_decision": "approved", "result": "PASS"}]}' > "$C/ui_verification.json"
expect_pass "$C" --base main --complete

# 10. split layout: the change record lives in the common harness repo while the code lives in an
#     app submodule repo. The diff must come from the app repo (the current repo when it is nested
#     inside the docs repo, or HARNESS_PROJECT_ROOT); otherwise production edits go uncounted.
D="$(new_repo split-docs)"; C="$D/.scratch/2026-11-15-qc-1"
A="$D/ios/App"
mkdir -p "$A/${APP_TARGET}/ViewModels" "$A/${UNIT_TEST_TARGET}"
git -C "$A" init -q -b main
git -C "$A" config user.email t@t; git -C "$A" config user.name t
echo "final class EditorViewModel" > "$A/${APP_TARGET}/ViewModels/EditorViewModel.swift"
git -C "$A" add -A; git -C "$A" commit -qm base
git -C "$A" checkout -qb work
echo "final class EditorViewModelTest" > "$A/${UNIT_TEST_TARGET}/EditorViewModelTest.swift"
write_intent "$C" "$OK" test-only "None — test-only" "[x]"
(cd "$A" && expect_pass "$C" --base main) || exit 1
echo "final class EditorViewModel { let x = 2 }" > "$A/${APP_TARGET}/ViewModels/EditorViewModel.swift"
(cd "$A" && expect_fail "test-only change must not modify production" "$C" --base main) || exit 1
HARNESS_PROJECT_ROOT="$A" expect_fail "test-only change must not modify production" "$C" --base main

# 11. screen: a low-risk new screen (new view + ViewModel, one destination added to an existing host,
#     registered journey, NAV Required) passes; a missing or unregistered journey, a new host,
#     .onOpenURL, root/auth navigation, a new data-layer file, API Required, >5 new
#     scenarios, >15 files, and a close without ui_verification.json fail
R="$(new_repo screen)"; C="$R/.scratch/2026-12-04-qc-1"
git -C "$R" checkout -q main
printf 'struct EditorHost: View {\n    var body: some View {\n        NavigationStack { EditorScreen() }\n    }\n}\n' > "$R/${APP_TARGET}/Views/EditorHost.swift"
mkdir -p "$(dirname "$R/${APP_TARGET}/${APP_TARGET}App.swift")"; echo "// app entry" > "$R/${APP_TARGET}/${APP_TARGET}App.swift"
mkdir -p "$R/docs/product"; printf 'journeys:\n  - id: J-DETAIL-IOS\n    platform: ios\n' > "$R/docs/product/journey-registry.yaml"
git -C "$R" add -A; git -C "$R" commit -qm host
git -C "$R" checkout -qB work main
mkdir -p "$(dirname "$R/${APP_TARGET}/Views/DetailScreen.swift")" "$(dirname "$R/${APP_TARGET}/Data/DetailRepository.swift")" "$C/specs"
added "$C/specs/drawing.md" 1 4
printf 'struct EditorHost: View {\n    var body: some View {\n        NavigationStack { EditorScreen().navigationDestination(for: Int.self) { _ in DetailScreen() } }\n    }\n}\n' > "$R/${APP_TARGET}/Views/EditorHost.swift"
printf 'struct DetailScreen: View {\n    var body: some View { EmptyView() }\n}\n' > "$R/${APP_TARGET}/Views/DetailScreen.swift"
echo "final class DetailViewModel" > "$R/${APP_TARGET}/ViewModels/DetailViewModel.swift"
echo "{}" > "$R/${APP_TARGET}/Localizable.xcstrings"
write_intent "$C" "$OK" screen "drawing.md#AC-010" "[x]" "$UI_TESTS"
expect_pass "$C" --base main
write_intent "$C" "$OK" screen "drawing.md#AC-010" "[x]" "$RED_GREEN"
expect_fail "structural accessibility test" "$C" --base main
write_intent "$C" "$OK" screen "drawing.md#AC-010" "[x]" "$UI_TESTS"
sed -i.bak 's/^\*\*Journey\*\*:.*/**Journey**: J-NOPE/' "$C/intent.md"
expect_fail "J-NOPE is not registered" "$C" --base main
sed -i.bak '/^\*\*Journey\*\*/d' "$C/intent.md"
expect_fail "must name its production journey" "$C" --base main
write_intent "$C" "$OK" screen "drawing.md#AC-010" "[x]" "$UI_TESTS"
sed -i.bak 's/^| API | Not applicable — no API |/| API | Required |/' "$C/intent.md"
expect_fail "API is Required" "$C" --base main
write_intent "$C" "$OK" screen "drawing.md#AC-010" "[x]" "$UI_TESTS"
printf 'struct Other: View {\n    var body: some View { NavigationStack { EmptyView() } }\n}\n' > "$R/${APP_TARGET}/Views/Other.swift"
expect_fail "adds NavigationStack" "$C" --base main
rm "$R/${APP_TARGET}/Views/Other.swift"
printf 'struct EditorHost: View {\n    var body: some View {\n        NavigationStack { EditorScreen().navigationDestination(for: Int.self) { _ in DetailScreen() } }\n            .onOpenURL { _ in }\n    }\n}\n' > "$R/${APP_TARGET}/Views/EditorHost.swift"
expect_fail "adds .onOpenURL" "$C" --base main
printf 'struct EditorHost: View {\n    var body: some View {\n        NavigationStack { EditorScreen().navigationDestination(for: Int.self) { _ in DetailScreen() } }\n    }\n}\n' > "$R/${APP_TARGET}/Views/EditorHost.swift"
echo "struct App { let route = 1 }" > "$R/${APP_TARGET}/${APP_TARGET}App.swift"
expect_fail "root or auth navigation" "$C" --base main
git -C "$R" checkout -q -- "${APP_TARGET}/${APP_TARGET}App.swift"
echo "final class DetailRepository" > "$R/${APP_TARGET}/Data/DetailRepository.swift"
expect_fail "new data-layer file" "$C" --base main
rm "$R/${APP_TARGET}/Data/DetailRepository.swift"
added "$C/specs/drawing.md" 1 6
expect_fail "limit 5" "$C" --base main
added "$C/specs/drawing.md" 1 4
for i in $(seq 1 13); do echo "final class S$i" > "$R/${APP_TARGET}/Views/S$i.swift"; done
expect_pass "$C" --base main
rm "$R"/${APP_TARGET}/Views/S*.swift
expect_pass "$C" --base main
printf 'Self-check: pass\n' >> "$C/intent.md"
sed -i.bak 's/^\*\*Status\*\*:.*/**Status**: Archived — 2026-12-04/' "$C/intent.md"
expect_fail "screen change needs ui_verification.json" "$C" --base main --complete

# 11. config: package version bumps and existing xcconfig values pass; a new package pin, a new setting,
#     a non-version pbxproj line, production code, a new config file, no config file, or an AC fail
R="$(new_repo config)"; C="$R/.scratch/2026-11-15-qc-1"
git -C "$R" checkout -q main
RESOLVED="$R/${APP_TARGET}.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved"
PBX="$R/${APP_TARGET}.xcodeproj/project.pbxproj"
mkdir -p "$(dirname "$RESOLVED")" "$R/Config"
PIN='    {\n      "identity" : "auth0.swift",\n      "state" : {\n        "revision" : "aaa",\n        "version" : "3.3.1"\n      }\n    }'
printf "{\n  \"pins\" : [\n$PIN\n  ]\n}\n" > "$RESOLVED"
printf '\t\trequirement = {\n\t\t\tkind = upToNextMajorVersion;\n\t\t\tminimumVersion = 3.3.1;\n\t\t};\n' > "$PBX"
printf 'TENANT_HOST = example.test\n' > "$R/Config/App.xcconfig"
git -C "$R" add -A; git -C "$R" commit -qm config-base; git -C "$R" checkout -q work; git -C "$R" reset -q --hard main
write_intent "$C" "Requested by user — 2026-12-06" config "None — config" "[x]"
expect_fail "at least one config file" "$C" --base main
PIN2="${PIN/aaa/bbb}"; printf "{\n  \"pins\" : [\n${PIN2/3.3.1/3.3.2}\n  ]\n}\n" > "$RESOLVED"
printf '\t\trequirement = {\n\t\t\tkind = upToNextMajorVersion;\n\t\t\tminimumVersion = 3.3.2;\n\t\t};\n' > "$PBX"
printf 'TENANT_HOST = staging.example.test\n' > "$R/Config/App.xcconfig"
expect_pass "$C" --base main
printf "{\n  \"pins\" : [\n$PIN,\n${PIN/auth0.swift/new.swift}\n  ]\n}\n" > "$RESOLVED"
expect_fail "is not a version or existing-value change" "$C" --base main
git -C "$R" checkout -q -- "${APP_TARGET}.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved"
printf '\t\trequirement = {\n\t\t\tkind = branch;\n\t\t\tminimumVersion = 3.3.1;\n\t\t};\n' > "$PBX"
expect_fail "is not a version or existing-value change" "$C" --base main
git -C "$R" checkout -q -- "${APP_TARGET}.xcodeproj/project.pbxproj"
printf 'TENANT_HOST = example.test\nNEW_FLAG = YES\n' > "$R/Config/App.xcconfig"
expect_fail "adds or removes NEW_FLAG" "$C" --base main
printf 'TENANT_HOST = staging.example.test\n' > "$R/Config/App.xcconfig"
printf 'A = 1\n' > "$R/Config/Other.xcconfig"
expect_fail "new config file" "$C" --base main
rm "$R/Config/Other.xcconfig"
echo "final class EditorViewModel { let x = 1 }" > "$R/${APP_TARGET}/ViewModels/EditorViewModel.swift"
expect_fail "config change must not modify production code" "$C" --base main
git -C "$R" checkout -q -- "${APP_TARGET}/ViewModels/EditorViewModel.swift"
expect_pass "$C" --base main
write_intent "$C" "Requested by user — 2026-12-06" config "drawing.md#AC-004" "[x]"
expect_fail "None — config" "$C" --base main

# 12. registering a new test file in the Xcode project passes; a build setting, an app file, a test file compiled
#     into the app target, and registration in a config change fail
R="$(new_repo registration)"; C="$R/.scratch/2026-11-15-qc-1"
PBX="$R/${APP_TARGET}.xcodeproj/project.pbxproj"
# write_project <swift version> <extra file path or ""> <target that compiles it: app|unit>
write_project() {
  local ref="" build="" app="" unit=""
  if [ -n "$2" ]; then
    ref="		BBBBBBBBBBBBBBBBBBBBBB02 /* New.swift */ = {isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = \"$2\"; sourceTree = \"<group>\"; };"
    build="		BBBBBBBBBBBBBBBBBBBBBB01 /* New.swift in Sources */ = {isa = PBXBuildFile; fileRef = BBBBBBBBBBBBBBBBBBBBBB02 /* New.swift */; };"
    if [ "$3" = app ]; then app=", BBBBBBBBBBBBBBBBBBBBBB01 /* New.swift in Sources */"; else unit=", BBBBBBBBBBBBBBBBBBBBBB01 /* New.swift in Sources */"; fi
  fi
  mkdir -p "$(dirname "$PBX")"
  cat > "$PBX" <<PROJECT
{
	objects = {
		AAAAAAAAAAAAAAAAAAAAAA01 /* Old.swift in Sources */ = {isa = PBXBuildFile; fileRef = AAAAAAAAAAAAAAAAAAAAAA02 /* Old.swift */; };
$build
		AAAAAAAAAAAAAAAAAAAAAA02 /* Old.swift */ = {isa = PBXFileReference; path = Old.swift; sourceTree = "<group>"; };
$ref
		AAAAAAAAAAAAAAAAAAAAAA03 = {isa = PBXGroup; children = (AAAAAAAAAAAAAAAAAAAAAA02 /* Old.swift */${ref:+, BBBBBBBBBBBBBBBBBBBBBB02 /* New.swift */}); };
		AAAAAAAAAAAAAAAAAAAAAA04 /* ${APP_TARGET} */ = {isa = PBXNativeTarget; buildPhases = (AAAAAAAAAAAAAAAAAAAAAA06); name = ${APP_TARGET}; };
		AAAAAAAAAAAAAAAAAAAAAA05 /* ${UNIT_TEST_TARGET} */ = {isa = PBXNativeTarget; buildPhases = (AAAAAAAAAAAAAAAAAAAAAA07); name = ${UNIT_TEST_TARGET}; };
		AAAAAAAAAAAAAAAAAAAAAA06 = {isa = PBXSourcesBuildPhase; files = (AAAAAAAAAAAAAAAAAAAAAA01 /* Old.swift in Sources */$app); };
		AAAAAAAAAAAAAAAAAAAAAA07 = {isa = PBXSourcesBuildPhase; files = (AAAAAAAAAAAAAAAAAAAAAA08$unit); };
		AAAAAAAAAAAAAAAAAAAAAA09 = {isa = XCBuildConfiguration; buildSettings = {SWIFT_VERSION = $1; }; name = Debug; };
	};
}
PROJECT
}
git -C "$R" checkout -q main
write_project 5.0 "" unit
git -C "$R" add -A; git -C "$R" commit -qm project; git -C "$R" checkout -q work; git -C "$R" reset -q --hard main
echo "final class NewTests" > "$R/${UNIT_TEST_TARGET}/New.swift"
write_intent "$C" "$OK" test-only "None — test-only" "[x]"
write_project 5.0 "${UNIT_TEST_TARGET}/New.swift" unit
expect_pass "$C" --base main
write_project 6.0 "${UNIT_TEST_TARGET}/New.swift" unit
expect_fail "changes more than test file registration" "$C" --base main
write_project 5.0 "${APP_TARGET}/New.swift" unit
expect_fail "changes more than test file registration" "$C" --base main
write_project 5.0 "${UNIT_TEST_TARGET}/New.swift" app
expect_fail "outside the test targets" "$C" --base main
write_project 5.0 "${UNIT_TEST_TARGET}/New.swift" unit
write_intent "$C" "$OK" refactor "None — refactor" "[x]"
expect_pass "$C" --base main
write_intent "$C" "$OK" bug-fix "drawing.md#AC-004" "[x]" "$RED_GREEN"
echo "final class EditorViewModel { let fixed = 1 }" > "$R/${APP_TARGET}/ViewModels/EditorViewModel.swift"
expect_pass "$C" --base main
write_project 6.0 "${UNIT_TEST_TARGET}/New.swift" unit
expect_fail "changes more than test file registration" "$C" --base main
git -C "$R" checkout -q -- "${APP_TARGET}/ViewModels/EditorViewModel.swift"
write_project 5.0 "${UNIT_TEST_TARGET}/New.swift" unit
write_intent "$C" "Requested by user — 2026-12-25" config "None — config" "[x]"
expect_fail "is not a version or existing-value change" "$C" --base main

echo "PASS: quick-change contract (refactor, behavior incl. existing-screen UI, low-risk new screen, appearance, bug-fix, test-only, config, and data-logic changes accepted; no changed-file cap; record, scope, contract-code, delta, scenario-count, Rule Applicability, Decisions, AC-to-Verification mapping, legacy headings, design-source, Differences, logic-file, theme-approval, ui_verification, central-spec merge, structural-test, RED/GREEN, test-only, and config (new dependency/key, non-version line, new file, production code) violations rejected)."
