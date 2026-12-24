"""Local jscpd checks on one app's production sources, and an Android-to-iOS function comparison.

  duplication.py --platform android|ios                  advisory report (exact clones, similar
                                                         functions, near-miss clones, complexity)
  duplication.py --platform android|ios --new-since REF  gate: fail on clones added since REF
                                                         (a commit of that app's repository)
  duplication.py --compare [--android PATH] [--ios PATH] advisory: Android functions with and
                                                         without an iOS counterpart

Exit codes: 0 pass (or report written), 1 new clones found, 2 scanner or usage error.
Reports go to .scratch/jscpd/<platform>/ and .scratch/jscpd/compare/.
"""

import os
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent))
import harness_platform  # noqa: E402


ROOT = Path(os.path.abspath(__file__)).parents[3].resolve()
# Each app is its own git repository (a submodule), so a base ref is resolved inside it.
APP_ROOTS = {"android": "android", "ios": "ios"}
# Copies that only differ in names, literals, or annotations count as clones for the gate.
RENAME_TOLERANT = ["--ignore-identifiers", "--ignore-literals", "--ignore-annotations"]
SETUP_HINT = "See harness/tools/harness-tools.md#jscpd."
TIMEOUT = 300


def source_scope(platform):
    """(source folder from the common root, jscpd language), from the app's platform adapter."""
    adapter = harness_platform.load(platform)
    return f"{APP_ROOTS[platform]}/{adapter.MAIN_SOURCE_DIR}", adapter.LANGUAGE.lower()


def _output(name):
    return ROOT / ".scratch" / "jscpd" / name


def _scan(command, cwd, receipt):
    """Run one jscpd command that must write `receipt`; return an error message or None."""
    try:
        receipt.unlink(missing_ok=True)
        subprocess.run(command, cwd=cwd, check=True, timeout=TIMEOUT)
        if not receipt.is_file():
            return "the scanner did not write a JSON report"
    except FileNotFoundError:
        return f"jscpd not found on PATH. {SETUP_HINT}"
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)
    return None


def report(platform):
    """Advisory report: exact clones, similar functions and near-miss clones, and complexity."""
    source, language = source_scope(platform)
    output = _output(platform)
    base = ["jscpd", "--format", language, "--output", str(output), "--no-tips"]
    runs = [
        ("exact clones", [*base, "--reporters", "console,json,markdown", "--fail-on-empty", source],
         output / "jscpd-report.json"),
        ("similar functions and near-miss clones",
         [*base, "--similarity", "--max-gap-lines", "3", "--kind", "ast,gap",
          "--reporters", "json", "--report-name", "jscpd-similar", "--silent", source],
         output / "jscpd-similar.json"),
        ("complexity",
         [*base, "--complexity", "--summary-top", "10", "--reporters", "json", "--silent", source],
         output / "jscpd-complexity.json"),
    ]
    for label, command, receipt in runs:
        error = _scan(command, ROOT, receipt)
        if error:
            print(f"jscpd {label} report failed for {platform}: {error}", file=sys.stderr)
            return 2
    similar = json.loads((output / "jscpd-similar.json").read_text()).get("duplicates", [])
    print(f"jscpd report: {(output / 'jscpd-report.json').relative_to(ROOT)} (+ .md)")
    print(f"jscpd similar functions / near-miss clones: {len(similar)} in "
          f"{(output / 'jscpd-similar.json').relative_to(ROOT)}")
    print(f"jscpd complexity: {(output / 'jscpd-complexity.json').relative_to(ROOT)}")
    return 0


# A declaration's first line with nothing after its opening parenthesis, such as `internal fun Sheet(`.
DECLARATION_OPENING = re.compile(r"^(?:(?:public|internal|private)\s+)?(?:suspend\s+)?(?:fun|func)\s+[\w.<>]+\($")


