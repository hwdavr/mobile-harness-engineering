# Optional Graphify and jscpd integrations

The [tool registry](registry.yaml) lists the harness tools that need user setup.

Graphify and jscpd are opt-in and independent. They use the existing source review and Code Quality Fix
workflow. The platform architecture, lint, test and coverage checks still provide the required
harness evidence.

## Graphify

Install a current [Graphify CLI](https://github.com/Graphify-Labs/graphify) separately
(`uv tool install graphifyy`). Use a version that exposes `extract --code-only --out`,
`query --budget` and the desired symbol lookup commands. Set the `enabled` field under
`tools → graphify` to `true` in [registry.yaml](registry.yaml).
The adapter reads the registry with Ruby's standard YAML library. From the harness root:

```sh
python3 harness/scripts/code-intelligence.py --refresh
python3 harness/scripts/code-intelligence.py --literal TreeSearch 'Where are the tree search implementations?'
python3 harness/scripts/code-intelligence.py --scope ios --refresh
python3 harness/scripts/code-intelligence.py --scope ios --mode callers TreeSearch
python3 harness/scripts/code-intelligence.py --scope android --refresh --mode affected TreeSearch
python3 harness/scripts/code-intelligence.py --refresh --export-html
```

The root index spans the checked-out modules. A directory scope maintains a smaller independent
index and limits both retrieval and source fallback to that subtree. Use the root for cross-module
dependencies. A repeat refresh passes the same output directory to Graphify for incremental
extraction. Delete `.scratch/graphify-cache/` to start over. There is no database, hosted service,
or Git hook. Generated build directories are outside the scan. The freshness check uses the
visible file inventory, file metadata and Graphify version. Set `enabled: false` to disable Graphify.
Missing, stale, ambiguous and failed queries fall back to literal `rg`.
Use `--literal` to supply a symbol or other exact anchor for natural-language queries.

Use `--export-html` to write `graph.html` alongside the scope's cached `graph.json`. Open the
printed path in a browser. Add `--refresh` when the index is missing or stale, or `--scope ios`
or `--scope android` for a smaller view. The registry's `tools.graphify.html_node_limit` defaults
to 10,000. Graphify groups nodes into communities when the graph exceeds that limit.

For reuse discovery, compare candidate definitions and their callers. For impact, trace reverse
dependencies, then open the referenced files and find other callers with native search. For
spec–code consistency, search the approved Markdown requirements and shared contracts directly,
then use their symbols as graph anchors. Verify each claim against source and tests. AST matches
are mechanically extracted leads. Graph relationships can be incomplete or inferred. If a
document genuinely needs semantic extraction, use Graphify's optional native workflow separately
with an approved backend and label those results as AI-inferred.

## jscpd

[jscpd](https://jscpd.dev/reference/cli) detects duplicated code locally. Install it with
`npm install -g jscpd@5` (5.4 or later) and confirm that `jscpd --version` works. All commands run
from the repository root; a scan failure or a missing tool returns 2, never a silent pass.

### New-clone gate

```sh
python3 harness/scripts/run-stage-gate.py "$FEATURE_DIR" --stage 'Code Quality Fix' \
  --platform android --slice US-1 --jscpd-gate
python3 harness/scripts/run-stage-gate.py "$FEATURE_DIR" --stage 'Code Quality Fix' \
  --platform ios --slice US-2 --jscpd-gate \
  --jscpd-exceptions "$FEATURE_DIR/evidence/jscpd-exceptions-ios.json"
python3 harness/scripts/lib/duplication.py --platform ios --new-since <app-commit>
```

In the sliced lane, `--stage Implement` always runs this check, before device tests; add
`--jscpd-exceptions` there for approved clones. Without jscpd its receipt says
`jscpd gate: missing (not run)`.

The gate fails (exit 1) only on clones **added** since a base commit of that app's repository; the
duplication that already existed never blocks. `--jscpd-gate` uses the app commit of the scope's
Verify Baseline receipt, or `--jscpd-base REF`; with neither it fails. It matches renamed copies too
(`--ignore-identifiers --ignore-literals --ignore-annotations`) and ignores clones made only of
`import` lines, including ones that run on into annotations and the opening line of the next
declaration. The report is `.scratch/jscpd/<platform>/jscpd-new.json`, and each added clone is
printed with both locations. Remove the duplication; an exception needs user approval recorded in
the change's evidence. The gate fails by default. With `--jscpd-exceptions`, it passes only when a
version 1 JSON manifest records the same platform, resolved base commit, every new clone's
fingerprint and reason, user/date approval, and the current report-content SHA-256. The content hash
covers the entire JSON report except jscpd's volatile `statistics.detectionDate`. Clone fingerprints
include both source windows and the matched fragment. The manifest must list the complete new-clone
set exactly: extra, missing, changed, or stale clones fail. A raw report file SHA-256 can still be
recorded alongside the manifest as evidence, but it is not used by the gate because the scan timestamp
changes on every run. The report hash is computed by `duplication._report_content_sha256`.

Accepted matches are listed in [`docs/knowledge/pitfalls/jscpd-accepted-clones.md`](../../docs/knowledge/pitfalls/jscpd-accepted-clones.md):
check it before reworking or asking about a match, and add every newly approved exception to it.

### Advisory report

```sh
python3 harness/scripts/lib/duplication.py --platform android
python3 harness/scripts/run-stage-gate.py "$FEATURE_DIR" --stage 'Code Quality Fix' \
  --platform ios --jscpd-report
```

Writes to `.scratch/jscpd/<platform>/`: `jscpd-report.json` and `.md` (exact clones),
`jscpd-similar.json` (functions with a similar structure and near-miss clones with up to 3 changed
lines; test files are left out), and `jscpd-complexity.json` (the ten most complex files). Review
matches against the code and prioritize blocks touched by the current change. Nothing here blocks.

### Android-to-iOS comparison

```sh
jscpd --semantic-download          # once: CodeRankEmbed, 548 MB from huggingface.co
python3 harness/scripts/lib/duplication.py --compare \
  --android android/app/src/main/java/<package path>/ui/<feature> \
  --ios ios/<AppTarget>/Views/<Feature>
```

Pairs each Android function with its closest iOS function by meaning, using the local embedding
model (nothing leaves the machine), and lists the functions on either side without a counterpart.
Without `--android`/`--ios` it compares the whole apps. Writes `.scratch/jscpd/compare/` (JSON and
Markdown). The result is a lead list for `android_logic_map.md`: a missing counterpart is a
candidate gap to check, not proof of one, and parity is still proven by tests.

Known blind spots, each seen on this project (2026-12-12); check them before recording a gap:

- **Logic in a different layer.** Android keeps session state in `DefaultSessionRepository` and its
  `AuthViewModel` only maps it for the screen; the iOS `AuthViewModel` holds that state itself. The
  mapping functions have no iOS twin, and iOS `signOut` pairs with the Android repository instead.
- **Declarations without a body.** Retrofit endpoints in an `interface` (Android `NotesService`) are
  not functions to the comparison; only the hand-written iOS calls are, so the iOS side looks
  unmatched.
- **The same job in different libraries.** Moshi's `JsonWriter` and Swift's `Encoder`, or OkHttp and
  `URLSession` setup, do the same work in code too different to pair.
- **UI code.** Compose and SwiftUI split a screen into functions differently, so view files score
  low even when the screen is fully ported.

Read the paired files side by side: in these cases the behavior matched, and the real differences
(a response-size cap and timeouts set differently) only showed up by reading the code.

## Chromium for Claude Design

`harness/scripts/design_adapters/claude_design_layout.py` draws stored Claude Design screens in Chromium. It is needed only
when `UX/design-tool.json` selects `claude-design`. Install Playwright's headless build, or set `HLS_CHROMIUM` to another one:

```bash
npx playwright install chromium-headless-shell
```

Run the extractor outside the agent sandbox, where Chromium cannot start. A missing browser fails the extraction; no
other tool is substituted.
