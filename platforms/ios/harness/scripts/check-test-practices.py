#!/usr/bin/env python3
"""Check unambiguous Swift test anti-patterns without matching comments or string contents."""

import argparse
import re
from pathlib import Path

import swift_test_source


CONSTANT_ASSERTION = re.compile(
    r"\bXCTAssertTrue\s*\(\s*true\s*[,)]|\bXCTAssertFalse\s*\(\s*false\s*[,)]|"
    r"#(?:expect|require)\s*\(\s*true\s*[,)]"
)
ATTRIBUTE = re.compile(r"@(?:Testing\.)?(Test|Suite)\b")
DISABLED = re.compile(r"\.disabled\b(?!\s*\(\s*(?:if|when)\s*:)")
EMPTY_METHOD = re.compile(r"\bfunc\s+\w+\s*\([^{}]*?\)\s*(?:async\s+)?(?:throws\s*)?\{\s*\}")


def attribute_end(code, start):
    """Return the end of the optional, balanced attribute argument list."""
    start = re.match(r"\s*", code[start:]).end() + start
    if start == len(code) or code[start] != "(":
        return start
    depth = 0
    for index in range(start, len(code)):
        depth += {"(": 1, ")": -1}.get(code[index], 0)
        if depth == 0:
            return index + 1
    return start


def has_disabled_trait(code, start, end):
    """A disabled trait at the argument-list level, not a nested condition or enum case."""
    for match in DISABLED.finditer(code, start, end):
        depth = 0
        for char in code[start:match.start()]:
            depth += {"(": 1, "[": 1, "{": 1, ")": -1, "]": -1, "}": -1}.get(char, 0)
        if depth == 1 and code[start:match.start()].rstrip().endswith(("(", ",")):
            return True
    return False


def check(root, unit_tests):
    findings = []
    parents = swift_test_source.inheritance_index(root)
    for path in sorted(root.rglob("*.swift")):
        code = swift_test_source.mask(path.read_text(encoding="utf-8"))

        def report(position, message):
            findings.append(f"{path}:{code.count(chr(10), 0, position) + 1}: {message}")

        for match in CONSTANT_ASSERTION.finditer(code):
            report(match.start(), "constant passing assertion; assert observable behavior")
        if unit_tests:
            for match in re.finditer(r"\bThread\s*\.\s*sleep\s*\(", code):
                report(match.start(), "blocking sleep in unit test; use a test scheduler or condition")
        for match in ATTRIBUTE.finditer(code):
            end = attribute_end(code, match.end())
            if has_disabled_trait(code, match.end(), end):
                report(match.start(), "unconditionally disabled test; restore executable coverage")
            if match.group(1) == "Test":
                owner = swift_test_source.enclosing_type(code, match.start())
                if owner and not owner.endswith("Tests"):
                    report(match.start(), "test suite name must end in Tests")
                empty = EMPTY_METHOD.search(code, end)
                if empty and not re.search(r"[{}]|\bfunc\b", code[end:empty.start()]):
                    report(empty.start(), "empty test body; exercise observable behavior")
        for match in re.finditer(r"\bfunc\s+test\w*\s*\(", code):
            owner = swift_test_source.enclosing_type(code, match.start())
            if owner and swift_test_source.reaches_xctestcase(owner, parents):
                if not owner.endswith("Tests"):
                    report(match.start(), "test class name must end in Tests")
                if EMPTY_METHOD.match(code, match.start()):
                    report(match.start(), "empty test body; exercise observable behavior")
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("unit_root", type=Path)
    parser.add_argument("ui_root", nargs="?", type=Path)
    args = parser.parse_args()
    findings = []
    for root, unit_tests in ((args.unit_root, True), (args.ui_root, False)):
        if root is None:
            continue
        if not root.is_dir():
            findings.append(f"missing test source directory: {root}")
        else:
            findings.extend(check(root, unit_tests))
    for finding in findings:
        print(f"FAIL: {finding}")
    if findings:
        return 1
    print("PASS: test authoring practices")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
