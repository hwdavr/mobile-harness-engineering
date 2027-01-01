---
trigger: always_on
---

# Testing Strategy Rules — iOS

Follow common TEST; `<App>` = `app_target` in `harness/app.json`. Off-device means unit-test host without
simulator services.

| Layer | Location and framework |
|---|---|
| Unit | `<App>Tests/`, Swift Testing `@Test`/`#expect`, `*Tests` |
| Integration | `<App>Tests/`, Swift Testing/XCTest async, `URLProtocol` subclass for network traffic, SwiftData in-memory |
| Shipped app/network boundary | `<App>UITests/`, real app and URLSession with deterministic loopback |
| On-device UI | `<App>UITests/`, XCUITest |

No XCUITest classes merely for ephemeral QA. Run the coverage-enabled test command in the platform
`AGENTS.md`, then this, repeating `--min-file` for each new ViewModel or use case:

```bash
bash harness/scripts/check-coverage.sh <xcresult> --min-file <path>=90
```

Rendering Views/DesignSystem, review previews and UI-test-only composition excluded.
