# Rule Applicability Template

Decision vocabulary and default triggers for the `## Rule Applicability` section of
`implementation-plan.md`, the single source of truth for planning, implementation, and review.
Keep all ten rows. Every `Required` row has a planned verification: the plan's `### Rule
Verification` (sliced lane) or, for a bug fix, the row's "Planned work and evidence" cell. Neither
copies the full matrix.

## Rule Applicability

### Decision vocabulary

- `Required` — the rule applies to this change; plan concrete work and verification.
- `Not applicable — <feature-specific reason>` — the rule's trigger is absent; state
  why rather than deleting the row. When analytics is not required, use
  `Not applicable — analytics: none`.
- `Exception — approved by <user/date>` — only a direct documented user approval may
  override a rule. Cite the approved exception and its boundary.

| Rule ID | Rule document | Default | Decision for this change | Trigger / rationale | Planned evidence |
|---|---|---|---|---|---|
| ARCH | Common + platform | Always | <decision> | Layers, dependencies, DI, and state ownership. | <plan/review evidence> |
| IMPL | Common | Always | <decision> | Real behavior, branches, callbacks, and approved exceptions. | <tests/review evidence> |
| TEST | Common + platform | Always | <decision> | Select the required unit, integration, UI, or contract evidence. | <test IDs/commands> |
| SUI | Common + platform | Conditional | <decision> | UI view (Compose / SwiftUI), state, accessibility, color, or keyboard/input change. | <design/test/review evidence> |
| L10N | Common + platform | Conditional | <decision> | User-visible copy, dynamic format, plural, or accessibility label. | <resource/checker evidence> |
| NAV | Common + platform | Conditional | <decision> | Route, destination, deep link, tab, or back-stack change. | <navigation/test evidence> |
| API | Common | Conditional | <decision> | Endpoint, DTO, schema, error contract, or OpenAPI change. | <contract/integration evidence> |
| OBS | Common + platform | Conditional | <decision> | Async/network/persistence/error boundary, recovery, or diagnostic logging change. | <logger/review evidence> |
| ANL | Common | Conditional | <decision> | Screen impression, user action, funnel, business outcome, or product-approved error event. | <event/review evidence> |
| SEC | Common + platform | Conditional | <decision> | Authentication, sensitive storage, URI/IPC, exported components, network/TLS, WebView, AI/model, SDK, or release-security boundary. | <boundary/test/review evidence> |

Resolve documents by Rule ID with `resolve-rules.py --platform <android|ios>`; common precedes platform.

### Guardrails

- Do not add analytics or logs only to avoid a `Not applicable` decision.
- Any log that is added must use the project's approved structured logger, an
  appropriate level, and no PII, secrets, or user-generated sensitive content.
- A reviewer independently checks the diff for triggers; an unsupported decision is a
  blocking finding.
