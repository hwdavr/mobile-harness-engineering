#!/usr/bin/env python3
"""Compare an app's API calls and DTOs with sharedContracts/openapi.yaml.

  check-api-contract.py --platform android|ios [--contract FILE] [--app-root DIR] [--json]

MISMATCH    the app contradicts the contract: an unknown path, method, parameter or field, another type, a
            required request field it never sends, or a response value it cannot decode.
RISK        it can contradict the contract, depending on a value at runtime.
UNRESOLVED  a call or DTO this check cannot read. It is not a pass.

Contract fields and endpoints the app does not use are fine. This reads source only: it does not prove
what the backend returns or how the app handles error statuses.
Exit codes: 0 no mismatch and nothing unresolved, 1 otherwise, 2 the check could not run.
"""

from __future__ import annotations

import os
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(os.path.abspath(__file__)).parent / "lib"))
import harness_platform  # noqa: E402
import openapi_contract as oc  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platform", choices=harness_platform.PLATFORMS, required=True)
    ap.add_argument("--contract", type=Path, default=harness_platform.COMMON_ROOT / "sharedContracts/openapi.yaml")
    ap.add_argument("--app-root", type=Path, help="app checkout to read (default: this repository's)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    adapter = harness_platform.load(args.platform)
    try:
        contract = oc.Contract(args.contract)
        model = adapter.api_client_model((args.app_root or adapter.APP_ROOT).resolve())
        report = oc.compare(contract, model)
    except (oc.ContractError, OSError, ValueError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 2
    failed = bool(report.mismatches or report.unresolved)
    if args.json:
        print(json.dumps({"platform": args.platform, "calls": len(model["operations"]), "mismatches": report.mismatches,
                          "risks": report.risks, "unresolved": report.unresolved}, indent=2, ensure_ascii=False))
        return int(failed)
    for label, items in (("MISMATCH", report.mismatches), ("UNRESOLVED", report.unresolved), ("RISK", report.risks)):
        for item in items:
            print(f"{label} {item}")
    print(f"{'FAIL' if failed else 'PASS'}: {args.platform} · {len(model['operations'])} call(s), {len(model['dtos'])} DTO(s), "
          f"{len(report.used)} of {len(contract.operations)} contract operations used · {len(report.mismatches)} mismatch(es), "
          f"{len(report.unresolved)} unresolved, {len(report.risks)} risk(s)")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
