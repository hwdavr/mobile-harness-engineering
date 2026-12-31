# Testing Authoring and Review Practices

## Authoring and review

- Arrange, act and assert one observable business scenario per test. Prefer descriptive,
  self-contained tests with fresh mutable state; verify public inputs, state and outputs.
- Use real domain models, mappers and deterministic in-memory doubles. Mock only external or
  nondeterministic boundaries; test-only fixtures are allowed. Follow rule `TEST` for shared API scenarios.
- Wait for conditions, using virtual time, platform schedulers, idling or expectations rather than
  fixed delays. Assert the intended diagnostic and nonzero exit for expected negative fixtures.
- Assert meaningful observable results; follow rule `RUNTIME-EVIDENCE` for rendered-output claims
  and rule `TEST` for valid execution evidence.

## Automated enforcement

Run the platform lint and `bash harness/scripts/check-test-assertions-quality.sh` gates. They check
test naming (`Test` on Android, `Tests` on iOS), empty tests, constant passing assertions, unconditional disabling,
blocking thread sleeps in unit tests, and semantic rendering assertions. Android also rejects wildcard
imports in test source. Keep explicit, sorted imports and avoid inline fully qualified names; review
any remaining patterns that the gates cannot establish, including test isolation and mocking choices.
