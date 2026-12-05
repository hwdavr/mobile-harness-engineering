# iOS navigation baseline

The Home US-1 iOS baseline failed because the navigation checker required a typed destination for every root stack, including the existing tab shell with no pushed routes. The onboarding plan had already documented and approved this false positive.

Classification: HARNESS_ENVIRONMENT. Invariant: a root navigation stack with no value-based routes or bound path may omit a destination; a value-based link or bound path requires a typed root destination.

The iOS AST checker now scans source for value-based links and bound paths before requiring the root destination. Navigation contract fixtures cover an empty stack, an unhandled link in a different file, and an unhandled path. No application code changed.

Verification: `bash harness/scripts/tests/navigation-rules-contract-test.sh` from `ios/` exited 0. The iOS US-1 baseline gate exited 0; `.scratch/2026-12-04-home-recent-previews/evidence/stage-gates/us-1-verify-baseline-ios.log` records the full source rules, build, and tests. Dynamic or custom navigation mechanisms remain subject to the existing rule checks and review.
