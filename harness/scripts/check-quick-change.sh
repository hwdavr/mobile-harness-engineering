#!/usr/bin/env bash
# Validate a fast-mode (quick-change) or standard-mode (standard-change) intent.md record and, in fast
# mode, the diff scope it covers. Run once per affected app; the record's **Platforms** must name it.
# Usage: check-quick-change.sh --platform <android|ios> <change-dir> [--complete] [--base <ref>]
#   **Mode**: fast (legacy: **Lane**: quick-change) — kind layers, scenario counts, and diff scope below
#               (no changed-file cap; config: version bumps and existing values in CONFIG_FILES only); behavior/screen
#               need Status Approved, other kinds Approved or 'Requested by user'; headings follow
#               standard-change (Acceptance Criteria, Decisions, Verification mapping every cited AC-###;
#               legacy records: Scenario Affected, Approach, Tests, without the mapping check)
#   **Mode**: standard — record only (no diff scope): headings, ten Rule Applicability rows (SEC Required
#               needs a recorded **Mode override**), AC-### under Acceptance Criteria, every delta AC-###
#               under Verification, no open question; --complete: Archived, Result with 'Review:' and
#               'Self-check: pass', delta merged, override review file, ui_verification.json when SUI Required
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
import ui_report  # noqa: E402
import test_tags  # noqa: E402
import quick_completion  # noqa: E402
from retired_capabilities import archive_for  # noqa: E402

ADAPTER = harness_platform.load(os.environ["HARNESS_PLATFORM"])
QC = ADAPTER.QUICK_CHANGE
LANGUAGE = ADAPTER.LANGUAGE
# Fast mode is bounded by kind, layers, scenario counts, and the router's risk triggers, never by a
# changed-file count.
MAX_NEW_ACS = 3
MAX_NEW_ACS_SCREEN = 5
ENTRY_ITEMS = 5
RULE_IDS = ("ARCH", "IMPL", "TEST", "SUI", "L10N", "NAV", "API", "OBS", "ANL", "SEC")
NEVER_REQUIRED = ("NAV", "API", "SEC")
HEADINGS = ["## Intent", "## Entry Check", "## Acceptance Criteria", "## Verification", "## Result"]
# Records written before the headings followed standard-change (Files was required, now dropped).
LEGACY_HEADINGS = {"## Acceptance Criteria": "## Scenario Affected", "## Verification": "## Tests",
                   "## Decisions": "## Approach"}
ALLOWED = QC.ALLOWED + [
    re.compile(r"^\.scratch/"),
    re.compile(r"^docs/product/requirements/[^/]+\.md$"),
]
EXTRA_ALLOWED = QC.EXTRA_ALLOWED
KINDS = ("refactor", "behavior", "bug-fix", "test-only", "appearance", "screen", "config")
NO_AC_KINDS = ("refactor", "test-only", "appearance", "config")  # Acceptance Criteria: None — <kind>
# config: a dependency patch/minor bump or a change to an existing config value, in the adapter's
# QUICK_CHANGE.CONFIG_FILES only; each changed line must match the file's allowed-line patterns and the
# keys (dependency coordinates, plugin ids, config keys) must be the same before and after.
CONFIG_FILES = getattr(QC, "CONFIG_FILES", None)
# Every kind but config: the project file that must list each test file (iOS), checked by QC.test_registration_error.
TEST_PROJECT_FILE = getattr(QC, "TEST_PROJECT_FILE", None)
COMMENT_LINE = re.compile(r"^\s*(?://|#\s|#$)")
SPEC_KINDS = ("behavior", "screen")      # one specs/ delta, Decisions, Rule Applicability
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
PLATFORM = os.environ["HARNESS_PLATFORM"]
if complete:
    try:
        quick_completion.clear_receipt(change_dir, PLATFORM)
    except (OSError, ValueError) as exc:
        print(f"FAIL: cannot invalidate completion receipt: {exc}", file=sys.stderr)
        sys.exit(1)
