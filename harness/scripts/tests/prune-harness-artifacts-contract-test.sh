#!/usr/bin/env bash
# Contract: prune-harness-artifacts.py keeps the written record and open-workspace
# evidence, prunes only raw output of Complete workspaces and stale unreferenced QA runs,
# is a dry run without --apply, and rotates the scheduler log in place.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PRUNE="$SCRIPT_DIR/../prune-harness-artifacts.py"
W="$(mktemp -d "${TMPDIR:-/tmp}/prune-harness-artifacts.XXXXXX")"
trap 'rm -rf "$W"' EXIT

fail_test() { echo "FAIL: $1" >&2; exit 1; }

mkdir -p "$W/docs/product" "$W/.scratch/2026-01-01-done/evidence" "$W/.scratch/2026-01-02-open" \
  "$W/.qa-artifacts/old-referenced" "$W/.qa-artifacts/old-unreferenced" "$W/.qa-artifacts/recent"
cat > "$W/docs/product/product.md" <<'EOF'
<!-- HARNESS_TRACKER_START -->
| ID | Feature | Workspace | Status | Updated | Notes |
|---|---|---|---|---|---|
| done | Done | [.scratch/2026-01-01-done/](../../.scratch/2026-01-01-done/) | Complete | 2026-01-01 | n |
| open | Open | [.scratch/2026-01-02-open/](../../.scratch/2026-01-02-open/) | To be human reviewed | 2026-01-02 | n |
<!-- HARNESS_TRACKER_END -->
EOF
echo summary > "$W/.scratch/2026-01-01-done/summary.md"
echo raw > "$W/.scratch/2026-01-01-done/gradle.log"
echo apk > "$W/.scratch/2026-01-01-done/evidence/app.apk"
mkdir -p "$W/.scratch/2026-01-01-done/evidence/ui.xcresult/Data" "$W/.scratch/2026-01-02-open/ui.xcresult/Data"
echo d > "$W/.scratch/2026-01-01-done/evidence/ui.xcresult/Data/data.0"
echo plist > "$W/.scratch/2026-01-01-done/evidence/ui.xcresult/Info.plist"
echo d > "$W/.scratch/2026-01-02-open/ui.xcresult/Data/data.0"
echo raw > "$W/.scratch/2026-01-02-open/gradle.log"
echo 'Evidence: `.qa-artifacts/old-referenced/report.json`' > "$W/.scratch/2026-01-02-open/summary.md"
for d in old-referenced old-unreferenced recent; do echo r > "$W/.qa-artifacts/$d/run.log"; done
mkdir -p "$W/.qa-artifacts/old-large-reference" "$W/.qa-artifacts/old-tracked"
echo r > "$W/.qa-artifacts/old-large-reference/run.log"
echo r > "$W/.qa-artifacts/old-tracked/run.log"
echo tracked > "$W/.scratch/2026-01-01-done/tracked.log"
python3 - "$W" "$PRUNE" <<'EOF'
import pathlib, sys
root, script = map(pathlib.Path, sys.argv[1:])
sys.path.insert(0, str(script.parent))
from lib.quick_completion import record_success
for name in ("fast-verified", "fast-partial", "fast-stale", "fast-archived"):
    workspace = root / ".scratch" / ("2026-01-03-" + name)
    workspace.mkdir()
    intent = "**Mode**: fast\n**Platforms**: android, ios\n**Status**: Archived — 2026-01-03\n"
    (workspace / "intent.md").write_text(intent)
    (workspace / "raw.log").write_text("raw")
    if name != "fast-archived":
        record_success(workspace, "android", intent)
    if name in ("fast-verified", "fast-stale"):
        record_success(workspace, "ios", intent)
    if name == "fast-stale":
        (workspace / "intent.md").write_text(intent + "changed\n")
log = root / ".scratch/2026-01-02-open/large.log"
log.write_text("x" * 5_000_001 + "\n.qa-artifacts/old-large-reference/run.log\n")
EOF
head -c 2000000 /dev/zero > "$W/gen.log"

python3 - "$W" <<'EOF'
import os, sys, time
root = sys.argv[1]; old = time.time() - 60 * 86400
for dirpath, _, files in os.walk(root, topdown=False):
    if dirpath.endswith("recent") or dirpath == root:
        continue
    for f in files:
        os.utime(os.path.join(dirpath, f), (old, old))
    os.utime(dirpath, (old, old))
