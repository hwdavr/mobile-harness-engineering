# Architecture Rules

The common contract for split rule ARCH. Platform files define concrete technologies and layout.

## Layer model

UI → Presentation → Domain ← Data. Dependencies only flow inward; the app composition root wires
implementations.

| Layer | Owns | Must not |
|---|---|---|
| UI | Render a single screen state, dispatch actions, focus/animation/navigation callbacks | Business decisions, repository/service/database calls, DTO mapping, data-layer imports |
| Presentation | State transitions, use-case orchestration, domain-to-UI mapping, transient effects | Persistence, direct transport/storage access, heavy domain logic, data-layer implementation imports |
| Domain | Business rules, validation, domain models, repository contracts | Framework, UI, transport or persistence implementation dependencies |
| Data | Fetch/store, DTO-to-domain mapping, repository implementations | Expose DTOs outside Data, own UI state or navigation |

- Keep screen state with one primary ViewModel; one-off events are separate from persistent UI state.
- DI uses explicit contracts and scopes dependencies to their appropriate app or screen lifetime.
- Complex processing (e.g. AI or rich text) can define domain contracts with platform implementations in
  Data. Document the boundary; keep heavy processing off the UI thread.
- New feature logic requires tests (rule TEST). Review and exceptions follow the active workflow; never
  bypass a checker without a documented user-approved false positive.

## Architecture Verification

The platform full-source rules bundle and lint checks enforce mechanically detectable boundaries.
Review semantic ownership, state transitions, mapping correctness and DI lifetimes on affected boundaries.
Do not repeat automated checker findings as manual checklist work.
