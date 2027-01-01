# Android Architecture Rules

Android mechanics for rule `ARCH`. Resolve and read its common contract first; it owns boundaries and
responsibilities.

- Hilt DI at app composition root; `@Singleton` for app-scoped services/repositories and `@ViewModelScoped`
  for a single ViewModel. Keep Context out of Domain; use in Data only when unavoidable. Domain has no
  Android SDK/Context/Bundle, Retrofit or Room dependencies. Heavy feature processing runs off main
  thread.
- One immutable UiState data class exposed via StateFlow per screen; sealed class only for truly distinct
  modes. No scattered business booleans; separate one-off Channel/SharedFlow events.
  Cover loading, success, empty, error and retry where the screen can reach them.
- DTOs/mappers live in Data, Domain-to-UI mapping in Presentation. No Retrofit/Room or implementation
  types in ViewModel/UI.
- A Room schema change increments the `AppDatabase` version and ships a migration.
- Use explicit sorted imports, no wildcard or inline fully qualified class names in production or tests
  (ktlint/architecture checks).

## Package structure and coverage boundary

| Folder | Contents |
|---|---|
| `ui/<feature>/screen/`, `components/` | Compose entry/content, reusable views |
| `ui/<feature>/viewmodel/`, `model/`, `mapper/` | ViewModel + UiState, UI models, Domain-to-UI |
| `domain/<feature>/usecase/`, `model/`, `repository/` | Use cases, models, repository interfaces |
| `data/<feature>/remote/`, `local/`, `repository/`, `mapper/` | Retrofit/DTOs, Room/DAOs, repositories, DTO-to-domain |

Never locate a `@Composable` in `viewmodel/` or a ViewModel in `screen/` or `components/`. Kover exclusions use
package wildcards (`*.screen`, `*.components`), not individual class names; coverage follows TEST.
Run `check-full-source-rules.sh`, `ktlintCheck` and detekt; diagnose with `check-architecture-rules.sh`.