if not intent_path.is_file():
    print(f"FAIL: {change_dir} has no intent.md", file=sys.stderr)
    sys.exit(1)
text = intent_path.read_text()


def check_impact_code(code_line):
    """Code under '## Impact': screens and components in a tagged workspace, source paths in an older one."""
    empty = not code_line or "<" in code_line
    if not tagged:
        if empty or not (re.search(r"[\w.-]+/[\w/.-]*\w\.\w+", code_line) or code_line.startswith("none —")):
            fail("'## Impact' Code must cite at least one source path, or 'none — <reason>'")
    elif empty:
        fail("'## Impact' Code must name the affected screens and components, or 'none — <reason>'")
    elif re.search(r"\b[\w-]+\.(?:kt|swift)\b", code_line):
        fail("'## Impact' Code names screens and components, not source files")

def check_no_test_names(verification):
    """A tagged workspace plans what is checked; each test carries the ID in its own comment.
    RED:/GREEN: lines are run records and may quote the command that ran."""
    planned = "\n".join(line for line in verification.splitlines() if not re.search(r"\b(?:RED|GREEN):", line))
    named = re.search(r"\b\w*Tests?[.#][a-z]\w*|\b[\w-]+\.(?:kt|swift)\b", planned)
    if named:
        fail(f"'## Verification' names a test file or function ({named.group(0)}); say what is checked, "
             "and tag the test with the ID instead")

def check_tagged_acs(acceptance, spec_files, project_root):
    """Every AC this change owns has a test tagged <capability>#AC-###, and each of them passed."""
    wanted = test_tags.ac_tags(acceptance)
    for p in spec_files:
        delta = re.sub(r"(?ms)^## REMOVED Requirements.*?(?=^## |\Z)", "", p.read_text())
        wanted += [f"{p.stem}#{ac}" for ac in sorted(set(AC_ID.findall(delta)))]
    if not wanted:
        return
    with test_tags.recorded_sources(ADAPTER, change_dir, project_root) as sources:
        tests, ran = test_tags.scan(ADAPTER, sources), []
    for tag in dict.fromkeys(wanted):
        found = test_tags.find(tests, tag)
        if not found:
            fail(f"no {PLATFORM} test is tagged {tag} (add the tag in a comment above the test)")
        ran.extend(found)
    if ran:
        error = test_tags.result_error(ADAPTER, change_dir, PLATFORM, ran)
        if error:
            fail(error)

def ui_states(change: Path):
    """state_results of this platform's conformance report: ui_verification.json, keyed by platform for a
    shared Android and iOS change (lib/ui_report.py); a legacy change may keep ui_verification.<platform>.json.
    None when the report is missing or unreadable."""
    try:
        data = ui_report.load(ui_report.path(change, PLATFORM), PLATFORM)
        return data.get("state_results") or []
    except (OSError, ValueError, AttributeError, ui_report.ReportError):
        return None

def resolve_app_root(root):
    """Where the code under review lives: HARNESS_PROJECT_ROOT, else the current repo when it is an app
    submodule inside root, else the --platform app checkout when root is the common harness, else root
    itself (single-repo layout)."""
    if os.environ.get("HARNESS_PROJECT_ROOT"):
        return Path(os.environ["HARNESS_PROJECT_ROOT"]).resolve()
    cwd_top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if cwd_top.returncode == 0:
        candidate = Path(cwd_top.stdout.strip()).resolve()
        if candidate != root.resolve() and root.resolve() in candidate.parents:
            return candidate
    return ADAPTER.APP_ROOT.resolve() if root.resolve() == harness_platform.COMMON_ROOT.resolve() else root

# Dated test_tags.TAGGED_FROM or later: the record names no tests; tagged tests prove its criteria.
tagged = test_tags.tagged_mode(change_dir)

