#!/usr/bin/env python3
"""A test says what it covers in a comment; gates find it by that tag, not by file or method name.

    // folders-tab#AC-034            a requirement: capability file name + AC ID
    // intent#SC-001                a refactor success criterion
    // state:folders-rename-sheet    a UI_contract.md state (layout check, or the Android review capture)
    // keyboard-open:name_field      an IME State Coverage input (keyboard-dismiss: for closing it);
                                     keyboard-open:<Screen>/name_field when two screens share the input
    // repro:fix-save-crash          a bug fix's reproduction test (the workspace ID without its date)

The tag sits in the comment or annotation lines directly above the test function. A workspace dated
TAGGED_FROM or later names no test file or method in its plans and tables; older workspaces keep theirs.
Executed results for tagged tests are read from <workspace>/evidence/test-results/<platform>/.

Usage (shell gates):
    test_tags.py tagged <workspace>                         exit 0 when the workspace uses tags
    test_tags.py --platform <p> find <project-root> <tag>   print <file>#<method> per tagged test
    test_tags.py --platform <p> journey <project-root> <ac-cell>   the same, UI tests only
    test_tags.py --platform <p> entry                       print the shipped entry point an IME test launches
"""

from __future__ import annotations

import io
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent))
import harness_platform  # noqa: E402

TAGGED_FROM = "2026-12-10"

AC_TAG = re.compile(r"(?<![\w/.#-])([a-z][a-z0-9-]*?)(?:\.md)?#(AC-\d+)\b")
SC_TAG = re.compile(r"(?<![\w/.#-])intent(?:\.md)?#(SC-\d{3})\b")
_TAGS = (
    re.compile(r"\bstate:[A-Za-z0-9][A-Za-z0-9_-]*"),
    re.compile(r"\bkeyboard-(?:open|dismiss):(?:[A-Za-z0-9_-]+/)?[A-Za-z0-9_.-]*[A-Za-z0-9_]"),
    re.compile(r"\brepro:[a-z0-9][a-z0-9-]*"),
)
_UI_LAYER = re.compile(r"\b(?:UI|instrumented|XCUITest|device)\b", re.I)


@dataclass(frozen=True)
class Test:
    path: str  # app-relative
    package: str
    cls: str
    method: str
    tags: frozenset
    selector: str = ""  # the runner's name for the method, when the adapter reads one from the source

    @property
    def target(self) -> str:
        return f"{self.path}#{self.method}"


def tagged_mode(workspace) -> bool:
    match = re.match(r"(\d{4}-\d{2}-\d{2})-", Path(workspace).resolve().name)
    return bool(match) and match.group(1) >= TAGGED_FROM


def change_id(workspace) -> str:
    return re.sub(r"^\d{4}-\d{2}-\d{2}-", "", Path(workspace).resolve().name)


def ac_tags(text: str) -> list[str]:
    """`<capability>#AC-###` (or `<capability>.md#AC-###`) references in a plan cell or line."""
    return list(dict.fromkeys(f"{cap}#{ac}" for cap, ac in AC_TAG.findall(text)))


def criterion_tags(text: str) -> set[str]:
    return set(ac_tags(text)) | {f"intent#{sc}" for sc in SC_TAG.findall(text)}


def _comment_tags(lines: list[str]) -> set[str]:
    found: set[str] = set()
    for line in lines:
        stripped = line.strip()
        if stripped.startswith(("//", "/*", "*")):
            comment = stripped
        elif "//" in stripped:
            comment = stripped[stripped.index("//"):]
        else:
            continue
        found.update(criterion_tags(comment))
        for pattern in _TAGS:
            found.update(pattern.findall(comment))
    return found


def parse(adapter, root: Path, path: Path) -> list[Test]:
    rules = adapter.TEST_TAGS
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    package = ""
    classes: list[tuple[int, str]] = []  # (indent, name), innermost last
    tests: list[Test] = []
    for index, line in enumerate(lines):
        package_match = re.match(r"package\s+([\w.]+)", line)
        if package_match:
            package = package_match.group(1)
        declared = rules.CLASS.match(line)
        if declared:
            indent = len(declared.group(1))
            classes = [item for item in classes if item[0] < indent] + [(indent, declared.group(2))]
            continue
        function = rules.FUNCTION.match(line)
        if not function:
            continue
        start = index
        while start > 0 and lines[start - 1].strip().startswith(("//", "/*", "*", "@")):
            start -= 1
        block = lines[start:index + 1]
        method = function.group(2)
        if not rules.is_test("\n".join(part for part in block if not part.strip().startswith(("//", "/*", "*"))), method):
            continue
        indent = len(function.group(1))
        owners = [name for level, name in classes if level < indent]
        selector = rules.selector(lines, index, method) if hasattr(rules, "selector") else ""
        tests.append(Test(path.relative_to(root).as_posix(), package, owners[-1] if owners else path.stem,
                          method.strip("`"), frozenset(_comment_tags(block)), selector))
    return tests


def scan(adapter, project_root) -> list[Test]:
    root = Path(project_root).resolve()
    tests: list[Test] = []
    for source_root in adapter.TEST_TAGS.ROOTS:
        for path in sorted((root / source_root).rglob(f"*{adapter.TEST_TAGS.SUFFIX}")):
            tests.extend(parse(adapter, root, path))
    return tests


