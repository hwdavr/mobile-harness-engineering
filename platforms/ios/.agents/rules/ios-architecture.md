# iOS Architecture Rules

iOS mechanics for rule `ARCH`. Resolve and read its common contract first; it owns layer responsibilities.

- Protocol-based DI at app entry. App-scoped services through `@Environment` or lightweight service
  locator; screen-scoped ViewModel via `@State` or appropriate environment injection. No
  ModelContext/URLSession in Domain, no UIKit/SwiftUI/transport/persistence implementation imports in
  Domain. Heavy processing off main actor.
- One `@Observable` ViewModel and primary state enum/struct per screen; no scattered `@State` business flags.
  Separate closure/async stream one-off effects from persistent state.
  Cover loading, success, empty, error and retry where the screen can reach them.
- Keep DTOs and decoding/mapping in Data; map domain models to UI models in ViewModel layer.
- A SwiftData schema change uses a new `VersionedSchema` and ships a migration.

## File structure and coverage boundary

| Folder | Contents |
|---|---|
| `Views/<Feature>/` | SwiftUI screen, `Components/` and view helpers |
| `ViewModels/` | `@Observable` ViewModels, UI state, UI models and Domain-to-UI mappers |
| `Domain/<Feature>/` | Use cases, models and repository protocols |
| `Data/<Feature>/` | `Remote/` URLSession DTOs, `Local/` SwiftData, repository implementations and mappers |

Never locate a ViewModel in `Views/`, or a SwiftUI View in a ViewModel file. Rendering exclusions must not
exclude ViewModels or mappers; coverage thresholds follow TEST.
Run `check-full-source-rules.sh` and SwiftLint; diagnose with `check-architecture-rules.sh`.
