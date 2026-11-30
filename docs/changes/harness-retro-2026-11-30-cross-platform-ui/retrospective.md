# Cross-platform UI verification planning

- Incident: `harness-planning analyze` could not validate one shared UI state table against Android and iOS adapter target formats.
- Classification: HARNESS_ENVIRONMENT. A single table was required to match mutually exclusive platform-specific target formats.
- Invariant: when a shared plan uses platform-specific UI verification sections, each platform must validate its own complete section; a missing section fails.
- Change: `harness/scripts/check-ui-contract.py` selects the named platform section and preserves legacy single-table behavior; `harness/templates/test-plan-template.md` documents the shared-plan format.
- Regression: `harness/scripts/tests/ui-cross-platform-contract-test.py` covers selection and rejection of a missing platform section. Existing Android and iOS UI contract suites cover legacy behavior.
- Verification: cross-platform test and both platform UI contract test scripts passed; Android and iOS planning analyze gates passed. No application source changed; app build and device gates are not relevant to this harness repair.
- Remaining risk: simulator availability and real UI conformance are future implementation verification requirements.
