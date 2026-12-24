#!/usr/bin/env python3
"""Report the rules a change triggers and the checks they require (.agents/project-rules.yml).

  required-checks.py --platform android|ios [--base REF] [--head REF] [--common-base REF] [--common-head REF]
                     [--record <intent.md | implementation-plan.md>] [--json]

The diff is the app checkout's: --base defaults to the merge base with the default branch, --head to the
working tree. The shared API contract is diffed in the common repo in the same way; with --base or --head
alone it is not evaluated unless --common-base is given.

--record compares the result with the record's ## Rule Applicability rows and lists every triggered rule
the record does not mark Required or excepted.

REPORT ONLY: findings do not change the exit status and this is not gate evidence. A rule that is not
triggered is undecided, not Not applicable. Exit codes: 0 report printed, 2 usage, registry, or git error.
"""

from __future__ import annotations

import os
import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

SCRIPTS = Path(os.path.abspath(__file__)).parent
COMMON_ROOT = SCRIPTS.parents[1].resolve()
sys.path.insert(0, str(SCRIPTS / "lib"))
import rule_triggers as rt  # noqa: E402

_spec = importlib.util.spec_from_file_location("resolve_rules", SCRIPTS / "resolve-rules.py")
registry = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(registry)


def recorded_decisions(path: Path) -> dict[str, str]:
    """Rule ID -> Decision cell of the record's Rule Applicability table (the column position varies)."""
    section = re.search(r"^## Rule Applicability\s*$(.*?)(?=^## |\Z)", path.read_text(encoding="utf-8"), re.M | re.S)
    if not section:
        raise registry.RegistryError(f"{path} has no '## Rule Applicability' section")
    column, decisions = None, {}
    for line in section.group(1).splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")] if line.startswith("|") else []
        if cells and cells[0] == "Rule ID":
            column = next((i for i, cell in enumerate(cells) if cell.startswith("Decision")), None)
        elif column is not None and len(cells) > column and cells[0] in registry.MATRIX_IDS:
            decisions[cells[0]] = cells[column]
    if not decisions:
        raise registry.RegistryError(f"{path} has no readable Rule Applicability rows")
    return decisions


def evaluate(root: Path, platform: str, app: rt.Change, common: rt.Change | None, record: Path | None) -> dict:
    _, rules = registry.load_registry(root)
    checks = registry.load_checks(root)
    hits = rt.detect(root, platform, app, common)
    decisions = recorded_decisions(record) if record else {}
    rows = []
    for rule_id in registry.MATRIX_IDS:
        rule = rules[rule_id]
        triggers = {name: hits[name] for name in rule.get("triggers", []) if hits[name]}
        state = "always" if "triggers" not in rule else "triggered" if triggers else "undecided"
        row = {"rule": rule_id, "state": state, "triggers": triggers,
               "not_evaluated": [name for name in rule.get("triggers", []) if hits[name] is None],
               "checks": rule.get("enforcement", []) if triggers else []}
        if record:
            row["decision"] = decisions.get(rule_id, "missing")
            row["conflict"] = state == "triggered" and not row["decision"].startswith(("Required", "Exception — approved by "))
        rows.append(row)
    needed = dict.fromkeys(name for row in rows for name in row["checks"])
    return {"report_only": True, "platform": platform, "base": app.base, "head": app.head or "working tree",
            "changed_files": len(app.files), "rules": rows, "checks": {name: checks[name] for name in needed}}


def print_report(report: dict) -> None:
    print(f"REPORT ONLY · {report['platform']} · {report['base'][:12]}..{report['head'][:12]} · "
          f"{report['changed_files']} changed file(s)")
    if not report["changed_files"]:
        print("No app changes against this base; check --base.")
    for row in report["rules"]:
        if row["state"] == "triggered":
            print(f"{row['rule']}: Required")
            for name, files in row["triggers"].items():
                more = f" (+{len(files) - 3} more)" if len(files) > 3 else ""
                print(f"  {name}: {', '.join(files[:3])}{more}")
    undecided = [row["rule"] for row in report["rules"] if row["state"] == "undecided"]
    if undecided:
        print(f"Not triggered, still a judgement: {', '.join(undecided)}")
    skipped = sorted({name for row in report["rules"] for name in row["not_evaluated"]})
    if skipped:
        print(f"Not evaluated (pass --common-base): {', '.join(skipped)}")
    if report["checks"]:
        print("Required checks, besides the baseline that always runs:")
    for name, check in report["checks"].items():
        target = check.get("script") or check.get("skill")
        state = "missing (not run)" if check.get("status") == "missing" else check["kind"] + (f": {target}" if target else "")
        print(f"  {name} — {check['title']} [{state}]")
    for row in report["rules"]:
        if row.get("conflict"):
            print(f"CONFLICT {row['rule']}: triggered by {', '.join(row['triggers'])}, recorded as '{row['decision']}'")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platform", choices=registry.PLATFORMS, required=True)
    for flag in ("--base", "--head", "--common-base", "--common-head"):
        ap.add_argument(flag, metavar="REF")
    ap.add_argument("--record", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--root", type=Path, default=COMMON_ROOT, help="common root (default: this script's repository)")
    args = ap.parse_args()
    if args.common_head and not args.common_base:
        ap.error("--common-head needs --common-base")
    root = args.root.resolve()
    try:
        app = rt.Change(root / args.platform, args.base, args.head)
        replay = (args.base or args.head) and not args.common_base
        common = None if replay else rt.Change(root, args.common_base, args.common_head)
        report = evaluate(root, args.platform, app, common, args.record)
    except (rt.TriggerError, registry.RegistryError, OSError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False)) if args.json else print_report(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
