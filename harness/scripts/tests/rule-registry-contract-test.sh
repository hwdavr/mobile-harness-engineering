#!/usr/bin/env bash
# Invariant: every rule is located only through .agents/project-rules.yml. Every rule file is
# registered exactly once, every registered file exists, and instruction files name rules by
# registered ID (rule `IMPL`), never by a rules/<file>.md path whose repo is ambiguous.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
RESOLVER="$PROJECT_ROOT/harness/scripts/resolve-rules.py"

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

[ -f "$RESOLVER" ] || fail "missing $RESOLVER"
command -v python3 >/dev/null 2>&1 || fail "python3 is required for the rule-registry contract test"

# 1. The real registry matches the rule roots of all three repos.
python3 "$RESOLVER" --check >/dev/null || fail "the rule registry does not match the rule files on disk"

# 2. Resolution order and loud failures.
ANDROID_TEST="$(python3 "$RESOLVER" --platform android TEST)"
[ "$ANDROID_TEST" = $'.agents/rules/testing-strategy.md\nandroid/.agents/rules/testing-strategy.md' ] \
  || fail "split rule TEST must resolve to the common file, then the app file"
[ "$(python3 "$RESOLVER" --platform ios SUI)" = $'.agents/rules/ui-rules.md\nios/.agents/rules/swiftui-rules.md' ] \
  || fail "split rule SUI must resolve common first, then the iOS file"
[ "$(python3 "$RESOLVER" --platform android ARCH)" = $'.agents/rules/architecture.md\nandroid/.agents/rules/android-architecture.md' ] \
  || fail "split rule ARCH must resolve common first, then the Android file"
[ "$(python3 "$RESOLVER" --platform ios SEC)" = $'.agents/rules/security-rules.md\nios/.agents/rules/ios-security.md' ] \
  || fail "split rule SEC must resolve common first, then the iOS file"
[ "$(python3 "$RESOLVER" IMPL)" = ".agents/rules/implementation-rules.md" ] \
  || fail "common rule IMPL must resolve without --platform"

expect_failure() {
  local label="$1" expected="$2"
  shift 2
  set +e
  local output
  output="$("$@" 2>&1)"
  local status=$?
  set -e
  [ "$status" -ne 0 ] || fail "$label unexpectedly passed"
  printf '%s\n' "$output" | grep -Fq -- "$expected" || fail "$label did not report: $expected (got: $output)"
}

expect_failure "split rule without --platform" "pass --platform android or --platform ios" \
  python3 "$RESOLVER" ARCH
expect_failure "unknown rule ID" "unknown rule ID NOPE" \
  python3 "$RESOLVER" --platform android NOPE

# 3. Registry fixtures: each defect is rejected for the right reason.
TEMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/rule-registry-contract.XXXXXX")"
trap 'rm -rf "$TEMP_ROOT"' EXIT

make_fixture() {
  local root="$TEMP_ROOT/$1"
  mkdir -p "$root/.agents/rules" "$root/android/.agents/rules" "$root/ios/.agents/rules"
  python3 - "$PROJECT_ROOT/.agents/project-rules.yml" "$root" <<'PY'
import sys, pathlib, re
registry, root = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
text = registry.read_text()
(root / ".agents/project-rules.yml").write_text(text)
current = None
for line in text.splitlines():
    match = re.match(r"^  ([A-Z][A-Z0-9-]*):$", line)
    if match:
        current = match.group(1)
        continue
    match = re.match(r"^    (common|android|ios): (\S+)$", line)
    if current and match:
        base = {"common": ".agents/rules", "android": "android/.agents/rules", "ios": "ios/.agents/rules"}[match.group(1)]
        (root / base / match.group(2)).write_text(f"# {current}\n")
# What the enforcement policy points at: every check's script and skill, and a detector per trigger.
for kind, name in re.findall(r"^    (script|skill): (\S+)$", text, re.M):
    target = root / (f"harness/scripts/{name}" if kind == "script" else f".agents/skills/{name}/SKILL.md")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("fixture\n")
triggers = {name.strip() for group in re.findall(r"^    triggers: \[(.*)\]$", text, re.M) for name in group.split(",")}
for platform in ("android", "ios"):
    (root / platform / "harness").mkdir()
    (root / platform / "harness/platform_adapter.py").write_text(
        f"RULE_TRIGGERS = {{name: [] for name in {sorted(triggers - {'openapi_change'})}}}\n")
PY
  printf '%s\n' "$root"
}

VALID="$(make_fixture valid)"
python3 "$RESOLVER" --root "$VALID" --check >/dev/null || fail "a complete fixture registry was rejected"

UNREGISTERED="$(make_fixture unregistered)"
printf '# stray\n' > "$UNREGISTERED/android/.agents/rules/stray-rules.md"
expect_failure "unregistered rule file" "android/.agents/rules/stray-rules.md is not registered" \
  python3 "$RESOLVER" --root "$UNREGISTERED" --check

MISSING="$(make_fixture missing)"
rm "$MISSING/ios/.agents/rules/ios-security.md"
expect_failure "registered file missing on disk" "rule SEC registers missing file ios/.agents/rules/ios-security.md" \
  python3 "$RESOLVER" --root "$MISSING" --check
