"""Fixed stage gates the harness runs itself: Verify Baseline and Code Quality Fix.

Both stages only run fixed commands and read the result, so the agent does not need a model call
for them. They are run by `run-stage-gate.py` (one call) and, in agent sessions, by the post-shell
hook in `claude_hooks.py` right after the stage before them is recorded:

  - Code Quality Fix runs when the stage before it in the workspace's lane (Test, Testing or
    UI Verification) is recorded complete for a platform. It runs lint, the source-rule bundle, and
    the app's coverage gate (`check-coverage.sh`, 80% overall), as the `code-quality-fix` skill does.
  - Verify Baseline runs when Setup is recorded complete for a slice. It is reused instead of rerun
    when the app source is unchanged since the last complete Test and Code Quality Fix receipts
    for that platform (same `source_sha256`), because those runs already proved the same code green.

Either gate is skipped when its own last complete receipt for that scope and platform has the
current `source_sha256`. A gate passes only when every command exits 0; all commands run even when
one fails, so the log shows every failure. A pass appends a `complete` receipt; a failed baseline
appends `blocked` (the slice cannot start); a failed Code Quality Fix appends nothing, so the stage
stays open until the agent fixes the findings and runs `run-stage-gate.py` again.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import stage_progress as sp

CODE_QUALITY = "Code Quality Fix"
BASELINE = "Verify Baseline"
GATED = (CODE_QUALITY, BASELINE)
BASELINE_AFTER = "Setup"
REUSE_FROM = (("Test", "Testing"), (CODE_QUALITY,))  # every group needs a complete receipt at the same source
PLATFORMS = ("android", "ios")
SOURCE_RULES = ["bash", "harness/scripts/check-full-source-rules.sh"]
COVERAGE = ["bash", "harness/scripts/check-coverage.sh"]
ANDROID_COVERAGE_REPORT = "app/build/reports/kover/reportDebug.xml"
IOS_COVERAGE_BUNDLE = "Build/stage-gate-coverage.xcresult"
ANDROID_STUDIO_JDK = Path("/Applications/Android Studio.app/Contents/jbr/Contents/Home")
GATE_TIMEOUT = int(os.environ.get("HARNESS_STAGE_GATE_TIMEOUT", "1500"))
FINDING_LINES = 25


def gate_commands(platform: str, stage: str) -> list[list[str]]:
    """The commands a gate runs from the app root, as the workflows define the stage."""
    if platform == "android":
        if stage == BASELINE:
            return [SOURCE_RULES, ["./gradlew", "assembleDebug", "testDebugUnitTest"]]
        return [["./gradlew", "ktlintCheck", "detekt", "lintDebug"], SOURCE_RULES,
                ["./gradlew", "koverLog", ":app:koverXmlReportDebug"], [*COVERAGE, ANDROID_COVERAGE_REPORT]]
    if platform == "ios":
        import harness_platform  # noqa: E402  (lib/ on sys.path)
        adapter = harness_platform.load("ios")
        if stage == BASELINE:
            return [SOURCE_RULES, ["xcodebuild", *adapter.XCODEBUILD_DESTINATION, "test",
                                   f"-only-testing:{adapter.UNIT_TEST_TARGET}"]]
        return [["swiftlint", "lint", "--quiet"], SOURCE_RULES,
                ["rm", "-rf", IOS_COVERAGE_BUNDLE],  # xcodebuild refuses an existing result bundle
                ["xcodebuild", *adapter.XCODEBUILD_DESTINATION, "test", "-enableCodeCoverage", "YES",
                 "-resultBundlePath", IOS_COVERAGE_BUNDLE],
                [*COVERAGE, IOS_COVERAGE_BUNDLE,
                 *(arg for target in adapter.COVERAGE_OPTIONAL_EXCLUDED_TARGETS
                   for arg in ("--exclude-target-if-present", target))]]
    raise sp.ProgressError(f"unknown platform {platform}")


def gate_env(platform: str) -> dict[str, str]:
    env = dict(os.environ)
    if platform == "android" and not env.get("JAVA_HOME") and ANDROID_STUDIO_JDK.is_dir():
        env["JAVA_HOME"] = str(ANDROID_STUDIO_JDK)  # the JDK the agents export by hand today
    return env


# --- receipts -----------------------------------------------------------------

def _latest_complete(receipts: list[dict], stages: tuple[str, ...], platform: str,
                     scope: str | None = None) -> dict | None:
    found = None
    for r in receipts:
        if (r["stage"] in stages and r.get("status") == "complete" and r.get("platform") in (platform, "")
                and (scope is None or (r.get("scope") or sp.FEATURE_SCOPE) == scope)):
            found = r
    return found


def scope_stages(ws: Path, receipts: list[dict], scope: str) -> list[str]:
    return [stage for sc, stage in sp.expected_rows(ws, receipts) if sc == scope]


def workspace_platforms(root: Path, receipts: list[dict]) -> list[str]:
    named = sorted({r["platform"] for r in receipts if r.get("platform") in PLATFORMS})
    return named or [p for p in PLATFORMS if (root / p).is_dir()]


def due(ws: Path) -> list[tuple[str, str, str]]:
    """(stage, scope, platform) gates triggered by the receipts recorded last in this workspace.

    The trigger is the newest run of receipts that share one scope and stage (a stage gate may
    record both platforms in one command). Nothing is due after any other receipt.
    """
    receipts = sp.read_receipts(ws)
    if not receipts:
        return []
    last = receipts[-1]
    scope, stage = last.get("scope") or sp.FEATURE_SCOPE, last["stage"]
    batch = []
    for r in reversed(receipts):
        if (r.get("scope") or sp.FEATURE_SCOPE, r["stage"]) != (scope, stage):
            break
        batch.append(r)
    order = scope_stages(ws, receipts, scope)
    if stage == BASELINE_AFTER and BASELINE in order:
        target = BASELINE
    elif CODE_QUALITY in order and order.index(CODE_QUALITY) > 0 and order[order.index(CODE_QUALITY) - 1] == stage:
        target = CODE_QUALITY
    else:
        return []
    root = ws.parent.parent
    platforms: list[str] = []
    for r in batch:
        if r.get("status") != "complete":
            continue
        for p in ([r["platform"]] if r.get("platform") else workspace_platforms(root, receipts)):
            if p not in platforms:
                platforms.append(p)
    gates = []
    for p in sorted(platforms):
        own = _latest_complete(receipts, (target,), p, scope)
        current = sp.source_fingerprint(root / p)
        if own and current and own.get("source_sha256") == current:
            continue  # already proven on this exact source
        gates.append((target, scope, p))
    return gates


def reusable_baseline(ws: Path, platform: str) -> dict | None:
    """The newest receipt proving this platform's current source green, or None."""
    receipts = sp.read_receipts(ws)
    current = sp.source_fingerprint(ws.parent.parent / platform)
    if not current:
        return None
    proofs = [_latest_complete(receipts, stages, platform) for stages in REUSE_FROM]
    if all(p and p.get("source_sha256") == current for p in proofs):
        return max(proofs, key=lambda r: r["time"])
    return None


