"""Small text helpers for reading Kotlin and Swift declarations without a compiler."""

from __future__ import annotations

import re

_TOKEN = re.compile(r'"""(?:.|\n)*?"""|"(?:\\.|[^"\\\n])*"|//[^\n]*|/\*(?:.|\n)*?\*/')
_PAIRS = {"(": ")", "[": "]", "{": "}"}


def strip_comments(text: str) -> str:
    """Blank out comments, keeping strings and line numbers."""
    return _TOKEN.sub(lambda m: m.group(0) if m.group(0)[0] == '"' else re.sub(r"[^\n]", " ", m.group(0)), text)


def closing(text: str, start: int) -> int:
    """Index of the bracket that closes the one at start. Strings are skipped."""
    stack, i = [], start
    while i < len(text):
        token = _TOKEN.match(text, i)
        if token:
            i = token.end()
            continue
        if text[i] in _PAIRS:
            stack.append(_PAIRS[text[i]])
        elif stack and text[i] == stack[-1]:
            stack.pop()
            if not stack:
                return i
        i += 1
    raise ValueError(f"unbalanced bracket at line {line_of(text, start)}")


def split_top(text: str, separator: str = ",") -> list[str]:
    """Split on a separator outside brackets, generics, and strings."""
    parts, depth, last, i = [], 0, 0, 0
    while i < len(text):
        token = _TOKEN.match(text, i)
        if token:
            i = token.end()
            continue
        char = text[i]
        if char in "([{<":
            depth += 1
        elif char in ")]}" or (char == ">" and text[i - 1:i] != "-"):
            depth -= 1
        elif char == separator and depth == 0:
            parts.append(text[last:i])
            last = i + 1
        i += 1
    return [part.strip() for part in [*parts, text[last:]] if part.strip()]


def line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1
