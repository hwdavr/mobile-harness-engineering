#!/usr/bin/env python3
"""Locate Swift test methods and decide whether they are real XCTest / Swift Testing tests.

An XCTest method is a `test…` method in a type whose superclass chain reaches `XCTestCase`, possibly
through project base classes in other files of the same test target (e.g. `EditorScreenUITests:
UITestHTTPTestCase`, `UITestHTTPTestCase: XCTestCase`). Methods declared in an `extension` of such a
class count too. A Swift Testing test is any method annotated `@Test`.

CLI (used by bash gates):
    swift_test_source.py check <project-root> <test-file> <method>
exits 0 when the method exists and is a test, 1 otherwise (reason on stderr).
"""
import re
import sys
from pathlib import Path

TYPE_DECL = re.compile(r"\b(class|struct|actor|enum|extension)\s+([A-Za-z_][A-Za-z0-9_.]*)\s*(?::\s*([A-Za-z_][A-Za-z0-9_.]*))?[^{]*\{")
CLASS_INHERITANCE = re.compile(r"\bclass\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([A-Za-z_][A-Za-z0-9_.]*)")


def strip_comments(source: str) -> str:
    source = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), source, flags=re.S)
    return re.sub(r"//[^\n]*", lambda m: " " * len(m.group(0)), source)


def method_pattern(method: str):
    return re.compile(
        rf"(?m)^[ \t]*((?:@\w+(?:\([^)]*\))?\s+)*)(?:(?:public|private|internal|fileprivate|final|override|static|"
        rf"class|nonisolated|mutating)\s+)*func\s+{re.escape(method)}\s*\(")


def method_match(code: str, method: str):
    return method_pattern(method).search(code)


# One pass, so a quote inside a comment or `//` inside a string does not start the other.
_COMMENT_OR_STRING = re.compile(r'''(?s:/\*.*?\*/)|//[^\n]*|(#+)"(?s:.*?)"\1|"""(?s:.*?)"""|"(?:\\.|[^"\\\n])*"''')


def mask(source: str) -> str:
    """Comments and string literals blanked (offsets and lines kept), so their braces do not count."""
    return _COMMENT_OR_STRING.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), source)


def _argument_labels(code: str, open_paren: int) -> list:
    """External labels of the parameter list that starts at `open_paren`, as test identifiers spell them."""
    depth, part, parts = 0, "", []
    for index in range(open_paren, len(code)):
        char = code[index]
        if char in "([{<":
            depth += 1
            if depth == 1:
                continue
        elif char in ")]}" or (char == ">" and code[index - 1] != "-"):
            depth -= 1
            if depth == 0:
                break
        if char == "," and depth == 1:
            parts.append(part)
            part = ""
        else:
            part += char
    parts.append(part)
    heads = [re.sub(r"@\w+(?:\([^)]*\))?", " ", item).split(":", 1)[0].split() for item in parts]
    return [head[0].strip("`") for head in heads if head]


def declarations(code: str, method: str) -> list:
    """(suite, name, line) of every `func <method>` in masked code.

    The suite is the enclosing type or extension (None for a free function), whatever the file is called.
    The name is what `xcodebuild -only-testing` needs: `method` for XCTest, `method()` or
    `method(_:label:)` for a Swift Testing @Test.
    """
    found = []
    for match in method_pattern(method).finditer(code):
        keyword = code.rindex("func", match.start(), match.end())
        name = method
        if re.search(r"@Test\b[^{}]*$", code[:keyword]):
            name += "(" + "".join(f"{label}:" for label in _argument_labels(code, match.end() - 1)) + ")"
        found.append((enclosing_type(code, keyword), name, code[:keyword].count("\n") + 1))
    return found


def suites_for_new_method(code: str, stem: str) -> list:
    """Suites a method not yet written in this file would join: its type, or the types it extends."""
    if re.search(rf"\b(?:class|struct|actor)\s+{re.escape(stem)}\b", code):
        return [stem]
    extended = re.findall(r"(?m)^(?:@\w+(?:\([^)]*\))?\s+)*extension\s+([\w.]+)", code)
    return list(dict.fromkeys(name.split(".")[-1] for name in extended)) or [stem]


def enclosing_type(code: str, position: int):
    """Innermost type/extension declaration whose braces contain `position`."""
    best = None
    for decl in TYPE_DECL.finditer(code[:position]):
        open_brace = decl.end() - 1
        depth = 0
        for index in range(open_brace, position):
            if code[index] == "{":
                depth += 1
            elif code[index] == "}":
                depth -= 1
        if depth > 0:
            best = decl
    return best.group(2).split(".")[-1] if best else None


def inheritance_index(target_dir: Path) -> dict:
    index = {}
    for path in sorted(target_dir.rglob("*.swift")):
        try:
            code = strip_comments(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError):
            continue
        for name, parent in CLASS_INHERITANCE.findall(code):
            index.setdefault(name, parent.split(".")[-1])
    return index


def reaches_xctestcase(type_name: str, index: dict) -> bool:
    seen = set()
    current = type_name
    while current and current not in seen:
        if current == "XCTestCase":
            return True
        seen.add(current)
        current = index.get(current)
    return False


def analyze(root: Path, test_file: str, method: str):
    """Return (ok, reason, line)."""
    path = Path(test_file)
    path = path if path.is_absolute() else root / path
    try:
        code = strip_comments(path.read_text(encoding="utf-8"))
    except OSError:
        return False, "test file is missing", 1
    match = method_match(code, method)
    if not match:
        return False, f"test method '{method}' is missing", 1
    line = code[:match.start()].count("\n") + 1
    preceding = "\n".join(code[:match.start()].splitlines()[-6:])
    if re.search(r"@Test\b", match.group(1) + "\n" + preceding):
        return True, "Swift Testing @Test", line
    if method.startswith("test"):
        owner = enclosing_type(code, match.start())
        try:
            relative = path.resolve().relative_to(root.resolve())
            target_dir = root / relative.parts[0]
        except (ValueError, IndexError):
            target_dir = path.parent
        if owner and reaches_xctestcase(owner, inheritance_index(target_dir)):
            return True, f"XCTest method in {owner}", line
    return False, f"'{method}' is not an XCTest (test… in an XCTestCase subclass) or @Test method", line


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] != "check":
        sys.exit("usage: swift_test_source.py check <project-root> <test-file> <method>")
    ok, reason, _line = analyze(Path(sys.argv[2]), sys.argv[3], sys.argv[4])
    if not ok:
        print(reason, file=sys.stderr)
        sys.exit(1)