# --- running ------------------------------------------------------------------

@dataclass
class GateResult:
    stage: str
    scope: str
    platform: str
    status: str  # complete | reused | failed | blocked
    log: str = ""
    findings: list[str] = field(default_factory=list)

    def line(self) -> str:
        where = f"{self.stage}{' [' + self.scope + ']' if self.scope != sp.FEATURE_SCOPE else ''} ({self.platform})"
        if self.status == "complete":
            return f"{where}: PASS, recorded by the harness · log {self.log}"
        if self.status == "reused":
            return f"{where}: PASS, reused: {self.findings[0]}"
        verdict = "BLOCKED, recorded as blocked" if self.status == "blocked" else "FAIL, not recorded"
        return f"{where}: {verdict} · log {self.log}\n" + "\n".join(self.findings)


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()


def run_gate(ws: Path, stage: str, scope: str, platform: str) -> GateResult:
    if stage not in GATED:
        raise sp.ProgressError(f"no harness-run gate for stage '{stage}'")
    root = ws.parent.parent
    app = root / platform
    if not app.is_dir():
        raise sp.ProgressError(f"{platform}/ app checkout not found under {root}")
    if stage == BASELINE:
        proof = reusable_baseline(ws, platform)
        if proof:
            why = (f"source unchanged since {proof['stage']} [{proof.get('scope')}] passed at {proof['time'][:16]} "
                   f"(source_sha256 {proof['source_sha256'][:12]})")
            sp.append_receipt(ws, stage, "complete", scope=scope, platform=platform,
                              evidence=sp.RECEIPTS, note=f"reused by harness: {why}")
            if sp.summary_path(ws).is_file():
                sp.render(ws)
            return GateResult(stage, scope, platform, "reused", findings=[why])
    log_rel = f"evidence/stage-gates/{_slug(scope)}-{_slug(stage)}-{platform}.log"
    log = ws / log_rel
    log.parent.mkdir(parents=True, exist_ok=True)
    commands = gate_commands(platform, stage)
    failed: list[tuple[str, int, str]] = []
    with log.open("w", encoding="utf-8") as fh:
        for cmd in commands:
            shown = " ".join(cmd)
            fh.write(f"$ (cd {platform} && {shown})\n")
            fh.flush()
            try:
                proc = subprocess.run(cmd, cwd=app, env=gate_env(platform), capture_output=True, text=True,
                                      timeout=GATE_TIMEOUT)
                code, out = proc.returncode, (proc.stdout + proc.stderr)
            except FileNotFoundError as exc:
                code, out = 127, f"command not found: {exc.filename} (not a pass)"
            except subprocess.TimeoutExpired:
                code, out = 124, f"timed out after {GATE_TIMEOUT}s (not a pass)"
            fh.write(out.rstrip() + f"\n[exit {code}]\n\n")
            if code:
                failed.append((shown, code, out))
    command_text = " && ".join(" ".join(c) for c in commands)
    if not failed:
        sp.append_receipt(ws, stage, "complete", scope=scope, platform=platform,
                          command=f"cd {platform} && {command_text}", note=f"run by harness · log {log_rel}")
        if sp.summary_path(ws).is_file():
            sp.render(ws)
        return GateResult(stage, scope, platform, "complete", log=f"{sp.ws_rel(ws)}/{log_rel}")
    findings = []
    for shown, code, out in failed:
        tail = [ln for ln in out.strip().splitlines() if ln.strip()][-FINDING_LINES:]
        findings.append(f"$ {shown} → exit {code}\n" + "\n".join(f"  {ln}" for ln in tail))
    status = "failed"
    if stage == BASELINE:
        status = "blocked"
        sp.append_receipt(ws, stage, "blocked", scope=scope, platform=platform,
                          note="baseline broken before the slice: " + "; ".join(f"{s} exit {c}" for s, c, _ in failed)
                          + f" · log {log_rel}")
        if sp.summary_path(ws).is_file():
            sp.render(ws)
    return GateResult(stage, scope, platform, status, log=f"{sp.ws_rel(ws)}/{log_rel}", findings=findings)
