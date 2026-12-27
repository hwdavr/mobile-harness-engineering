"""Fixed stage gates the harness runs itself: Verify Baseline, Implement and Code Quality Fix.

These stages' gates only run fixed commands and read the result, so the agent does not need a model call
for them. They are run by `run-stage-gate.py` (one call) and, in agent sessions, by the post-shell
hook in `claude_hooks.py` right after the stage before them is recorded:

  - Code Quality Fix runs when the stage before it in the workspace's lane (Test, Testing or
    UI Verification) is recorded complete for a platform. It runs lint, the source-rule bundle, and
    the app's coverage gate (`check-coverage.sh`, 80% overall), as the `code-quality-fix` skill does.
  - Implement (sliced lane) builds, lints, runs the source rules, and runs the jscpd new-clone check.
    It is the first exit gate on the finished slice; with --no-record it checks code before device
    tests during the build, so findings are fixed before a device run instead of invalidating it. The
    agent records the stage by running this gate; the hook runs it when the stage was recorded
    complete some other way. Without jscpd the receipt says `jscpd gate: missing (not run)`.
  - Verify Baseline runs when Setup is recorded complete for a slice. It is reused instead of rerun
    when the app source is unchanged since the last complete Test and Code Quality Fix receipts
    for that platform (same `source_sha256`), because those runs already proved the same code green.

A change to one of the app's release files since the slice started (adapter `RELEASE_FILES`) adds the
release settings check (`check-release-config.py`) to Implement and Code Quality Fix. Code Quality Fix also looks
for secrets in the unpushed work (`check-secrets.py`) and, when a dependency file changed (adapter
`DEPENDENCY_FILES`), checks the shipped packages (`check-dependencies.py`).

Either gate is skipped when its own last complete receipt for that scope and platform has the
current `source_sha256`. A gate passes only when every command exits 0; all commands run even when
one fails, so the log shows every failure. A pass appends a `complete` receipt; a failed baseline or
Implement gate appends `blocked` (the next stage cannot start); a failed Code Quality Fix appends nothing, so the stage
stays open until the agent fixes the findings and runs `run-stage-gate.py` again.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import stage_progress as sp

CODE_QUALITY = "Code Quality Fix"
BASELINE = "Verify Baseline"
IMPLEMENT = "Implement"
GATED = (CODE_QUALITY, BASELINE, IMPLEMENT)
BLOCKING = {BASELINE: "baseline broken before the slice", IMPLEMENT: "quality checks failed before Test"}
HARNESS_RUN = "run by harness"
CLONE_CHECK = "../harness/scripts/lib/duplication.py"  # from the app root
RELEASE_CHECK = "../harness/scripts/check-release-config.py"  # from the app root
SECRET_CHECK = "../harness/scripts/check-secrets.py"
DEPENDENCY_CHECK = "../harness/scripts/check-dependencies.py"
CLONES_MISSING = "jscpd gate: missing (not run)"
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
        lint = ["./gradlew", "ktlintCheck", "detekt", "lintDebug"]
        if stage == IMPLEMENT:
            return [lint, SOURCE_RULES, ["./gradlew", "assembleDebug"]]
        return [lint, SOURCE_RULES,
                ["./gradlew", "koverLog", ":app:koverXmlReportDebug"], [*COVERAGE, ANDROID_COVERAGE_REPORT]]
    if platform == "ios":
        import harness_platform  # noqa: E402  (lib/ on sys.path)
        adapter = harness_platform.load("ios")
        # Fail in seconds, before xcodebuild, when the destination is not the 390 x 844 pt design viewport.
        simulator = ["python3", "harness/scripts/check-test-simulator.py",
                     adapter.XCODEBUILD_DESTINATION[adapter.XCODEBUILD_DESTINATION.index("-destination") + 1]]
        if stage == BASELINE:
            return [SOURCE_RULES, simulator, ["xcodebuild", *adapter.XCODEBUILD_DESTINATION, "test",
                                              f"-only-testing:{adapter.UNIT_TEST_TARGET}"]]
        lint = ["swiftlint", "lint", "--quiet"]
        if stage == IMPLEMENT:
            return [lint, SOURCE_RULES, ["xcodebuild", *adapter.XCODEBUILD_DESTINATION, "build"]]
        return [lint, SOURCE_RULES, simulator,
                ["rm", "-rf", IOS_COVERAGE_BUNDLE],  # xcodebuild refuses an existing result bundle
                # Unit target only: check-coverage.sh excludes views, design system, previews and UI-test
                # support, so UI tests add no measured coverage and their full run exceeds GATE_TIMEOUT.
                ["xcodebuild", *adapter.XCODEBUILD_DESTINATION, "test",
                 f"-only-testing:{adapter.UNIT_TEST_TARGET}", "-enableCodeCoverage", "YES",
                 "-resultBundlePath", IOS_COVERAGE_BUNDLE],
                [*COVERAGE, IOS_COVERAGE_BUNDLE,
                 *(arg for target in adapter.COVERAGE_OPTIONAL_EXCLUDED_TARGETS
                   for arg in ("--exclude-target-if-present", target))]]
    raise sp.ProgressError(f"unknown platform {platform}")


def baseline_app_commit(ws: Path, scope: str, platform: str) -> str | None:
    """App commit of the newest Verify Baseline receipt for this scope and platform."""
    receipts = ws / sp.RECEIPTS
    commit = None
    if receipts.is_file():
        for line in receipts.read_text().splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if (r.get("stage") == BASELINE and r.get("scope") == scope
                    and r.get("platform") == platform and r.get("app_commit")):
                commit = r["app_commit"]
    return commit


def clone_command(ws: Path, scope: str, platform: str, exceptions: str | None) -> list[str] | None:
    """The new-clone check from the app root, or None when jscpd is not installed."""
    if not shutil.which("jscpd"):
        return None
    base = baseline_app_commit(ws, scope, platform)
    if not base:
        raise sp.ProgressError(f"the Implement gate needs a {BASELINE} receipt with an app commit "
                               f"for {scope} ({platform})")
    command = ["python3", CLONE_CHECK, "--platform", platform, "--new-since", base]
    app = ws.parent.parent / platform
    return command + (["--exceptions", os.path.relpath(Path(exceptions).resolve(), app)] if exceptions else [])


def changed_files(ws: Path, scope: str, platform: str) -> list[str]:
    """App files changed, committed or not, since the scope's baseline commit, or since the workspace's first receipt;
    without either, every file counts as changed."""
    app = ws.parent.parent / platform
    base = baseline_app_commit(ws, scope, platform) or next(
        (r["app_commit"] for r in sp.read_receipts(ws) if r.get("platform") == platform and r.get("app_commit")), None)
    listings = [["ls-files", "-o", "--exclude-standard"], ["diff", "--name-only", "--no-renames", base] if base else ["ls-files"]]
    changed: list[str] = []
    for listing in listings:
        done = subprocess.run(["git", "-C", str(app), *listing], capture_output=True, text=True)
        if done.returncode:
            raise sp.ProgressError(f"cannot list the files changed in {platform}/: {done.stderr.strip()}")
        changed += done.stdout.splitlines()
    return changed


def security_commands(ws: Path, stage: str, scope: str, platform: str) -> list[list[str]]:
    """The release settings, secret and package checks due in this gate, from the app root."""
    import harness_platform  # noqa: E402  (lib/ on sys.path)
    if stage not in (IMPLEMENT, CODE_QUALITY):
        return []
    adapter, changed = harness_platform.load(platform), changed_files(ws, scope, platform)
    commands = [["python3", SECRET_CHECK]] if stage == CODE_QUALITY else []
    if any(re.search(adapter.RELEASE_FILES, path) for path in changed):
        commands.append(["python3", RELEASE_CHECK, "--platform", platform])
    if stage == CODE_QUALITY and any(re.search(adapter.DEPENDENCY_FILES, path) for path in changed):
        commands.append(["python3", DEPENDENCY_CHECK, "--platform", platform])
    return commands


def gate_env(platform: str, common_root: Path) -> dict[str, str]:
    env = dict(os.environ)
    if not env.get("HARNESS_COMMON_ROOT"):
        env["HARNESS_COMMON_ROOT"] = str(common_root.resolve())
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
    elif stage == IMPLEMENT and IMPLEMENT in order:
        target = IMPLEMENT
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
        # An Implement receipt the agent wrote itself triggers the gate; it does not prove it.
        proofs = [r for r in receipts if str(r.get("note", "")).startswith(HARNESS_RUN)] \
            if target == IMPLEMENT else receipts
        own = _latest_complete(proofs, (target,), p, scope)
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
    note: str = ""
    command: str = ""
    recorded: bool = True
    findings: list[str] = field(default_factory=list)

    def line(self) -> str:
        where = f"{self.stage}{' [' + self.scope + ']' if self.scope != sp.FEATURE_SCOPE else ''} ({self.platform})"
        if self.status == "complete":
            receipt = "recorded by the harness" if self.recorded else "checks passed; receipt deferred"
            extra = f" · {self.note}" if self.note else ""
            return f"{where}: PASS, {receipt}{extra} · log {self.log}"
        if self.status == "reused":
            return f"{where}: PASS, reused: {self.findings[0]}"
        verdict = "BLOCKED, recorded as blocked" if self.status == "blocked" else "FAIL, not recorded"
        return f"{where}: {verdict} · log {self.log}\n" + "\n".join(self.findings)


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()


def record_gate_success(ws: Path, result: GateResult) -> None:
    """Append the success receipt after every required stage check has passed."""
    if result.status != "complete":
        raise sp.ProgressError(f"cannot record {result.stage} gate with status {result.status}")
    workspace = sp.ws_rel(ws)
    log_rel = result.log.removeprefix(f"{workspace}/")
    sp.append_receipt(ws, result.stage, "complete", scope=result.scope, platform=result.platform,
                      command=result.command, note=f"{HARNESS_RUN} · log {log_rel}" + (f" · {result.note}" if result.note else ""))
    result.recorded = True
    if sp.summary_path(ws).is_file():
        sp.render(ws)


def run_gate(ws: Path, stage: str, scope: str, platform: str, *, record: bool = True,
             exceptions: str | None = None) -> GateResult:
    if stage not in GATED:
        raise sp.ProgressError(f"no harness-run gate for stage '{stage}'")
    if not record and stage == BASELINE:
        raise sp.ProgressError("Verify Baseline always records its result")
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
    commands = gate_commands(platform, stage)
    note = ""
    if stage == IMPLEMENT:
        clones = clone_command(ws, scope, platform, exceptions)
        commands += [clones] if clones else []
        note = "" if clones else CLONES_MISSING
    commands += security_commands(ws, stage, scope, platform)
    log_rel = f"evidence/stage-gates/{_slug(scope)}-{_slug(stage)}-{platform}.log"
    log = ws / log_rel
    log.parent.mkdir(parents=True, exist_ok=True)
    failed: list[tuple[str, int, str]] = []
    with log.open("w", encoding="utf-8") as fh:
        for cmd in commands:
            shown = " ".join(cmd)
            fh.write(f"$ (cd {platform} && {shown})\n")
            fh.flush()
            try:
                proc = subprocess.run(cmd, cwd=app, env=gate_env(platform, root), capture_output=True, text=True,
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
        result = GateResult(stage, scope, platform, "complete", log=f"{sp.ws_rel(ws)}/{log_rel}",
                            command=f"cd {platform} && {command_text}", recorded=record, note=note)
        if record:
            record_gate_success(ws, result)
        return result
    findings = []
    for shown, code, out in failed:
        tail = [ln for ln in out.strip().splitlines() if ln.strip()][-FINDING_LINES:]
        findings.append(f"$ {shown} → exit {code}\n" + "\n".join(f"  {ln}" for ln in tail))
    status = "failed"
    if stage in BLOCKING and record:
        status = "blocked"
        sp.append_receipt(ws, stage, "blocked", scope=scope, platform=platform,
                          note=f"{BLOCKING[stage]}: " + "; ".join(f"{s} exit {c}" for s, c, _ in failed)
                          + f" · log {log_rel}")
        if sp.summary_path(ws).is_file():
            sp.render(ws)
    return GateResult(stage, scope, platform, status, log=f"{sp.ws_rel(ws)}/{log_rel}", findings=findings)
