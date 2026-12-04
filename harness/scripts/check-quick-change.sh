#!/usr/bin/env bash
# Validate a quick-change workspace record and the diff scope it covers.
# Usage: check-quick-change.sh --platform <android|ios> <change-dir> [--complete] [--base <ref>]
#   The diff is the app's (<app> checkout, or HARNESS_PROJECT_ROOT); path scope, UI-file detection,
#   and contract-code patterns come from <app>/harness/platform_adapter.py (QUICK_CHANGE).
#   default     record is Approved/Archived, entry check complete, diff within lane scope
#   --complete  additionally: Result filled with 'Self-check: pass', Archived, (behavior, screen) every
#               FR/AC in the specs/ delta present in the living capability file (archive-change.py ran),
#               and (appearance, screen, behavior with screen edits) ui_verification.json with every
#               state approved and PASS
#   screen      a low-risk new screen: one forward route, existing data layer, registered components;
#               root/auth navigation, deep links, new nav hosts, and new data-layer files are rejected
#               (patterns: the adapter's QUICK_CHANGE.SCREEN_*), and its journey must be registered
set -euo pipefail

. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib/platform.sh"
harness_platform_init "$@"; shift "$HARNESS_PLATFORM_SHIFT"
[ $# -ge 1 ] || { echo "usage: $0 --platform <android|ios> <change-dir> [--complete] [--base <ref>]" >&2; exit 2; }

exec python3 - "$HARNESS_COMMON_SCRIPTS/lib" "$@" <<'PY'
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, sys.argv.pop(1))
import harness_platform  # noqa: E402

ADAPTER = harness_platform.load(os.environ["HARNESS_PLATFORM"])
QC = ADAPTER.QUICK_CHANGE
LANGUAGE = ADAPTER.LANGUAGE
MAX_PROD_KT = 5            # production source files: refactor, bug-fix, appearance
MAX_PROD_KT_BEHAVIOR = 12  # behavior (may touch existing screens)
MAX_PROD_KT_SCREEN = 15    # screen (a low-risk new screen)
MAX_NEW_ACS = 3
MAX_NEW_ACS_SCREEN = 5
ENTRY_ITEMS = 6
RULE_IDS = ("ARCH", "IMPL", "TEST", "SUI", "L10N", "NAV", "API", "OBS", "ANL", "SEC")
NEVER_REQUIRED = ("NAV", "API", "SEC")
HEADINGS = ["## Intent", "## Entry Check", "## Scenario Affected", "## Files", "## Tests", "## Result"]
ALLOWED = QC.ALLOWED + [
    re.compile(r"^\.scratch/"),
    re.compile(r"^docs/product/requirements/[^/]+\.md$"),
]
EXTRA_ALLOWED = QC.EXTRA_ALLOWED
KINDS = ("refactor", "behavior", "bug-fix", "test-only", "appearance", "screen")
SPEC_KINDS = ("behavior", "screen")      # one specs/ delta, Approach, Rule Applicability
VISUAL_KINDS = ("appearance", "screen")  # design source, ui_verification.json at close
SCREEN = {name: getattr(QC, name, None) for name in
          ("SCREEN_NAV_CODE", "SCREEN_FORBIDDEN_ADDED", "SCREEN_ROOT_NAV", "SCREEN_NEW_FILE_FORBIDDEN")}
CONTRACT_PATH = QC.CONTRACT_PATH
CONTRACT_CODE = QC.CONTRACT_CODE
AC_ID = re.compile(r"^#### Scenario:\s*(AC-\d+)", re.M)
FR_ID = re.compile(r"^### Requirement:\s*(FR-\d+)", re.M)

args = sys.argv[1:]
change_dir = Path(args.pop(0)).resolve()
complete = False
base = None
while args:
    a = args.pop(0)
    if a == "--complete":
        complete = True
    elif a == "--base" and args:
        base = args.pop(0)
    else:
        print(f"unknown argument: {a}", file=sys.stderr)
        sys.exit(2)

errors = []

def fail(msg):
    errors.append(msg)

