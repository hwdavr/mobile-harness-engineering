"""Detect which rule-registry triggers a change fires.

A detector is a list of (path pattern, content). For the changed files whose path matches, it compares what
content finds before and after the change. Content is a pattern, a function from source text to a list of
strings, or None for the whole file. The trigger fires when the two lists differ. Comparison ignores
whitespace, semicolons, trailing commas and comment lines (a whole-file match also ignores imports), and
counts over all changed files together, so reformatting or moving code between files does not fire a trigger.

Detection is one-directional. A fired trigger makes its rule Required; silence proves nothing, because a
diff cannot show what is missing (an absent analytics event) or why an unchanged boundary is used.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
from collections import Counter
from pathlib import Path

# Owned by the common repo: the API contract is shared by both apps.
COMMON_DETECTORS = {
    "openapi_change": [(re.compile(r"^sharedContracts/openapi\.yaml$"), None)],
}
_COMMENT = re.compile(r"(?m)^\s*(?://|/\*|\*).*$")
_IMPORT = re.compile(r"(?m)^\s*(?:import|package)\s.*$")
_CLOSING_COMMA = re.compile(r",(?=[)\]}])")


class TriggerError(Exception):
    pass


def detectors(common_root: Path, platform: str) -> dict:
    """Every detector for a platform: the app adapter's RULE_TRIGGERS plus the common ones."""
    path = Path(common_root) / platform / "harness" / "platform_adapter.py"
    if not path.is_file():
        raise TriggerError(f"{platform}/harness/platform_adapter.py not found (is the {platform} submodule checked out?)")
    spec = importlib.util.spec_from_file_location(f"rule_triggers_{platform}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    app = getattr(module, "RULE_TRIGGERS", None)
    if app is None:
        raise TriggerError(f"{platform}/harness/platform_adapter.py defines no RULE_TRIGGERS")
    both = set(app) & set(COMMON_DETECTORS)
    if both:
        raise TriggerError(f"{platform} redefines common detectors: {', '.join(sorted(both))}")
    return {**app, **COMMON_DETECTORS}


def git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if check and result.returncode != 0:
        raise TriggerError(f"git {' '.join(args)} in {root}: {result.stderr.decode(errors='replace').strip()}")
    return result


def default_base(root: Path) -> str:
    """Merge base of HEAD with the remote (else local) default branch."""
    for ref in ("origin/HEAD", "origin/main", "main"):
        if git(root, "rev-parse", "--verify", "-q", ref, check=False).returncode == 0:
            return git(root, "merge-base", "HEAD", ref).stdout.decode().strip()
    raise TriggerError(f"no base ref found in {root}; pass --base <ref>")


class Change:
    """The files that differ between base and head; head None is the working tree, untracked files included."""

    def __init__(self, root: Path, base: str | None = None, head: str | None = None):
        self.root, self.head = Path(root), head
        self.base = base or default_base(self.root)
        git(self.root, "rev-parse", "--verify", f"{self.base}^{{commit}}")
        names = git(self.root, "diff", "--name-only", "--no-renames", "-z", self.base, *([head] if head else [])).stdout
        if not head:
            names += git(self.root, "ls-files", "--others", "--exclude-standard", "-z").stdout
        self.files = sorted({name for name in names.decode(errors="replace").split("\0") if name})
        self._text: dict[str, tuple[str, str]] = {}

    def _at(self, ref: str, path: str) -> str:
        result = git(self.root, "show", f"{ref}:{path}", check=False)
        return result.stdout.decode(errors="replace") if result.returncode == 0 else ""

    def text(self, path: str) -> tuple[str, str]:
        if path not in self._text:
            if self.head:
                after = self._at(self.head, path)
            else:
                file = self.root / path
                after = file.read_bytes().decode(errors="replace") if file.is_file() else ""
            self._text[path] = (self._at(self.base, path), after)
        return self._text[path]


def _matches(text: str, content) -> list[str]:
    text = _COMMENT.sub("", text)
    if content is None:
        found = [_IMPORT.sub("", text)]
    else:
        found = content(text) if callable(content) else [m.group(0) for m in content.finditer(text)]
    squeezed = [_CLOSING_COMMA.sub("", re.sub(r"[\s;]+", "", item)) for item in found]
    return [item for item in squeezed if item]


def fired(detector: list, change: Change) -> list[str]:
    """The changed files that fire a detector; empty when it does not fire."""
    files = set()
    for path_pattern, content in detector:
        totals = Counter()
        per_file = {}
        for path in (p for p in change.files if path_pattern.search(p)):
            before, after = change.text(path)
            delta = Counter(_matches(after, content))
            delta.subtract(Counter(_matches(before, content)))
            per_file[path] = delta
            for item, count in delta.items():
                totals[item] += count
        files |= {path for path, delta in per_file.items() if any(n and totals[item] for item, n in delta.items())}
    return sorted(files)


def detect(common_root: Path, platform: str, app: Change, common: Change | None) -> dict[str, list[str] | None]:
    """Trigger name -> files that fire it. None: not evaluated, because no common change was given."""
    result = {}
    for name, detector in detectors(common_root, platform).items():
        change = common if name in COMMON_DETECTORS else app
        result[name] = None if change is None else fired(detector, change)
    return result