def _import_only(clone):
    """True for a clone made only of import/package lines: rename-tolerant matching finds many.

    Such a block may run on into annotations (already ignored by the scan) and the opening line of one
    declaration after the imports; that names a declaration and copies no code.
    """
    lines = [line.strip() for line in clone.get("fragment", "").splitlines() if line.strip()]
    imports = ("import ", "package ", "@testable import ")
    if not any(line.startswith(imports) for line in lines):
        return False
    if sum(1 for line in lines if DECLARATION_OPENING.match(line)) > 1:
        return False
    # An annotation alone on its line: nothing may follow its arguments.
    return all(line.startswith(imports) or re.fullmatch(r"@\w+(?:\([^()]*\))?", line)
               or DECLARATION_OPENING.match(line) for line in lines)


def _location(app_source, side):
    return f"{app_source}/{side['name']}:{side['start']}-{side['end']}"


def _canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _report_content_sha256(data):
    """Hash all report content except jscpd's volatile scan timestamp."""
    stable = dict(data)
    statistics = stable.get("statistics")
    if isinstance(statistics, dict):
        stable["statistics"] = {key: value for key, value in statistics.items() if key != "detectionDate"}
    return hashlib.sha256(_canonical_json(stable)).hexdigest()


def _clone_fingerprint(clone):
    """Stable identity for one clone pair, including source windows and matched content."""
    identity = {
        "kind": clone.get("kind"),
        "lines": clone.get("lines"),
        "fragment": clone.get("fragment"),
        "firstFile": {key: clone.get("firstFile", {}).get(key) for key in ("name", "start", "end")},
        "secondFile": {key: clone.get("secondFile", {}).get(key) for key in ("name", "start", "end")},
    }
    return hashlib.sha256(_canonical_json(identity)).hexdigest()


def _check_exception_manifest(manifest_path, platform, base_commit, report, added):
    """Return None when a manifest exactly approves this report's new clone set."""
    try:
        manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return f"cannot read exception manifest {manifest_path}: {exc}"
    if not isinstance(manifest, dict) or manifest.get("version") != 1:
        return "exception manifest must be a version 1 JSON object"
    if manifest.get("platform") != platform:
        return f"exception manifest platform must be {platform}"
    if manifest.get("base_commit") != base_commit:
        return f"exception manifest base_commit does not match scanned commit {base_commit}"
    if manifest.get("report_content_sha256") != _report_content_sha256(report):
        return "exception manifest report_content_sha256 does not match the current jscpd report"
    if not manifest.get("approved_by") or not manifest.get("approved_on") or not manifest.get("approval_reason"):
        return "exception manifest must record approved_by, approved_on, and approval_reason"
    exceptions = manifest.get("exceptions")
    if not isinstance(exceptions, list) or not exceptions:
        return "exception manifest must contain a non-empty exceptions array"
    try:
        approved = {}
        for item in exceptions:
            fingerprint = item["fingerprint"]
            if fingerprint in approved:
                return f"exception manifest repeats fingerprint {fingerprint}"
            if not item.get("reason"):
                return f"exception {fingerprint} has no reason"
            approved[fingerprint] = item
        actual = {_clone_fingerprint(clone) for clone in added}
    except (KeyError, TypeError, AttributeError) as exc:
        return f"invalid exception manifest or clone record: {exc}"
    if set(approved) != actual:
        missing = sorted(actual - set(approved))
        stale = sorted(set(approved) - actual)
        detail = []
        if missing:
            detail.append(f"unapproved clone fingerprints: {', '.join(missing)}")
        if stale:
            detail.append(f"stale exception fingerprints: {', '.join(stale)}")
        return "; ".join(detail)
    return None