# --- mode and platforms ---
mode_m = re.search(r"^\*\*Mode\*\*:\s*(\S+)\s*$", text, re.M)
if mode_m:
    MODE = mode_m.group(1)
elif re.search(r"^\*\*Lane\*\*:\s*quick-change\s*$", text, re.M):
    MODE = "fast"  # legacy quick-change record
else:
    MODE = ""
if MODE not in ("fast", "standard"):
    hint = "; rigorous mode uses harness-planning and its plan gates" if MODE == "rigorous" else ""
    print(f"FAIL: intent.md must declare '**Mode**: fast' or '**Mode**: standard' (legacy fast records: "
          f"'**Lane**: quick-change'; found '{MODE or 'none'}'){hint}",
          file=sys.stderr)
    sys.exit(1)
platforms_m = re.search(r"^\*\*Platforms\*\*:\s*(.*)$", text, re.M)
platforms = [s.strip().lower() for s in re.split(r"[,/+]| and ", platforms_m.group(1))] if platforms_m else []
if platforms_m and PLATFORM not in platforms:
    fail(f"**Platforms** ({platforms_m.group(1).strip()}) does not name {PLATFORM}; run the gate only for affected apps")
if MODE == "standard" and not platforms_m:
    fail("a standard record must declare '**Platforms**: android, ios' (or one of them)")
status_m = re.search(r"^\*\*Status\*\*:\s*(.*)$", text, re.M)
status = status_m.group(1).strip() if status_m else ""

