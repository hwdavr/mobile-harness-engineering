# Security Rules

Common trust-boundary contract for split SEC; load platform details for affected APIs. Required when a
change crosses authentication/session, sensitive storage, untrusted inputs/URI/file/IPC, permissions,
networking/TLS, WebView/rendering, AI/model, third-party SDK or release security boundaries. When none
apply record a reason. A change only to data shape in existing protected storage is not by itself SEC
Required if protection/access are unchanged; new validation of untrusted data or changes to
protection/access are Required.

## Trust-Boundary Invariants

- External input is untrusted, including user text, backend/model output, links, navigation, files and
  IPC. Validate bounded type, size, encoding, scheme, host/authority, MIME and allowed values; reject
  malformed, blank, oversized, unknown or ambiguous input with deterministic safe fallback. Validation
  failure must not grant privileged navigation/data access.
- No committed keys, tokens, credentials or signing material; use approved untracked configuration. Never
  log, transmit to analytics, include in error messages or expose in diagnostics private content,
  prompts/model output, credentials, PII or sensitive identifiers. Redact before telemetry/crash
  reporting. Protect sensitive storage and clear session state at logout; review incidental disclosure
  via backups, previews, notifications and clipboard.
- Production uses HTTPS with normal certificate/hostname verification. No blanket cleartext/ATS bypass or
  trust-all TLS. Any development exception is narrow, documented, approved and excluded from release.
  Test-only endpoints require explicit gated composition, allowlisted local address with valid port and
  fail-closed configuration; never fallback to live production. Validate/map responses; transport success
  is not authorization.
- Avoid WebViews unless required. Least-privilege scripting, storage, file/content/network access; no
  untrusted JavaScript bridges or direct injection into JS/HTML sinks. Restrict navigation; strict
  Mermaid security mode and bounded/sanitized source.
- Minimize permissions, component/IPC/extension exposure and shared access; validate caller/input before
  data access or privileged actions.
- Bound and delimit every model prompt field; no unnecessary private content. Accept exact typed
  allowlisted output, reject unknown/prose/markup/blank/oversized results, isolate requests and use
  deterministic fallback. External model/service, private upload or exposed prompts require explicit
  product/security review.
- Release contains no staging endpoints, inspectors, test hooks or sensitive verbose logs. Review actual
  release settings and third-party SDK data collection, permissions and transitive vulnerabilities;
  minimize telemetry.
- No suppression or broader exclusion to pass; fix root causes or document an explicitly user-approved
  false positive.

## Required Evidence and Enforcement

For SEC Required, document the boundary, validation, least privilege and failure behavior; test malformed
input, redaction, auth failures and secure fallback as applicable. Platform behavior requires real
on-device boundary evidence (RUNTIME-EVIDENCE); fake evidence is supplemental and missing runtimes block.
Run full-source checks including AI/WebView security contract, platform lint/build, and applicable
security checks: release-config check on release-setting changes, secret scan before push, dependency
check on dependency changes. The user alone accepts findings. Static checks cover recognized patterns,
not all storage, IPC, permissions, SDK or release risks; perform `security-and-hardening` review of changed
boundary.
Backend controls, compliance certification and penetration testing need their own owners; they do not
waive client rules.
