#!/usr/bin/env python3
"""Compare an app's release settings with the list the user approved.

  check-release-config.py --platform android|ios                 compare; exit 0 only when they are equal
  check-release-config.py --platform android|ios --draft <file>  write the current settings, not approved

The approved list is <app>/harness/release-config.json. The app's platform adapter reads the settings
(`release_settings`): on Android the merged release manifest, which this rebuilds, and the release build
type; on iOS the tracked Xcode project, xcconfig, Info.plist and entitlements files. Values that come from
the app's private configuration are neither stored nor printed; on iOS an untracked xcconfig is not opened,
so a setting made only there is not covered.

Only the user approves a difference. Then write the new draft over the approved list and set `approved` to
"<user>, <YYYY-MM-DD>".

Exit codes: 0 equal, 1 different, not approved or unreadable, 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent / "lib"))
import harness_platform  # noqa: E402
import stage_gates  # noqa: E402

APPROVED_LIST = "harness/release-config.json"


def differences(approved: dict, current: dict) -> list[str]:
    out = []
    for name in sorted(set(approved) | set(current)):
        old, new = approved.get(name), current.get(name)
        if isinstance(old, list) or isinstance(new, list):
            old, new = old or [], new or []
            out += [f"- {name}: {item}" for item in old if item not in new]
            out += [f"+ {name}: {item}" for item in new if item not in old]
        elif old != new:
            out.append(f"{name}: {old} → {new}")
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platform", choices=harness_platform.PLATFORMS, required=True)
    ap.add_argument("--draft", type=Path, metavar="FILE")
    args = ap.parse_args(argv)
    adapter = harness_platform.load(args.platform)
    root = Path(os.environ.get("HARNESS_PROJECT_ROOT") or adapter.APP_ROOT)
    try:
        current = adapter.release_settings(root, stage_gates.gate_env(args.platform, harness_platform.COMMON_ROOT))
    except (OSError, ValueError, KeyError, SyntaxError) as error:
        print(f"FAIL: cannot read the {args.platform} release settings: {error}", file=sys.stderr)
        return 1
    if args.draft:
        args.draft.write_text(json.dumps({"approved": "", "settings": current}, indent=2, ensure_ascii=False) + "\n",
                              encoding="utf-8")
        print(f"Wrote {args.draft}. It is a draft until the user approves it.")
        return 0

    path = root / APPROVED_LIST
    if not path.is_file():
        print(f"FAIL: {args.platform} has no approved list ({APPROVED_LIST}); write one with --draft and ask the "
              f"user to approve it", file=sys.stderr)
        return 1
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        approval, approved = str(data["approved"]), dict(data["settings"])
    except (ValueError, KeyError, TypeError) as error:
        print(f"FAIL: cannot read {path}: {error}", file=sys.stderr)
        return 1
    found = differences(approved, current)
    for line in found:
        print(line, file=sys.stderr)
    if found:
        print(f"FAIL: {len(found)} {args.platform} release setting(s) differ from {APPROVED_LIST}; the user approves "
              f"or rejects each one", file=sys.stderr)
        return 1
    if not re.fullmatch(r"\S.*, \d{4}-\d{2}-\d{2}", approval):
        print(f"FAIL: {APPROVED_LIST} is not approved; ask the user, then set `approved` to \"<user>, <YYYY-MM-DD>\"",
              file=sys.stderr)
        return 1
    print(f"PASS: {args.platform} release settings match the list approved by {approval}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