expect_failure "resolution to a missing file" "rule SEC resolves to missing file ios/.agents/rules/ios-security.md" \
  python3 "$RESOLVER" --root "$MISSING" --platform ios SEC

SPLIT="$(make_fixture split)"
python3 - "$SPLIT/.agents/project-rules.yml" <<'PY'
import sys, pathlib
path = pathlib.Path(sys.argv[1])
path.write_text(path.read_text().replace("    ios: localization-rules.md\n", "", 1))
PY
expect_failure "split rule without an app file" "rule L10N scope split requires an ios file" \
  python3 "$RESOLVER" --root "$SPLIT" --check

MATRIX="$(make_fixture matrix)"
python3 - "$MATRIX/.agents/project-rules.yml" <<'PY'
import sys, pathlib
path = pathlib.Path(sys.argv[1])
text = path.read_text()
start = text.index("  ANL:\n")
end = text.index("  SEC:\n")
path.write_text(text[:start] + text[end:])
PY
rm "$MATRIX/.agents/rules/analytics-rules.md"
expect_failure "missing Rule Applicability ID" "Rule Applicability IDs must be registered with matrix: true: ANL" \
  python3 "$RESOLVER" --root "$MATRIX" --check

# 4. Enforcement policy: every trigger can fire and every check can run, or the registry is rejected.
policy_case() {  # <name> <expected message> <text in the registry> <replacement>
  local root
  root="$(make_fixture "$1")"
  python3 - "$root/.agents/project-rules.yml" "$3" "$4" <<'PY'
import sys, pathlib
path, old, new = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
text = path.read_text()
assert text.count(old) == 1, f"fixture text occurs {text.count(old)} times: {old}"
path.write_text(text.replace(old, new))
PY
  expect_failure "$1" "$2" python3 "$RESOLVER" --root "$root" --check
}
policy_case trigger-without-detector "trigger dto_shape has no android detector" ", dto_change]" ", dto_shape]"
policy_case undefined-check "enforcement names undefined checks: contract-check" "[contract-validation," "[contract-check,"
policy_case policy-without-triggers "rule ANL must set triggers and enforcement together" "    triggers: [analytics_change]
" ""
policy_case conditional-without-policy "conditional Rule Applicability rule ANL needs triggers and enforcement" \
  "    triggers: [analytics_change]
    enforcement: [analytics-event-review]
" ""
policy_case repeated-trigger "the list repeats a name" "[ui_view_change]" "[ui_view_change, ui_view_change]"
policy_case unknown-check-kind "check journey-tests kind must be one of" "routes
    kind: test" "routes
    kind: manual"
policy_case missing-script "names harness/scripts/check-nav.sh, which neither" "    script: check-navigation-rules.sh" "    script: check-nav.sh"
policy_case missing-skill "names skill no-such-skill, which neither" "    skill: security-and-hardening" "    skill: no-such-skill"
policy_case missing-with-script "check contract-validation must have exactly: kind, status, title" "    script: check-api-contract.py" "    script: check-api-contract.py
    status: missing"

# 5. Instruction files name rules by registered ID, never by an ambiguous path.
python3 - "$PROJECT_ROOT" <<'PY' || fail "instruction files must name rules by registered ID through .agents/project-rules.yml"
import re, subprocess, sys
from pathlib import Path

root = Path(sys.argv[1])
listing = subprocess.run(
    ["python3", str(root / "harness/scripts/resolve-rules.py"), "--list"],
    check=True, capture_output=True, text=True,
).stdout
registered = {line.split("\t", 1)[0] for line in listing.splitlines() if line}

sources = []
for repo in ("", "android/", "ios/"):
    base = root / repo
    if repo and not (base / "AGENTS.md").is_file():
        print(f"FAIL: {repo.rstrip('/')} is not checked out; its instruction files cannot be validated", file=sys.stderr)
        sys.exit(1)
    sources.append(base / "AGENTS.md")
    sources.extend(sorted((base / ".agents").rglob("*.md")))
    sources.extend(sorted((base / "harness/templates").rglob("*.md")))

path_ref = re.compile(r"(?<![\w-])(?:[\w.-]+/)*rules/[\w-]+\.md")
id_list = re.compile(r"\brules? ((?:`[A-Z][A-Z0-9-]*`(?:, (?:and |or )?| and | or | \+ |/)?)+)")
problems = []
for source in sources:
    if not source.is_file():
        continue
    relative = source.relative_to(root)
    for number, line in enumerate(source.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
        for match in path_ref.finditer(line):
            problems.append(f"{relative}:{number}: path-style rule reference {match.group(0)}; name the rule ID instead")
        for match in id_list.finditer(line):
            for rule_id in re.findall(r"`([A-Z][A-Z0-9-]*)`", match.group(1)):
                if rule_id not in registered:
                    problems.append(f"{relative}:{number}: rule `{rule_id}` is not registered in .agents/project-rules.yml")
for problem in problems:
    print(f"FAIL: {problem}", file=sys.stderr)
if problems:
    print(f"FAIL: {len(problems)} rule reference problem(s)", file=sys.stderr)
    sys.exit(1)
PY

echo "PASS: rule registry resolves every rule file exactly once and instruction files name rules by registered ID."
