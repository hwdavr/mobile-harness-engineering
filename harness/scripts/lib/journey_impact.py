"""Conservative selection of registered journeys from app and common Git changes."""

from pathlib import Path
import subprocess

import harness_platform
import stage_progress


# Each app's JOURNEY_AREAS (harness/app.json) lists its feature-owned paths. Shared navigation, components,
# data, test support and build inputs stay outside those lists and cause a full run.
COMMON_INPUTS = ("sharedContracts", "docs/product/journey-registry.yaml", "harness", ".agents")


def slice_baselines(workspace, scope, platform):
    """Return the paired commit references from the latest baseline result for the slice."""
    for receipt in reversed(stage_progress.read_receipts(Path(workspace))):
        if (receipt["stage"], receipt.get("scope"), receipt.get("platform")) == (
            "Verify Baseline", scope, platform
        ):
            if receipt["status"] == "complete":
                return receipt.get("app_commit", ""), receipt.get("commit", "")
            break
    return "", ""


def git(root, *args):
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, timeout=30, check=True,
    ).stdout


def changed_paths(root, baseline, paths=()):
    if not baseline:
        raise ValueError("baseline commit is missing")
    if Path(git(root, "rev-parse", "--show-toplevel").decode().rstrip("\n")).resolve() != root:
        raise ValueError(f"{root} is not the root of a Git checkout")
    base = git(root, "rev-parse", "--verify", "--end-of-options", baseline + "^{commit}").decode().strip()
    git(root, "merge-base", "--is-ancestor", base, "HEAD")
    tracked = git(root, "diff", "--name-only", "--no-renames", "-z", base, "--", *paths)
    staged = git(root, "diff", "--cached", "--name-only", "--no-renames", "-z", base, "--", *paths)
    untracked = git(root, "ls-files", "--others", "--exclude-standard", "-z", "--", *paths)
    return sorted({part.decode("utf-8", "surrogateescape")
                   for part in (tracked + staged + untracked).split(b"\0") if part})


def select(journeys, platform, app_root, common_root, app_base, common_base, registry_path):
    """Return selected entries and log lines. Any unclassified input forces all entries."""
    try:
        registry_input = registry_path.relative_to(common_root).as_posix()
        common_changes = changed_paths(common_root, common_base, (*COMMON_INPUTS, registry_input))
        app_changes = changed_paths(app_root, app_base)
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        return journeys, [f"Full journey suite: cannot establish the change set ({error})."]

    if common_changes:
        return journeys, ["Full journey suite: shared inputs changed.", *common_changes]
    if not app_changes:
        return journeys, ["Full journey suite: no app changes found against the baseline."]

    areas = harness_platform.load(platform).JOURNEY_AREAS
    selected = set()
    reasons = []
    for path in app_changes:
        destinations = {
            destination for area, destination in areas.items()
            if path == area or (area.endswith("/") and path.startswith(area))
        }
        matches = [
            journey["id"] for journey in journeys
            if destinations.intersection(journey["destinations"])
        ]
        if not matches:
            return journeys, [f"Full journey suite: unmapped app change {path!r}.", *app_changes]
        selected.update(matches)
        reasons.append(f"{path}: {', '.join(matches)}")

    return [journey for journey in journeys if journey["id"] in selected], reasons
