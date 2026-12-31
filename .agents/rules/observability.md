# Runtime Observability Rules

Common contract for OBS. Only add logs when the change needs operational evidence; use the platform's
logging API, stable application/category conventions and redacted structured context.
- Never log credentials, tokens, PII, sensitive identifiers, full user content, prompts/model output or
  raw response bodies; truncation is not redaction. Apply SEC.
- DEBUG: safe development diagnostics, stripped/disabled in release; INFO: significant lifecycle; WARN:
  recoverable anomaly/retry; ERROR: unexpected/nonrecoverable failure. Keep technical failures out of UI;
  map to safe user-facing errors.
- Log enough safe context for diagnosis (status, route template, retry count, row count, state
  transition); never log untrusted sensitive argument values.
- Review failure and redaction behavior on affected code. For log filtering, database/DI troubleshooting
  and other procedures invoke `runtime-debugging` only when needed.