if MODE == "standard":
    STD_HEADINGS = ["## Intent", "## Mode Reason", "## Scope", "## Acceptance Criteria", "## Rule Applicability",
                    "## Decisions", "## Verification", "## Open Questions", "## Result"]
    if not re.match(r"(Approved|Archived)\b", status):
        fail(f"a standard intent.md **Status** must be Approved or Archived (found '{status or 'none'}')")
    for h in STD_HEADINGS:
        body = section(text, h)
        if body is None:
            fail(f"intent.md is missing '{h}'")
        elif h not in ("## Result", "## Open Questions") and (not body or body.startswith("<")):
            fail(f"'{h}' is not filled in")
    std_root = Path(subprocess.run(["git", "-C", str(change_dir), "rev-parse", "--show-toplevel"],
                                   capture_output=True, text=True, check=True).stdout.strip())
    override = re.search(r"^\*\*Mode override\*\*:\s*standard — approved by \S", text, re.M)
    decisions = {}
    rules = section(text, "## Rule Applicability") or ""
    for rid in RULE_IDS:
        m = re.search(rf"^\|\s*{rid}\s*\|\s*([^|]*)\|", rules, re.M)
        if not m:
            fail(f"Rule Applicability is missing the {rid} row")
            continue
        decisions[rid] = m.group(1).strip()
        if not re.match(r"(Required|Not applicable — \S|Exception — approved by \S)", decisions[rid]):
            fail(f"Rule Applicability {rid}: decision must be Required, 'Not applicable — <reason>', or "
                 f"'Exception — approved by <user/date>' (found '{decisions[rid]}')")
    sec_required = decisions.get("SEC", "").startswith(("Required", "Exception"))
    if sec_required and not override:
        fail("Rule Applicability SEC is Required: that is Rigorous mode (harness-planning) unless the user "
             "overrode it ('**Mode override**: standard — approved by <user, YYYY-MM-DD>')")
    open_q = section(text, "## Open Questions") or ""
    if status.startswith(("Approved", "Archived")) and (
            "NEEDS CLARIFICATION" in open_q or re.search(r"^\s*[-*]\s+\S", open_q, re.M)):
        fail("an Approved standard record has open questions; resolve them first")
    if not re.search(r"\bAC-\d+", section(text, "## Acceptance Criteria") or ""):
        fail("Acceptance Criteria must cite AC-### (specs/ delta or existing <capability>.md#AC-###)")
    # Impact comes from impact-analysis before approval; records archived before it existed are exempt.
    impact = section(text, "## Impact")
    if not status.startswith("Archived") or impact is not None:
        if impact is None:
            fail("intent.md is missing '## Impact' (run the impact-analysis skill before approval)")
        else:
            def impact_line(label):
                m = re.search(rf"^\s*-\s*\*\*{label}[^*]*\*\*:\s*(.*)$", impact, re.M)
                return m.group(1).strip() if m else None
            code_line, req_line = impact_line("Code"), impact_line("Related requirements")
            if code_line is None or req_line is None:
                fail("'## Impact' needs '- **Code**:' and '- **Related requirements …**:' lines (impact-analysis output)")
            else:
                check_impact_code(code_line)
                if "<" in req_line or not (re.search(r"[\w-]+\.md#(?:AC|FR)-\d+", req_line)
                                           or req_line.startswith("none —")):
                    fail("'## Impact' Related requirements must cite <capability>.md#AC-###, or 'none — <reason>'")
    verification = section(text, "## Verification") or ""
    if tagged:
        check_no_test_names(verification)
    std_specs = sorted((change_dir / "specs").glob("*.md")) if (change_dir / "specs").is_dir() else []
    for p in std_specs:
        for ac in sorted(set(AC_ID.findall(p.read_text()))):
            if not re.search(rf"\b{ac}\b", verification):
                fail(f"specs/{p.name}: {ac} has no test mapped under '## Verification'")
    sui = decisions.get("SUI", "").startswith(("Required", "Exception"))
    if sui:
        src_m = re.search(r"^\*\*Design source\*\*:\s*(.*)$", text, re.M)
        if not src_m or not src_m.group(1).strip() or "<" in src_m.group(1):
            fail("SUI is Required: name the '**Design source**:' (frame + node IDs, approved contract state, or design system)")
    if complete:
        result = section(text, "## Result") or ""
        if not result or result.startswith("<"):
            fail("Result must record gate commands, exit codes, and test counts per platform")
        if not status.startswith("Archived"):
            fail("--complete requires **Status**: Archived (archive-change.py)")
        if not re.search(r"^\s*[-*]?\s*Review:\s*\S", result, re.M):
            fail("Result must record 'Review: <self-review | independent: <path>> — …'")
        if not re.search(r"Self-check:\s*pass\b", result, re.I):
            fail("Result must record 'Self-check: pass'")
        tasks_file = change_dir / "tasks.md"
        if tasks_file.is_file():
            task_lines = re.findall(r"^\s*-\s*\[([ xX])\]\s*(T\d+)\b(.*)$", tasks_file.read_text(), re.M)
            if not task_lines:
                fail("tasks.md has no '- [ ] T### …' tasks (tasks-template.md)")
            for box, tid, rest in task_lines:
                if box == " ":
                    fail(f"tasks.md: {tid} is unchecked; finish it or move it out of the approved scope with the user")
                elif not re.search(r"\b[0-9a-f]{7,40}\b", rest):
                    fail(f"tasks.md: {tid} is checked without a commit hash")
        if sec_required:
            m = re.search(r"Review:\s*independent:\s*`?([^`\s]+)`?", result)
            if not m or not (change_dir / m.group(1)).is_file() and not (std_root / m.group(1)).is_file():
                fail("a SEC override needs an independent review report (evaluator): 'Review: independent: <existing path>'")
        for p in std_specs:
            living = std_root / "docs/product/requirements" / p.name
            archived = archive_for(std_root, p.name) if not living.is_file() else None
            published = archived or living
            d = p.read_text()
            lt = published.read_text() if published.is_file() else ""
            missing = (set(FR_ID.findall(d)) - set(FR_ID.findall(lt))) | (set(AC_ID.findall(d)) - set(AC_ID.findall(lt)))
            if missing:
                fail(f"specs/{p.name}: {', '.join(sorted(missing))} not in {published.relative_to(std_root)}; run archive-change.py")
        if sui:
            states = ui_states(change_dir)
            if not states:
                fail("SUI is Required: ui_verification.json needs state_results (run ui-verification)")
            for st in states or []:
                if st.get("review_decision") != "approved" or st.get("result") != "PASS":
                    fail(f"ui_verification.json state '{st.get('state_id', '?')}' is not approved and PASS")
        if tagged:
            check_tagged_acs(section(text, "## Acceptance Criteria") or "", std_specs, resolve_app_root(std_root))
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        sys.exit(1)
    print(f"PASS: standard {change_dir.name} ({PLATFORM}, {'complete' if complete else 'record'})")
    sys.exit(0)

