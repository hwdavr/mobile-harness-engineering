"""Load a workspace's ui_verification.json conformance report for one platform.

A single-platform change keeps the flat report (harness/templates/ui-verification-template.json).
A shared Android and iOS change keeps one file keyed by platform:

    {"version": 1, "platforms": {"android": {<flat report>}, "ios": {<flat report>}}}

Workspaces written before 2026-12-08 may instead have ui_verification.<platform>.json; `path()`
prefers that file when it exists.
"""

from __future__ import annotations

import json
from pathlib import Path


class ReportError(Exception):
    pass


def path(workspace: Path, platform: str | None) -> Path:
    legacy = workspace / f"ui_verification.{platform}.json" if platform else None
    return legacy if legacy and legacy.is_file() else workspace / "ui_verification.json"


def load(report: Path, platform: str | None) -> dict:
    data = json.loads(report.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "platforms" in data:
        platforms = data["platforms"]
        if not isinstance(platforms, dict) or not platforms:
            raise ReportError(f"{report}: 'platforms' must map android/ios to a report object")
        if not platform:
            raise ReportError(f"{report} is keyed by platform; pass the platform to check")
        sub = platforms.get(platform)
        if not isinstance(sub, dict):
            raise ReportError(f"{report} has no '{platform}' report under 'platforms'")
        return sub
    return data
