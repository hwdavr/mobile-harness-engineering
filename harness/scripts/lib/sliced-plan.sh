# Cross-platform sliced plans may qualify acceptance and journey headings with
# " — android" and " — ios". Legacy plans are parsed as before.
sliced_plan_section() {
  local contract="$1" heading="$2" title count
  if ! grep -Eq "^## $heading — (android|ios)[[:space:]]*$" "$contract"; then
    cat "$contract"
    return
  fi

  title="## $heading — $HARNESS_PLATFORM"
  count="$(grep -Fxc "$title" "$contract" || true)"
  if [ "$count" -ne 1 ]; then
    echo "FAIL: test-plan.md is missing '$title' or declares it more than once" >&2
    return 1
  fi
  awk -v title="$title" '$0 == title { selected = 1; print; next } selected && /^## / { exit } selected' "$contract"
}

# Slice contract sources for a sliced-lane workspace. Sets FEATURE_JSON and CONTRACT:
# - legacy workspace (feature_list.json present): its feature_list.json and test-plan.md;
# - otherwise views rendered by lib/slice_plan.py from implementation-plan.md (## Slices,
#   ## Verification Strategy), tasks.md, the summary.md slice sections, and the stage receipts.
# Pass --tested-only to limit the views to slices whose summary section already has a Tests table.
sliced_plan_views() {
  local feature_dir="$1" mode="${2:-}" lib views
  lib="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  SLICED_PLAN_LEGACY=0
  if [ -f "$feature_dir/feature_list.json" ]; then
    SLICED_PLAN_LEGACY=1
    FEATURE_JSON="$feature_dir/feature_list.json"
    CONTRACT="$feature_dir/test-plan.md"
    return 0
  fi
  views="$(mktemp -d "${TMPDIR:-/tmp}/slice-plan-views.XXXXXX")" || return 1
  if ! python3 "$lib/slice_plan.py" features "$feature_dir" $mode > "$views/feature_list.json"; then
    echo "FAIL: cannot read the slice contract of $feature_dir (implementation-plan.md ## Slices, tasks.md, summary.md)" >&2
    return 1
  fi
  python3 "$lib/slice_plan.py" test-plan "$feature_dir" > "$views/test-plan.md" || return 1
  if grep -q '"required": true' <<< "$(jq '.platform_validation' "$views/feature_list.json")"; then
    python3 "$lib/slice_plan.py" matrix "$feature_dir" > "$views/platform-capability-matrix.md" || return 1
  fi
  FEATURE_JSON="$views/feature_list.json"
  CONTRACT="$views/test-plan.md"
  SLICED_PLAN_VIEWS="$views"
}
