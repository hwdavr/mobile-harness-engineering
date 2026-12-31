# Analytics Rules

Common ANL contract. Assess approved tracking needs (screen views, user actions, funnel steps, errors,
latency or breadcrumbs) in the change's Rule Applicability matrix; if none apply record Not applicable
with reason. Do not invent tracking solely to satisfy a gate.

- ViewModel owns approved events, never UI views. Follow existing event naming, typically
  `<object_or_screen>_<action>`.
- Match approved event names, counts, parameters and ordering; do not derive expectations from existing
  code.
- Never emit tokens, passwords, payment data, sensitive IDs, prompts/model output or private note
  content; PII requires explicit product/privacy authorization and SEC constraints.
- Operational logs follow OBS, not analytics.
- Use `analytics-event-validator` for applicable verification. Its live collector is Android-specific; iOS
  requires compatible supplied capture with explicit limitations. Missing capture/contract is
  inconclusive, never passing.