EOF

if blocked=$(python3 "$PRUNE" --root "$W" --keep-runs 1 --apply 2>&1); then
  fail_test "pruning without Git metadata succeeded"
fi
printf '%s\n' "$blocked" | grep -Fq 'Cannot determine Git-tracked files' || fail_test "wrong Git failure: $blocked"
[ -f "$W/.scratch/2026-01-01-done/gradle.log" ] || fail_test "Git failure deleted evidence"
git -C "$W" init -q
git -C "$W" add -f .scratch/2026-01-01-done/tracked.log .qa-artifacts/old-tracked/run.log

ln -s "$W/.qa-artifacts/old-referenced" "$W/.scratch/2026-01-02-open/linked-evidence"
if blocked=$(python3 "$PRUNE" --root "$W" --keep-runs 1 --apply 2>&1); then
  fail_test "pruning with unscannable active evidence succeeded"
fi
printf '%s\n' "$blocked" | grep -Fq 'Cannot safely scan linked evidence directory' || fail_test "wrong scan failure: $blocked"
[ -f "$W/.scratch/2026-01-01-done/gradle.log" ] || fail_test "scan failure deleted evidence"
rm "$W/.scratch/2026-01-02-open/linked-evidence"

dry=$(python3 "$PRUNE" --root "$W" --keep-runs 1)
[ -f "$W/.scratch/2026-01-01-done/gradle.log" ] || fail_test "dry run deleted a file"
printf '%s\n' "$dry" | grep -Fq 'WOULD DELETE .scratch/2026-01-01-done/gradle.log' || fail_test "dry run omitted a Complete workspace log"
printf '%s\n' "$dry" | grep -Fq 'WOULD DELETE .scratch/2026-01-01-done/evidence/ui.xcresult (' || fail_test "dry run omitted a Complete workspace xcresult bundle as one item"
printf '%s\n' "$dry" | grep -Fq 'ui.xcresult/' && fail_test "dry run listed files inside an xcresult bundle"

python3 "$PRUNE" --root "$W" --keep-runs 1 --apply --rotate-log "$W/gen.log" --log-max-mb 1 >/dev/null

[ ! -e "$W/.scratch/2026-01-01-done/gradle.log" ] || fail_test "Complete workspace log was kept"
[ ! -e "$W/.scratch/2026-01-01-done/evidence/app.apk" ] || fail_test "Complete workspace APK was kept"
[ ! -e "$W/.scratch/2026-01-01-done/evidence/ui.xcresult" ] || fail_test "Complete workspace xcresult bundle was kept"
[ -d "$W/.scratch/2026-01-02-open/ui.xcresult" ] || fail_test "open workspace xcresult bundle was pruned"
[ -f "$W/.scratch/2026-01-01-done/summary.md" ] || fail_test "Complete workspace summary was pruned"
[ -f "$W/.scratch/2026-01-02-open/gradle.log" ] || fail_test "open workspace log was pruned"
[ -d "$W/.qa-artifacts/old-referenced" ] || fail_test "QA run referenced by an open workspace was pruned"
[ -d "$W/.qa-artifacts/old-large-reference" ] || fail_test "large log reference was ignored"
[ -d "$W/.qa-artifacts/old-tracked" ] || fail_test "tracked QA run was pruned"
[ -f "$W/.scratch/2026-01-01-done/tracked.log" ] || fail_test "tracked log was pruned"
[ ! -e "$W/.scratch/2026-01-03-fast-verified/raw.log" ] || fail_test "verified fast-mode evidence was kept"
for name in fast-partial fast-stale fast-archived; do
  [ -f "$W/.scratch/2026-01-03-$name/raw.log" ] || fail_test "$name fast workspace was pruned without all current receipts"
done
[ -d "$W/.qa-artifacts/recent" ] || fail_test "recent QA run was pruned"
[ ! -e "$W/.qa-artifacts/old-unreferenced" ] || fail_test "stale unreferenced QA run was kept"
[ ! -s "$W/gen.log" ] && [ -s "$W/gen.log.1" ] || fail_test "scheduler log was not rotated in place"

echo "PASS: artifact retention keeps records and open evidence, prunes Complete raw output and stale QA runs, and rotates the scheduler log."
