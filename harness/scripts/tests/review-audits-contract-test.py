#!/usr/bin/env python3
"""Contract test for check-review-audits.py.

Invariant: a rigorous review answers its Invariant Audit for every INV-# of intent.md and its Runtime
Hazard Audit for every hazard of the review template, and each failed row is a numbered Required Finding.
"""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(os.path.abspath(__file__)).parents[1]
CHECK = SCRIPTS / "check-review-audits.py"
TEMPLATE = SCRIPTS.parent / "templates/review-template.md"
HAZARDS = [
    "Overlapping calls, late responses, token refresh", "Retry after an unknown outcome",
    "Process death, background, resume", "Permission revoked during use", "Cancellation, leaks, main-thread work",
    "Upgrade with existing data", "Build, dependency, or native library change"]
INTENT = """# Intent

## Invariants

| ID | Must always hold | Scope | Proven by | Stories |
|---|---|---|---|---|
| INV-1 | A saved note is never lost | Logic | `notes#AC-001` | US-1 |
| INV-10 | The caret stays visible | UI | `notes#AC-002` | US-1 |

## Out of Scope
"""
ROW_1 = "| INV-1 | SaveTest#order | RestartTest#keeps | OfflineTest#keeps | N/A — writes are never retried | PASS |"
ROW_10 = "| INV-10 | CaretTest#a | CaretTest#b | N/A — no network | N/A — no network | PASS |"
YES = "| {} | Yes | Repo.kt:10 | RepoTest#late | PASS |"
NO = "| {} | No — nothing here changes it | | | N/A |"


class ReviewAuditsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="review-audits-")
        self.ws = Path(self.temp.name) / "2026-12-28-demo"

    def tearDown(self):
        self.temp.cleanup()

    def review(self, invariants=(ROW_1, ROW_10), hazards=None, findings="None"):
        rows = hazards if hazards is not None else [YES.format(HAZARDS[0]), *map(NO.format, HAZARDS[1:])]
        return "\n".join(["# Code Review", "", "## Invariant Audit", "",
                          "| Invariant | Across slices | Restart | Offline | Retry | Result |", "|---|---|---|---|---|---|",
                          *invariants, "", "## Runtime Hazard Audit", "",
                          "| Hazard | Applies? | Code path checked | Test or evidence | Result |", "|---|---|---|---|---|",
                          *rows, "", "## Required Findings", "", findings, "", "## Verdict", ""])

    def run_check(self, review, intent=INTENT):
        self.ws.mkdir(exist_ok=True)
        (self.ws / "intent.md").write_text(intent)
        report = self.ws / "code-review.md"
        report.write_text(review)
        done = subprocess.run([sys.executable, str(CHECK), str(self.ws), str(report)], capture_output=True, text=True)
        output = done.stdout + done.stderr
        self.assertNotIn("Traceback", output)
        return done.returncode, output

    def accepted(self, review, intent=INTENT):
        code, output = self.run_check(review, intent)
        self.assertEqual(code, 0, output)

    def rejected(self, wanted, review, intent=INTENT):
        code, output = self.run_check(review, intent)
        self.assertEqual(code, 1, output)
        self.assertIn(wanted, output)

    def hazard(self, row):
        return self.review(hazards=[row, *map(NO.format, HAZARDS[1:])])

    def test_answered_audits_pass(self):
        self.accepted(self.review())
        self.accepted(self.review((ROW_1.replace("SaveTest#order", r"`a \| b` SaveTest#order"), ROW_10)))

    def test_the_unfilled_template_is_rejected(self):
        template = TEMPLATE.read_text()
        part = re.search(r"(?ms)^# Code Review\n.*?(?=^# Test Review)", template).group()
        code, output = self.run_check(part)
        self.assertEqual(code, 1)
        for hazard in HAZARDS:
            self.assertIn(f"'{hazard}'", output)

    def test_every_invariant_has_exactly_one_row(self):
        self.rejected("no row for INV-10", self.review((ROW_1,)))
        self.rejected("INV-1 has 2 rows", self.review((ROW_1, ROW_1, ROW_10)))
        self.rejected("INV-3 is not in intent.md", self.review((ROW_1, ROW_10, ROW_1.replace("INV-1", "INV-3"))))
        self.rejected("no row for INV-1", self.review().replace("## Invariant Audit", "## Other"))

    def test_a_change_without_invariants_needs_no_invariant_table(self):
        none = "# Intent\n\n## Invariants\n\nNone — text change only\n"
        self.accepted(self.review(()), none)
        self.rejected("neither lists invariants nor says", self.review(()), "# Intent\n")
        self.rejected("neither lists invariants nor says", self.review(()), none.replace("text change only", "<reason>"))
        self.rejected("no row for", self.review((), hazards=[]), none)

    def test_every_hazard_has_exactly_one_row(self):
        rows = list(map(NO.format, HAZARDS))
        for index, hazard in enumerate(HAZARDS):
            self.rejected(f"no row for '{hazard}'", self.review(hazards=rows[:index] + rows[index + 1:]))
        self.rejected("has 2 rows", self.review(hazards=[*rows, rows[0]]))
        self.rejected("is not a hazard of the review template", self.review(hazards=[*rows, NO.format("Other")]))

    def test_blank_or_placeholder_answers_are_rejected(self):
        for old in ("SaveTest#order", "RestartTest#keeps", "N/A — writes are never retried"):
            for new in ("", "—", "<test>", "N/A", "N/A — ", "N/A — <reason>", "TBD"):
                with self.subTest(old=old, new=new):
                    self.rejected("INV-1", self.review((ROW_1.replace(old, new), ROW_10)))
        for result in ("", "PASS / REVISION REQUIRED", "N/A", "**PASS**"):
            with self.subTest(result=result):
                self.rejected("INV-1 Result must be", self.review((ROW_1.replace("| PASS |", f"| {result} |"), ROW_10)))

    def test_a_passing_hazard_names_its_code_path_and_evidence(self):
        row = YES.format(HAZARDS[0])
        for old in ("Repo.kt:10", "RepoTest#late"):
            for new in ("", "N/A — not needed"):
                with self.subTest(old=old, new=new):
                    self.rejected(HAZARDS[0], self.hazard(row.replace(old, new)))
        self.rejected("Applies? must", self.hazard(row.replace("Yes", "")))
        self.rejected("Applies? must", self.hazard(row.replace("Yes", "No — unrelated")))

    def test_a_hazard_that_does_not_apply_gives_a_reason(self):
        for answer in ("", "No", "No — <reason>", "Yes"):
            with self.subTest(answer):
                self.rejected("Applies? must", self.hazard(f"| {HAZARDS[0]} | {answer} | | | N/A |"))

    def test_a_failed_row_is_a_numbered_required_finding(self):
        failed = self.review((ROW_1.replace("PASS", "REVISION REQUIRED"), ROW_10))
        self.rejected("INV-1 is REVISION REQUIRED but no numbered Required Finding names it", failed)
        for text, ok in (("1. Repo.kt:3 — INV-1: replays a save", True), ("1. Repo.kt:3 — INV-10: caret", False),
                         ("INV-1 replays a save", False), ("1. Repo.kt:3 — replays a save\n   (INV-1)", True)):
            with self.subTest(text):
                review = failed.replace("Findings\n\nNone", f"Findings\n\n{text}")
                self.accepted(review) if ok else self.rejected("no numbered Required Finding", review)
        failed = self.hazard(YES.format(HAZARDS[0]).replace("PASS", "REVISION REQUIRED"))
        self.rejected("no numbered Required Finding", failed)
        self.accepted(failed.replace("Findings\n\nNone", f"Findings\n\n1. Repo.kt:3 — {HAZARDS[0]}: old result wins"))

    def test_older_workspaces_are_not_checked(self):
        self.ws = self.ws.with_name("2026-12-27-demo")
        self.accepted("# Code Review\n")


if __name__ == "__main__":
    unittest.main(verbosity=1)
