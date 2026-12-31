---
name: runtime-debugging
description: Diagnose Android or iOS runtime failures using scoped device logs, network/storage state, navigation and dependency diagnostics.
---

# Runtime Debugging

Use when an actual runtime failure needs diagnosis, not for routine implementation. Follow rule `OBS` and rule `SEC` when applicable. The active workflow owns approval, repair and verification; standalone QA does not authorize changing app code.

1. Identify the affected platform, selected device/simulator, app build and reproduction action. Preserve existing logs and sessions; avoid clearing app data or restarting unrelated processes.
2. Capture only the relevant category and reproduction interval. Use redacted status, route templates, counts, state transitions and error categories; do not collect raw payloads, private content, prompts, credentials or sensitive argument values.
3. Correlate the symptom to the boundary below. Report the observed failure, evidence path and likely cause; distinguish hypotheses from proven facts. Route repairs to the active change/bug-fixing workflow and repeat the affected gate to confirm.

| Boundary | Diagnostic signals |
|---|---|
| Network | Status, sanitized route template, retry count; 401 auth, 404 endpoint, timeout connectivity |
| Storage | Transaction boundaries, redacted query shape, row count; zero rows, constraint violations |
| ViewModel | Loading/error transitions, async task launch/cancel, state emissions |
| Navigation | Route type, stack/path depth; wrong argument type, missing destination |
| DI | Build/startup errors, missing binding or registration |
| Repository/cache | Cache hit/miss, local vs remote source, sync; stale values/repeated requests |

## Android

Use the selected serial: `adb -s <serial> logcat`, filter by configured app tag/category (e.g. `adb -s <serial> logcat -s '<AppName>/ApiClient' OkHttp`). Avoid unredacted interceptor output; inspect Hilt MissingBinding/ComponentProcessingException in build output. Room query callbacks are development-only and must not expose data or query arguments.

## iOS

Use Console.app or the selected simulator's log stream filtered by the app bundle subsystem and relevant category (App, Network, Database). Inspect task lifecycle and navigation path; SwiftData/CoreData SQL debug output is development-only and may disclose sensitive data — use only in controlled local fixtures and retain redacted evidence. Do not add verbose logging to release configurations.