# --- fast-mode record ---
kind_m = re.search(r"^\*\*Kind\*\*:\s*(\S+)\s*$", text, re.M)
kind = kind_m.group(1) if kind_m else ""
if kind not in KINDS:
    fail(f"intent.md **Kind** must be one of {', '.join(KINDS)} (found '{kind or 'none'}')")
def fast_section(heading):
    """The section under its current heading, else under its legacy name."""
    body = section(text, heading)
    if body is None and heading in LEGACY_HEADINGS:
        body = section(text, LEGACY_HEADINGS[heading])
    return body

legacy_record = any(section(text, old) is not None for old in LEGACY_HEADINGS.values())
for h in HEADINGS:
    if fast_section(h) is None:
        fail(f"intent.md is missing '{h}'")
if kind in SPEC_KINDS and not re.match(r"(Approved|Archived)\b", status):
    fail(f"a {kind} change decides product behavior: **Status** must be Approved or Archived (found '{status or 'none'}')")
elif not re.match(r"(Approved|Archived|Requested by user)\b", status):
    fail(f"intent.md **Status** must be Approved or Archived, or 'Requested by user — <date>' for kinds that decide no behavior (found '{status or 'none'}')")

entry = section(text, "## Entry Check") or ""
if re.search(r"^\s*-\s*\[ \]", entry, re.M):
    fail("Entry Check has an unchecked item; raise the mode and return to harness-router")
if len(re.findall(r"^\s*-\s*\[[xX]\]", entry, re.M)) < ENTRY_ITEMS:
    fail(f"Entry Check must keep all {ENTRY_ITEMS} checked items")

