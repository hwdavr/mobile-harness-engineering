# Runtime Observability Rules

Platform-neutral logging and debugging rules. The logging API, examples, and log-filtering commands
are in each app's `.agents/rules/observability.md` (Android: `android.util.Log` + logcat;
iOS: `os.Logger` + Console / `log stream`).

## Log Format

- Every log uses a consistent category prefixed with the application's root tag:
  `<AppName>/<Component>` (e.g. `NotesApp/HomeScreen`). This is mandatory for filtering.
- Never log PII (email, user ID, user-generated sensitive content) at any level.

## Log Levels

| Level | When to use | Example |
|-------|-------------|---------|
| `DEBUG` | Development-time detail — stripped in release | Parsed response body, ViewModel state snapshot |
| `INFO` | Significant lifecycle events | Screen opened, user action confirmed |
| `WARN` | Recoverable anomaly — worth investigating | Cache miss, retry attempt, empty API response |
| `ERROR` | Non-recoverable failure — always investigate | Exception caught, API 5xx, DB write failed |

## What to Check When Debugging

| Area | Category | Look for | Common signals |
|------|----------|----------|----------------|
| API / Network | `<AppName>/ApiClient` | HTTP status, request URL, truncated body, retry count | `401` token expired · `404` wrong endpoint · timeout → connectivity |
| Local database | `<AppName>/Dao` / store logs | statement/query executed, row count, transaction boundaries | `0 rows` query mismatch · constraint violation |
| ViewModel / State | `<AppName>/<ViewModel>` | UI-state transitions, stream emissions, task launch/cancel | stuck in `Loading` → upstream never emits · `Error` → check cause |
| Navigation | `<AppName>/Navigation` | route, argument values, stack depth | wrong argument type · blank screen → missing start destination |
| Dependency injection | build/startup output | missing bindings/registrations | app crashes at startup |
| Repository / Cache | `<AppName>/Repository` | cache hit/miss, data source chosen, sync trigger | stale data → no invalidation · repeated calls → no cache write |

Filter device logs with the platform command in the app's `observability.md`.
