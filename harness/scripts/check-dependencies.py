#!/usr/bin/env python3
"""Check the packages an app ships for published vulnerabilities (https://osv.dev).

  check-dependencies.py --platform android|ios

The app's platform adapter lists the packages (`release_dependencies`). Only their names and versions, or the
commit of a package without a version, are sent to api.osv.dev. High, critical and unrated vulnerabilities block;
lower ones are listed. Only the user accepts one, in the app's security-exceptions.json (see check-secrets.py).
Libraries copied into the source or assets are not packages and are not covered.

Exit codes: 0 nothing blocks, 1 a vulnerability blocks or the packages were not checked, 2 usage error.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRIPTS = Path(os.path.abspath(__file__)).parent
sys.path.insert(0, str(SCRIPTS / "lib"))
import harness_platform  # noqa: E402
import stage_gates  # noqa: E402

_spec = importlib.util.spec_from_file_location("check_secrets", SCRIPTS / "check-secrets.py")
exceptions = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exceptions)

BATCH = 500
LOWER = {"LOW": 1, "MODERATE": 2}
BLOCKING = {"HIGH": 3, "CRITICAL": 4}


def osv(path: str, body: dict | None = None) -> dict:
    request = urllib.request.Request(f"https://api.osv.dev/v1/{path}", json.dumps(body).encode() if body else None,
                                     {"Content-Type": "application/json", "User-Agent": "dependency-check"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def query(package: dict) -> dict:
    if "commit" in package:
        return {"commit": package["commit"]}
    return {"package": {"ecosystem": package["ecosystem"], "name": package["name"]}, "version": package["version"]}


def vulnerabilities(packages: list[dict]) -> list[tuple[dict, str]]:
    """(package, vulnerability ID) pairs, all result pages included."""
    found = []
    waiting = [(package, query(package)) for package in packages]
    while waiting:
        batch, waiting = waiting[:BATCH], waiting[BATCH:]
        results = osv("querybatch", {"queries": [body for _, body in batch]})["results"]
        if len(results) != len(batch):
            raise ValueError(f"osv.dev answered {len(results)} of {len(batch)} packages")
        for (package, body), result in zip(batch, results):
            found += [(package, item["id"]) for item in result.get("vulns", [])]
            if result.get("next_page_token"):
                waiting.append((package, {**body, "page_token": result["next_page_token"]}))
    return found


def grouped(found: list[tuple[dict, str]]) -> list[tuple[dict, str, str, str]]:
    """(package, ID, severity, summary), one per vulnerability: GHSA and CVE entries of the same one are merged."""
    ids = sorted({identifier for _, identifier in found})
    with ThreadPoolExecutor(8) as pool:
        details = dict(zip(ids, pool.map(lambda identifier: osv(f"vulns/{identifier}"), ids)))
    out: dict[tuple[str, str], tuple[dict, str, str, str]] = {}
    for package, identifier in found:
        entry = details[identifier]
        if entry.get("withdrawn"):
            continue
        same = [i for p, i in found if p is package and not details[i].get("withdrawn")
                and {i, *details[i].get("aliases", [])} & {identifier, *entry.get("aliases", [])}]
        rated = [(str((details[i].get("database_specific") or {}).get("severity", "")).upper(), i) for i in same]
        rated = sorted((r for r in rated if r[0] in {**LOWER, **BLOCKING}), key=lambda r: ({**LOWER, **BLOCKING}[r[0]], r[1]))
        severity, main = rated[-1] if rated else ("UNRATED", min(same))
        out[(package["name"], main)] = (package, main, severity, details[main].get("summary") or "no summary")
    return [out[key] for key in sorted(out)]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platform", choices=harness_platform.PLATFORMS, required=True)
    platform = ap.parse_args(argv).platform
    adapter = harness_platform.load(platform)
    root = Path(os.environ.get("HARNESS_PROJECT_ROOT") or adapter.APP_ROOT)
    try:
        packages = adapter.release_dependencies(root, stage_gates.gate_env(platform, harness_platform.COMMON_ROOT))
        found = grouped(vulnerabilities(packages))
        ids = {f"dependency:{identifier}:{package['name']}": (package, severity, summary)
               for package, identifier, severity, summary in found}
        blocking, accepted = exceptions.split_accepted(root, [i for i, v in ids.items() if v[1] not in LOWER])
    except (OSError, ValueError, KeyError, TypeError, exceptions.ScanError) as error:
        print(f"FAIL: {platform} packages were not checked: {error}", file=sys.stderr)
        return 1
    for identifier, (package, severity, summary) in ids.items():
        state = "listed" if severity in LOWER else "accepted" if identifier in accepted else "BLOCKS"
        note = next((item[len(identifier):] for item in blocking if item.split(" (")[0] == identifier), "")
        print(f"{state}: {severity} {package['name']} {package.get('version', package.get('commit', '')[:12])} — {summary}; "
              f"ID {identifier}{note}")
    if blocking:
        print(f"FAIL: {len(blocking)} {platform} vulnerabilities block; update the package, or ask the user to accept each "
              f"one in {exceptions.EXCEPTIONS}", file=sys.stderr)
        return 1
    print(f"PASS: {len(packages)} {platform} packages checked; {len(ids)} known vulnerabilities, none blocking")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