root = Path(subprocess.run(["git", "-C", str(change_dir), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, check=True).stdout.strip())
# root holds the change record and living requirements (the common harness repo). The code under
# review lives in app_root (resolve_app_root).
app_root = resolve_app_root(root)

scenario = fast_section("## Acceptance Criteria") or ""
specs = sorted((change_dir / "specs").glob("*.md")) if (change_dir / "specs").is_dir() else []
tests = fast_section("## Verification") or ""
if tagged:
    check_no_test_names(tests)
if not scenario or scenario.startswith("<"):
    fail("Acceptance Criteria is not filled in")
elif kind in NO_AC_KINDS:
    if not re.match(r"None\b", scenario):
        fail(f"a {kind} must declare 'Acceptance Criteria: None — {kind}'")
    if specs:
        fail(f"a {kind} must not have specs/ deltas")
elif kind in ("behavior", "bug-fix", "screen"):
    cited = re.search(r"[\w-]+\.md#AC-\d+", scenario) if kind == "bug-fix" else re.search(r"\bAC-\d+", scenario)
    if not cited:
        form = "the violated '<capability>.md#AC-###'" if kind == "bug-fix" else "'AC-###' (specs/ delta or <capability>.md#AC-###)"
        fail(f"a {kind} must cite {form} under Acceptance Criteria")
    if not (re.search(r"\bRED:", tests) and re.search(r"\bGREEN:", tests)):
        fail(f"a {kind} must record 'RED:' and 'GREEN:' runs under Verification")
    if not legacy_record:
        for ac in sorted(set(re.findall(r"\bAC-\d+", scenario))):
            if not re.search(rf"\b{ac}\b", tests):
                fail(f"{ac} has no test mapped under '## Verification'")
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
    approach = fast_section("## Decisions")
    if approach is None:
        fail(f"a {kind} change must record '## Decisions' (data flow, UiState/event changes, components)")
    else:
        filled = [l for l in approach.splitlines() if re.match(r"\s*-\s+\S", l) and "<" not in l]
        if not filled:
            fail("'## Decisions' has no filled bullet; replace the <placeholders>")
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
    states = ui_states(change_dir)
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
    if tagged and kind not in NO_AC_KINDS:
        check_tagged_acs(scenario, specs, app_root)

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

def config_line_violations(path, patterns):
    """Changed lines of a config file that are not allowed, plus added or removed keys."""
    diff = git("diff", "-U0", mb, "--", path).stdout
    added_keys, removed_keys, bad = [], [], []
    for line in diff.splitlines():
        if line.startswith(("+++", "---")) or not line.startswith(("+", "-")):
            continue
        body = line[1:]
        if not body.strip() or COMMENT_LINE.match(body):
            continue
        m = next((m for m in (p.search(body) for p in patterns) if m), None)
        if m is None:
            bad.append(body.strip())
            continue
        key = m.groupdict().get("key")
        if key:
            (added_keys if line.startswith("+") else removed_keys).append(key)
    if bad:
        return [f"{path}: '{bad[0]}' is not a version or existing-value change"]
    if sorted(added_keys) != sorted(removed_keys):
        new = sorted(set(added_keys) - set(removed_keys)) or sorted(set(removed_keys) - set(added_keys))
        return [f"{path}: adds or removes {new[0]}; a config change bumps or edits existing entries only"]
    return []

if kind == "config" and CONFIG_FILES is None:
    fail(f"the {PLATFORM} adapter has no config-kind support (QUICK_CHANGE.CONFIG_FILES); use standard-change")
config_changed = []
prod_kt = []
ui_files = []
for path in sorted(changed):
    if kind == "config" and CONFIG_FILES:
        patterns = next((lines for pat, lines in CONFIG_FILES if pat.search(path)), None)
        if patterns is not None:
            if not on_base(path):
                fail(f"{path}: new config file; a config change edits existing files only")
            else:
                for v in config_line_violations(path, patterns):
                    fail(v)
            config_changed.append(path)
            continue
    if any(p.search(path) for p in EXTRA_ALLOWED.get(kind, [])):
        continue
    if TEST_PROJECT_FILE is not None and TEST_PROJECT_FILE.search(path) and on_base(path):
        project = app_root / path
        error = QC.test_registration_error(git("show", f"{mb}:{path}").stdout, project.read_text() if project.is_file() else "")
        if error:
            fail(f"{path}: {error}; a quick change only registers test files there")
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
if kind in ("test-only", "config") and prod_kt:
    fail(f"a {kind} change must not modify production code ({len(prod_kt)} file(s))")
if kind == "config" and CONFIG_FILES is not None and not config_changed:
    fail("a config change must edit at least one config file (QUICK_CHANGE.CONFIG_FILES)")
if ui_files and not re.search(r"structur", tests, re.I):
    fail(f"existing-screen UI changes need a {QC.STRUCTURAL_TEST} listed under Verification")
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
if complete:
    try:
        quick_completion.record_success(change_dir, PLATFORM, text)
    except (OSError, ValueError) as exc:
        print(f"FAIL: cannot record fast-mode completion: {exc}", file=sys.stderr)
        sys.exit(1)
print(f"PASS: quick-change {change_dir.name} (fast, {kind}, {PLATFORM}, {mode}; {len(prod_kt)} production {LANGUAGE} file(s)"
      f"{f', {len(config_changed)} config file(s)' if config_changed else ''} vs {base})")
PY