def new_clones(platform, base_ref, exceptions_path=None):
    """Gate: fail when the app's sources gained clones (renamed copies included) since base_ref."""
    source, language = source_scope(platform)
    app = APP_ROOTS[platform]
    app_source = source[len(app) + 1:]
    app_root = ROOT / app
    try:
        resolved = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{base_ref}^{{commit}}"],
                                 cwd=app_root, check=True, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        print(f"jscpd gate: '{base_ref}' is not a commit of the {app}/ repository", file=sys.stderr)
        return 2
    output = _output(platform)
    receipt = output / "jscpd-new.json"
    command = ["jscpd", "--format", language, *RENAME_TOLERANT, "--baseline-from-ref", base_ref,
               "--reporters", "json", "--report-name", "jscpd-new", "--output", str(output),
               "--fail-on-empty", "--silent", "--no-tips", app_source]
    error = _scan(command, app_root, receipt)
    if error:
        print(f"jscpd gate failed to scan {platform}: {error}", file=sys.stderr)
        return 2
    try:
        report = json.loads(receipt.read_text(encoding="utf-8"))
        clones = report["duplicates"]
    except (ValueError, KeyError) as exc:
        print(f"jscpd gate: unreadable report {receipt}: {exc}", file=sys.stderr)
        return 2
    added = [c for c in clones if c.get("isNew") and not _import_only(c)]
    shown = receipt.relative_to(ROOT)
    if not added:
        if exceptions_path:
            print("FAIL jscpd gate: an exception manifest was supplied but this report has no new clones; "
                  "remove or refresh the stale manifest", file=sys.stderr)
            return 1
        print(f"PASS jscpd gate ({platform}): no clones added since {base_ref} ({shown})")
        return 0
    if exceptions_path:
        error = _check_exception_manifest(exceptions_path, platform, resolved.stdout.strip(), report, added)
        if error:
            print(f"FAIL jscpd gate ({platform}): {error}", file=sys.stderr)
            return 1
        print(f"PASS jscpd gate ({platform}): {len(added)} new clone(s) exactly match approved exceptions "
              f"({shown})")
        return 0
    print(f"FAIL jscpd gate ({platform}): {len(added)} clone(s) added since {base_ref} ({shown})")
    for clone in added:
        print(f"  {clone.get('kind', 'clone')}, {clone.get('lines')} lines: "
              f"{_location(source, clone['firstFile'])} <-> {_location(source, clone['secondFile'])}")
    print("Remove the duplication, or record an approved exception; see harness/tools/harness-tools.md#jscpd.")
    return 1


def compare(android_path=None, ios_path=None):
    """Advisory: pair Android functions with iOS functions by meaning (local embedding model)."""
    android_path = android_path or source_scope("android")[0]
    ios_path = ios_path or source_scope("ios")[0]
    for path in (android_path, ios_path):
        if not (ROOT / path).exists():
            print(f"jscpd compare: {path} does not exist", file=sys.stderr)
            return 2
    output = _output("compare")
    receipt = output / "jscpd-compare.json"
    command = ["jscpd", "--compare", android_path, ios_path, "--reporters", "console,json,markdown",
               "--output", str(output), "--no-tips"]
    error = _scan(command, ROOT, receipt)
    if error:
        print(f"jscpd compare failed: {error}\nThe comparison needs the local embedding model once: "
              f"jscpd --semantic-download. {SETUP_HINT}", file=sys.stderr)
        return 2
    print(f"jscpd compare: {receipt.relative_to(ROOT)} (+ .md)")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--platform", choices=APP_ROOTS)
    parser.add_argument("--new-since", metavar="REF", help="gate: fail on clones added since REF")
    parser.add_argument("--exceptions", metavar="JSON", help="approved, report-bound clone exceptions for --new-since")
    parser.add_argument("--compare", action="store_true", help="compare Android and iOS functions")
    parser.add_argument("--android", metavar="PATH", help="Android folder for --compare")
    parser.add_argument("--ios", metavar="PATH", help="iOS folder for --compare")
    args = parser.parse_args()
    if args.compare:
        if args.platform or args.new_since or args.exceptions:
            parser.error("--compare takes no --platform, --new-since, or --exceptions")
        sys.exit(compare(args.android, args.ios))
    if not args.platform:
        parser.error("--platform is required unless --compare is given")
    if args.android or args.ios:
        parser.error("--android and --ios go with --compare")
    if args.exceptions and not args.new_since:
        parser.error("--exceptions requires --new-since")
    sys.exit(new_clones(args.platform, args.new_since, args.exceptions) if args.new_since else report(args.platform))
