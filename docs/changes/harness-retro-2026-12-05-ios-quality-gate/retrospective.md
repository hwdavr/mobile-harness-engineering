# iOS quality gate retrospective

- Incident: US-1 Code Quality Fix gate failed; `evidence/stage-gates/us-1-code-quality-fix-ios-initial.log` in `.scratch/2026-12-04-home-recent-previews/` records SwiftLint scanning generated Swiftshot dependency checkouts and sandbox-denied CoreSimulator/cache access. The fixed gate also selected iPhone 16 and included third-party Auth0 coverage, despite the approved 390 × 844 test viewport and project-owned coverage threshold.
- Classification: `HARNESS_ENVIRONMENT`. Root cause: the adapter did not accept an explicit simulator destination; the quality gate could not conditionally exclude a known dependency target; SwiftLint did not exclude Swiftshot's generated checkout.
- Invariant: the iOS quality gate must run against the approved 390 × 844 simulator selected by an explicit portable destination override and exclude a third-party coverage target only when it appears in that result; project-owned non-UI coverage remains at least 80%.
- Repair: `ios/harness/platform_adapter.py` accepts `HARNESS_IOS_DESTINATION` and identifies Auth0; `harness/scripts/lib/stage_gates.py` passes conditional exclusions; `ios/harness/scripts/check-coverage.sh` checks presence and rejects duplicates; `ios/.swiftlint.yml` excludes generated Swiftshot checkout. Contract fixtures exercise selection, conditional presence, absence, duplicate and threshold enforcement.
- Verification and fresh gate results: see `.scratch/2026-12-04-home-recent-previews/evidence/ios-us1-code-quality-fix.md` and its cited logs.
- Routed items: none. No application behavior was changed.
- Remaining risk: the explicit destination must point to an available simulator with the approved viewport; Xcode fails when it is unavailable.
