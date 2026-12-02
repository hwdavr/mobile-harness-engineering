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