def _git(repo: Path, *args: str) -> bytes | None:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    return done.stdout if done.returncode == 0 else None


def extract_tests(adapter, project_root, commit: str, folder) -> bool:
    """Write the app's test sources at a commit into folder; False when this clone cannot read them."""
    paths = [path for path in adapter.TEST_TAGS.ROOTS
             if _git(project_root, "cat-file", "-e", f"{commit}:{path}") is not None]
    archive = _git(project_root, "archive", commit, "--", *paths) if paths else None
    if archive is None:
        return False
    with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
        # Only test sources are read; apps also link shared fixtures from outside their own tree.
        sources = [item for item in bundle.getmembers()
                   if item.isfile() and item.name.endswith(adapter.TEST_TAGS.SUFFIX)]
        bundle.extractall(folder, members=sources, filter="data")
    return True


@contextmanager
def recorded_sources(adapter, workspace, project_root):
    """The app tree whose tagged tests a workspace's saved results must cover.

    A committed, unchanged record is evidence about the app commit pinned when the record was last
    committed, so tests added, renamed or moved by later changes are not its evidence. Result files are
    not tracked, hence the record's own commit. Anything else (a record still being closed, a
    single-repo layout, a commit this clone lacks) is checked against the current tree.
    """
    workspace, root = Path(workspace).resolve(), Path(project_root).resolve()
    top = _git(workspace, "rev-parse", "--show-toplevel")
    repo = Path(top.decode().strip()).resolve() if top else None
    pinned = ""
    if repo and repo in root.parents and _git(workspace, "status", "--porcelain", "--", ".") == b"":
        commit = (_git(workspace, "log", "-1", "--format=%H", "--", ".") or b"").decode().strip()
        entry = (_git(repo, "ls-tree", commit, "--", root.relative_to(repo).as_posix()) or b"").split() if commit else []
        if entry[:2] == [b"160000", b"commit"]:
            pinned = entry[2].decode()
    with tempfile.TemporaryDirectory(prefix="recorded-sources.") as folder:
        yield Path(folder) if pinned and extract_tests(adapter, root, pinned, folder) else root


def find(tests: list[Test], tag: str) -> list[Test]:
    return [test for test in tests if tag in test.tags]


def for_row(adapter, tests: list[Test], covers: str, layer: str, *, refactor: bool = False) -> tuple[list[Test], str | None]:
    """Tests tagged with the row's criteria at the row's test layer."""
    wanted = sorted(criterion_tags(covers)) if refactor else ac_tags(covers)
    if not wanted:
        forms = "<capability>#AC-### or intent#SC-###" if refactor else "<capability>#AC-###"
        return [], f"'Covers AC' must cite {forms} (got '{covers}')"
    ui = bool(_UI_LAYER.search(layer))
    found: list[Test] = []
    for tag in wanted:
        matching = [test for test in find(tests, tag) if adapter.TEST_TAGS.is_ui_test(test.path) == ui]
        if not matching:
            kind = "UI" if ui else "non-UI"
            return [], f"no {kind} test is tagged {tag} (add the tag in a comment above the test)"
        found.extend(test for test in matching if test not in found)
    return found, None


def results_dir(workspace, platform: str) -> Path:
    return Path(workspace) / "evidence" / "test-results" / platform


def result_error(adapter, workspace, platform: str, tests: list[Test]) -> str | None:
    """None when every test appears, and only as passed, in the workspace's result files."""
    folder = results_dir(workspace, platform)
    try:
        results = adapter.TEST_TAGS.results(folder) if folder.is_dir() else []
    except (OSError, ValueError, SyntaxError) as error:
        return f"cannot read test results under {folder}: {error}"
    if not results:
        return (f"no test results under {folder}; copy the final run's {adapter.TEST_TAGS.RESULT_KINDS} there")
    statuses: dict[str, list[bool]] = {}
    for key, passed in results:
        statuses.setdefault(key, []).append(passed)
    for test in tests:
        found = statuses.get(adapter.TEST_TAGS.key(test))
        if not found:
            return f"tagged test did not run: {test.target} is in no result under {folder}"
        if not all(found):
            return f"tagged test did not pass: {test.target}"
    return None


def main(argv: list[str]) -> int:
    if argv[:1] == ["tagged"] and len(argv) == 2:
        return 0 if tagged_mode(argv[1]) else 1
    platform, args = harness_platform.pop_platform(argv)
    if args == ["entry"]:
        print(harness_platform.load(platform).TEST_TAGS.PRODUCTION_ENTRY)
        return 0
    if len(args) != 3 or args[0] not in ("find", "journey"):
        print(__doc__, file=sys.stderr)
        return 2
    adapter = harness_platform.load(platform)
    command, root, wanted = args
    tests = scan(adapter, root)
    if command == "find":
        matches = find(tests, wanted)
    else:
        matches, error = for_row(adapter, tests, wanted, "UI")
        if error:
            print(f"FAIL: {error}", file=sys.stderr)
            return 1
    for test in matches:
        print(test.target)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