def git(*cmd, check=True):
    # The diff is the app's: code lives in the app repo, which may be a submodule of the docs repo.
    r = subprocess.run(["git", "-C", str(app_root), *cmd], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit(f"FAIL: git {' '.join(cmd)}: {r.stderr.strip()}")
    return r

def section(text, heading):
    m = re.search(rf"^{re.escape(heading)}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else None

intent_path = change_dir / "intent.md"
if not intent_path.is_file():
    print(f"FAIL: {change_dir} has no intent.md", file=sys.stderr)
    sys.exit(1)
text = intent_path.read_text()

# --- record ---
if not re.search(r"^\*\*Lane\*\*:\s*quick-change\s*$", text, re.M):
    fail("intent.md must declare '**Lane**: quick-change'")
status_m = re.search(r"^\*\*Status\*\*:\s*(.*)$", text, re.M)
status = status_m.group(1).strip() if status_m else ""
if not re.match(r"(Approved|Archived)\b", status):
    fail(f"intent.md **Status** must be Approved or Archived (found '{status or 'none'}')")
kind_m = re.search(r"^\*\*Kind\*\*:\s*(\S+)\s*$", text, re.M)
kind = kind_m.group(1) if kind_m else ""
if kind not in KINDS:
    fail(f"intent.md **Kind** must be one of {', '.join(KINDS)} (found '{kind or 'none'}')")
for h in HEADINGS:
    if section(text, h) is None:
        fail(f"intent.md is missing '{h}'")

entry = section(text, "## Entry Check") or ""
if re.search(r"^\s*-\s*\[ \]", entry, re.M):
    fail("Entry Check has an unchecked item; route to harness-planning or bug-fixing")
if len(re.findall(r"^\s*-\s*\[[xX]\]", entry, re.M)) < ENTRY_ITEMS:
    fail(f"Entry Check must keep all {ENTRY_ITEMS} checked items")

root = Path(subprocess.run(["git", "-C", str(change_dir), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, check=True).stdout.strip())
# root holds the change record and living requirements (the common harness repo). The code under
# review lives in app_root: HARNESS_PROJECT_ROOT, else the current repo when it is an app submodule
# inside root, else the --platform app checkout when root is this common harness, else root itself
# (single-repo layout).
app_root = ADAPTER.APP_ROOT.resolve() if root.resolve() == harness_platform.COMMON_ROOT.resolve() else root
if os.environ.get("HARNESS_PROJECT_ROOT"):
    app_root = Path(os.environ["HARNESS_PROJECT_ROOT"]).resolve()
else:
    cwd_top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if cwd_top.returncode == 0:
        candidate = Path(cwd_top.stdout.strip()).resolve()
        if candidate != root.resolve() and root.resolve() in candidate.parents:
            app_root = candidate

scenario = section(text, "## Scenario Affected") or ""
specs = sorted((change_dir / "specs").glob("*.md")) if (change_dir / "specs").is_dir() else []
tests = section(text, "## Tests") or ""
if not scenario or scenario.startswith("<"):
    fail("Scenario Affected is not filled in")
elif kind in ("refactor", "test-only", "appearance"):
    if not re.match(r"None\b", scenario):
        fail(f"a {kind} must declare 'Scenario Affected: None — {kind}'")
    if specs:
        fail(f"a {kind} must not have specs/ deltas")
elif kind in ("behavior", "bug-fix", "screen"):
    if not re.search(r"[\w-]+\.md#AC-\d+", scenario):
        fail(f"a {kind} must cite '<capability>.md#AC-###' under Scenario Affected")
    if not (re.search(r"\bRED:", tests) and re.search(r"\bGREEN:", tests)):
        fail(f"a {kind} must record 'RED:' and 'GREEN:' runs under Tests")
    if kind == "bug-fix" and specs:
        fail("a bug-fix restores specified behavior and must not have specs/ deltas")
max_new_acs = MAX_NEW_ACS_SCREEN if kind == "screen" else MAX_NEW_ACS
never_required = ("API", "SEC") if kind == "screen" else NEVER_REQUIRED
if kind == "screen" and None in SCREEN.values():
    missing = ", ".join(k for k, v in SCREEN.items() if v is None)
    fail(f"the {os.environ['HARNESS_PLATFORM']} adapter has no screen-kind support ({missing}); use harness-planning")
if kind in SPEC_KINDS:
    if len(specs) != 1:
        fail(f"a {kind} change needs exactly one specs/<capability>.md delta (found {len(specs)})")
    for p in specs:
        d = p.read_text()
        if "## REMOVED Requirements" in d:
            fail(f"specs/{p.name}: quick-change deltas may not REMOVE requirements")
        added = section(d, "## ADDED Requirements")
        if added is None and "## MODIFIED Requirements" not in d:
            fail(f"specs/{p.name}: needs '## ADDED Requirements' or '## MODIFIED Requirements'")
        n_added = len(re.findall(r"^### Requirement:", added or "", re.M))
        if n_added > 1:
            fail(f"specs/{p.name}: adds {n_added} requirements (limit 1)")
        living = root / "docs/product/requirements" / p.name
        if not living.is_file():
            fail(f"specs/{p.name}: living capability file {living.relative_to(root)} not found")
        else:
            new_acs = set(AC_ID.findall(d)) - set(AC_ID.findall(living.read_text()))
            if len(new_acs) > max_new_acs:
                fail(f"specs/{p.name}: adds {len(new_acs)} new scenarios ({', '.join(sorted(new_acs))}); limit {max_new_acs}")
    approach = section(text, "## Approach")
    if approach is None:
        fail(f"a {kind} change must record '## Approach' (data flow, UiState/event changes, components)")
    else:
        filled = [l for l in approach.splitlines() if re.match(r"\s*-\s+\S", l) and "<" not in l]
        if not filled:
            fail("'## Approach' has no filled bullet; replace the <placeholders>")
    rules = section(text, "## Rule Applicability")
    if rules is None:
        fail(f"a {kind} change must record '## Rule Applicability' with all ten rows")
    else:
        for rid in RULE_IDS:
            m = re.search(rf"^\|\s*{rid}\s*\|\s*([^|]*)\|", rules, re.M)
            if not m:
                fail(f"Rule Applicability is missing the {rid} row")
                continue
            decision = m.group(1).strip()
            if not re.match(r"(Required|Not applicable — \S|Exception — approved by \S)", decision):
                fail(f"Rule Applicability {rid}: decision must be Required, 'Not applicable — <reason>', or 'Exception — approved by <user/date>' (found '{decision}')")
            elif rid in never_required and decision.startswith(("Required", "Exception")):
                fail(f"Rule Applicability {rid} is {decision.split()[0]}; that change is outside quick-change scope")
shared_approved = False
def check_design_source(what):
    src_m = re.search(r"^\*\*Design source\*\*:\s*(.*)$", text, re.M)
    if not src_m or not src_m.group(1).strip() or "<" in src_m.group(1):
        fail(f"{what} must name its '**Design source**:' (frame + node IDs, approved contract state, or design system)")

def check_ui_verification(what):
    report = change_dir / "ui_verification.json"
    try:
        states = json.loads(report.read_text()).get("state_results") or []
    except (OSError, ValueError, AttributeError):
        states = None
    if not states:
        fail(f"{what} needs ui_verification.json with state_results (run ui-verification)")
        return
    for st in states:
        if st.get("review_decision") != "approved" or st.get("result") != "PASS":
            fail(f"ui_verification.json state '{st.get('state_id', '?')}' is not approved and PASS")

if kind in VISUAL_KINDS:
    check_design_source(f"a {kind} change")
if kind == "screen":
    journey_m = re.search(r"^\*\*Journey\*\*:\s*`?([A-Z0-9][A-Z0-9-]*)`?\s*$", text, re.M)
    registry = root / "docs/product/journey-registry.yaml"
    if not journey_m:
        fail("a screen change must name its production journey: '**Journey**: <J-…-id>' registered in docs/product/journey-registry.yaml")
    elif not registry.is_file() or not re.search(rf"^\s*-\s*id:\s*{re.escape(journey_m.group(1))}\s*$",
                                                   registry.read_text(), re.M):
        fail(f"journey {journey_m.group(1)} is not registered in docs/product/journey-registry.yaml")
if kind == "appearance":
    diffs = section(text, "## Differences")
    if diffs is None:
        fail("an appearance change must record '## Differences' (reference value → current code value)")
    elif not [l for l in diffs.splitlines()
              if l.startswith("|") and "<" not in l and not re.match(r"\|[\s|:-]*\|\s*$", l)][1:]:
        fail("'## Differences' has no filled row; replace the <placeholders>")
    shared_approved = bool(re.search(r"^\*\*Shared change\*\*:\s*Approved — \S", text, re.M))

if complete:
    result = section(text, "## Result") or ""
    if not result or result.startswith("<"):
        fail("Result must record gate commands, exit codes, and test counts")
    if not status.startswith("Archived"):
        fail("--complete requires **Status**: Archived")
    if kind in SPEC_KINDS:
        for p in specs:
            living = root / "docs/product/requirements" / p.name
            if not living.is_file():
                continue  # reported above
            d, lt = p.read_text(), living.read_text()
            missing = (set(FR_ID.findall(d)) - set(FR_ID.findall(lt))) | (set(AC_ID.findall(d)) - set(AC_ID.findall(lt)))
            if missing:
                fail(f"specs/{p.name}: {', '.join(sorted(missing))} not in {living.relative_to(root)}; "
                     f"run archive-change.py instead of setting Archived by hand")
    if not re.search(r"Self-check:\s*pass\b", result, re.I):
        fail("Result must record 'Self-check: pass' (Stage 3 diff self-check)")
    if kind in VISUAL_KINDS:
        check_ui_verification(f"a {kind} change")

# --- diff scope ---
if base is None:
    for cand in ("origin/HEAD", "origin/main", "main", "origin/master", "master"):
        if git("rev-parse", "--verify", "-q", cand, check=False).returncode == 0:
            base = cand
            break
if base is None:
    print("FAIL: no base ref found; pass --base <ref>", file=sys.stderr)
    sys.exit(1)
mb = git("merge-base", "HEAD", base).stdout.strip()
changed = set(git("diff", "--name-only", mb).stdout.split())
changed |= set(git("ls-files", "--others", "--exclude-standard").stdout.split())

def on_base(path):
    return git("cat-file", "-e", f"{mb}:{path}", check=False).returncode == 0

def new_matches(pattern, path, src):
    """Matches of pattern that occur more often now than on the base (a rewrite of an existing line is not new)."""
    before = git("show", f"{mb}:{path}", check=False).stdout if on_base(path) else ""
    counts = {}
    for m in pattern.finditer(before):
        counts[m.group(0)] = counts.get(m.group(0), 0) + 1
    grown = []
    for m in pattern.finditer(src):
        if counts.get(m.group(0), 0):
            counts[m.group(0)] -= 1
        else:
            grown.append(m.group(0))
    return grown

prod_kt = []
ui_files = []
for path in sorted(changed):
    if any(p.search(path) for p in EXTRA_ALLOWED.get(kind, [])):
        continue
    if kind == "screen" and path == "docs/product/journey-registry.yaml":
        continue  # single-repo layout: the screen registers its journey
    if not any(p.search(path) for p in ALLOWED):
        scope = QC.SCOPE.format(extra=QC.EXTRA_LABELS.get(kind, ""))
        fail(f"{path}: outside quick-change scope (only {scope}, .scratch, living requirements)")
        continue
    if QC.PROD_SOURCE.search(path):
        if CONTRACT_PATH.search(path):
            fail(f"{path}: DTO/API contract changes are outside quick-change scope")
        prod_kt.append(path)
        f = app_root / path
        src = f.read_text() if f.is_file() else ""
        if kind == "screen" and None not in SCREEN.values():
            if SCREEN["SCREEN_ROOT_NAV"].search(path):
                fail(f"{path}: root or auth navigation; a new screen is reached from an existing screen (use harness-planning)")
            if not on_base(path) and SCREEN["SCREEN_NEW_FILE_FORBIDDEN"].search(path):
                fail(f"{path}: new data-layer file; a screen change uses existing repositories (use harness-planning)")
            grown = new_matches(SCREEN["SCREEN_FORBIDDEN_ADDED"], path, src)
            if grown:
                fail(f"{path}: adds {grown[0]}; a new screen gets one forward route, no new host, start destination, or deep link")
        if kind == "appearance":
            if not QC.appearance_path_ok(path):
                fail(f"{path}: {QC.APPEARANCE_PATH_MESSAGE}")
            elif QC.is_theme(path):
                if not shared_approved:
                    fail(f"{path}: theme edits change every consumer; record '**Shared change**: Approved — <user, date>'")
            elif not on_base(path):
                fail(f"{path}: {QC.NEW_APPEARANCE_FILE}")
            elif not QC.is_ui_source(src):
                fail(f"{path}: {QC.NOT_UI_FILE}")
            else:
                ui_files.append(path)
        elif QC.is_ui_source(src):
            if kind == "screen":
                ui_files.append(path)
            elif kind != "behavior":
                fail(f"{path}: {QC.CONTAINS_UI}")
            elif not on_base(path):
                fail(f"{path}: {QC.NEW_UI_FILE}")
            else:
                ui_files.append(path)
        hits = [m.group(0) for m in CONTRACT_CODE.finditer(src)]
        if kind == "screen" and SCREEN["SCREEN_NAV_CODE"] is not None:
            hits = [h for h in hits if not SCREEN["SCREEN_NAV_CODE"].search(h)]  # existing host; additions checked above
        if hits:
            fail(f"{path}: contains {hits[0]}; {QC.CONTRACT_CODE_SCOPE}")
if kind == "test-only" and prod_kt:
    fail(f"a test-only change must not modify production code ({len(prod_kt)} file(s))")
limit = {"behavior": MAX_PROD_KT_BEHAVIOR, "screen": MAX_PROD_KT_SCREEN}.get(kind, MAX_PROD_KT)
if len(prod_kt) > limit:
    fail(f"{len(prod_kt)} production {LANGUAGE} files changed (limit {limit})")
if ui_files and not re.search(r"structur", tests, re.I):
    fail(f"existing-screen UI changes need a {QC.STRUCTURAL_TEST} listed under Tests")
if kind == "behavior" and ui_files:
    # Every visible UI change gets the conformance review, not only appearance and screen changes.
    check_design_source("a behavior change that edits a screen")
    if complete:
        check_ui_verification("a behavior change that edits a screen")

if errors:
    for e in errors:
        print(f"FAIL: {e}", file=sys.stderr)
    sys.exit(1)
mode = "complete" if complete else "scope"
print(f"PASS: quick-change {change_dir.name} ({kind}, {mode}; {len(prod_kt)} production {LANGUAGE} file(s) vs {base})")
PY
