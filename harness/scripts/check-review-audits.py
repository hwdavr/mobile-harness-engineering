#!/usr/bin/env python3
"""Check that a rigorous review answered its Invariant Audit and Runtime Hazard Audit.

  check-review-audits.py <workspace> <file with the Code Review part>

Run by check-evaluation-fix-contract.sh. The invariants come from the workspace's intent.md and the hazards
from harness/templates/review-template.md. A failed row must be named by a numbered Required Finding, because
the fix pass closes only those. It proves that each question was answered, not that the answer is right.

Exit codes: 0 answered, or the workspace is older than the invariants rule; 1 otherwise; 2 usage error.
"""

from __future__ import annotations

import importlib.util
import os
import re
import sys
from pathlib import Path

SCRIPTS = Path(os.path.abspath(__file__)).parent
sys.path.insert(0, str(SCRIPTS / "lib"))
import slice_plan as slp  # noqa: E402

TEMPLATE = SCRIPTS.parent / "templates/review-template.md"
INVARIANT_AUDIT = ["Invariant", "Across slices", "Restart", "Offline", "Retry", "Result"]
HAZARD_AUDIT = ["Hazard", "Applies?", "Code path checked", "Test or evidence", "Result"]
FAILED = "REVISION REQUIRED"


def spec_rules():
    """check-spec-plan-consistency.py, which owns the invariants table and its start date."""
    spec = importlib.util.spec_from_file_location("spec_plan", SCRIPTS / "check-spec-plan-consistency.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["spec_plan"] = module
    spec.loader.exec_module(module)
    return module


def rows(text: str, heading: str, columns: list[str]) -> list[dict[str, str]]:
    body = (slp.section(text, heading) or "").replace(r"\|", "¦")  # an escaped pipe is not a column
    try:
        return slp.table(body, columns)
    except slp.PlanError as error:
        raise slp.PlanError(f"'## {heading}': {error}") from error


def answered(cell: str) -> bool:
    """A written answer: not blank, not template text, and `N/A` or `No` only with a reason."""
    text = slp._strip(cell)
    reason = re.fullmatch(r"(?:N/A|No)\b[^\w<]*(.*)", text, re.I)
    text = reason.group(1) if reason else text
    return bool(re.search(r"\w", text)) and not re.match(r"<|TBD\b|TODO\b", text, re.I)


def one_row_each(audit: str, found: list[str], wanted: list[str], unknown: str) -> list[str]:
    quote = (lambda name: name) if audit.startswith("Invariant") else (lambda name: f"'{name}'")
    out = [f"{audit} has no row for {quote(name)}" for name in wanted if name not in found]
    out += [f"{audit}: {quote(name)} has {found.count(name)} rows" for name in wanted if found.count(name) > 1]
    return out + [f"{audit}: {quote(name)} {unknown}" for name in found if name not in wanted]


def problems(workspace: Path, review: str, rules) -> list[str]:
    intent = workspace / "intent.md"
    intent_text = intent.read_text(encoding="utf-8") if intent.is_file() else ""
    invariants = [slp._strip(row["ID"]) for row in rows(intent_text, "Invariants", rules.INVARIANT_COLUMNS)]
    out = []
    if not invariants and not re.search(r"^None — [^\s<]", slp.section(intent_text, "Invariants") or "", re.M):
        out.append("intent.md neither lists invariants nor says 'None — <reason>'")
    findings = re.findall(r"(?ms)^\d+\..*?(?=^\d+\.|\Z)", slp.section(review, "Required Findings") or "")

    def check_result(audit: str, name: str, result: str, allowed: tuple[str, ...]) -> None:
        if result not in allowed:
            out.append(f"{audit}: {name} Result must be {' or '.join(allowed)} (found '{result}')")
        named = rf"(?<!\w){re.escape(name.strip(chr(39)))}(?!\w)"
        if result == FAILED and not any(re.search(named, " ".join(item.split()), re.I) for item in findings):
            out.append(f"{audit}: {name} is {FAILED} but no numbered Required Finding names it")

    audit = "Invariant Audit"
    table = rows(review, audit, INVARIANT_AUDIT)
    out += one_row_each(audit, [slp._strip(row["Invariant"]) for row in table], invariants, "is not in intent.md")
    for row in table:
        name = slp._strip(row["Invariant"])
        out += [f"{audit}: {name} '{column}' needs a test, a code path, or 'N/A — <reason>'"
                for column in INVARIANT_AUDIT[1:-1] if not answered(row[column])]
        check_result(audit, name, row["Result"], ("PASS", FAILED))

    audit = "Runtime Hazard Audit"
    hazards = [row["Hazard"] for row in rows(TEMPLATE.read_text(encoding="utf-8"), audit, HAZARD_AUDIT)]
    table = rows(review, audit, HAZARD_AUDIT)
    out += one_row_each(audit, [row["Hazard"] for row in table], hazards, "is not a hazard of the review template")
    for row in table:
        name, applies, result = f"'{row['Hazard']}'", row["Applies?"], row["Result"]
        check_result(audit, name, result, ("PASS", FAILED, "N/A"))
        if result == "N/A":
            if not re.match(r"(?:No|N/A)\b", applies, re.I) or not answered(applies):
                out.append(f"{audit}: {name} Applies? must say 'No — <reason>' when the Result is N/A")
            continue
        if not re.match(r"Yes\b", applies, re.I):
            out.append(f"{audit}: {name} Applies? must say Yes when the Result is not N/A")
        out += [f"{audit}: {name} '{column}' is not answered" for column in HAZARD_AUDIT[2:4]
                if not answered(row[column]) or (result == "PASS" and re.match(r"(?:N/A|No)\b", row[column], re.I))]
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    workspace, report = Path(argv[0]).resolve(), Path(argv[1])
    rules = spec_rules()
    if workspace.name[:10] < rules.INVARIANTS_FROM:
        return 0
    try:
        found = problems(workspace, report.read_text(encoding="utf-8"), rules)
    except (OSError, slp.PlanError) as error:
        found = [str(error)]
    for problem in found:
        print(f"FAIL: {problem}", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
